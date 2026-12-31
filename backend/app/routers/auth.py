"""Sign up, sign in, refresh and sign out."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Header, Request, Response, status

from app.config import get_settings
from app.dependencies import CurrentUser, DbSession, client_address
from app.errors import NotAllowed, NotAuthenticated
from app.models import User
from app.schemas import DemoRequest, Envelope, LoginRequest, RegisterRequest, SessionOut, UserOut
from app.services import accounts, demo
from app.services.cache import check_rate_limit
from app.services.security import create_access_token, hash_secret

COOKIE_NAME = "theekho_refresh"
COOKIE_PATH = "/api/v1/auth"

router = APIRouter(prefix="/auth", tags=["auth"])
RefreshCookie = Annotated[str | None, Cookie(alias=COOKIE_NAME)]


async def limit_by_address(request: Request) -> None:
    await check_rate_limit("auth", client_address(request), limit=30, seconds=60)


async def limit_refreshes(request: Request) -> None:
    """Looser than sign-in: every page load refreshes, and a whole clinic can share one address."""
    await check_rate_limit("refresh", client_address(request), limit=300, seconds=60)


def require_app_header(x_requested_with: Annotated[str | None, Header()] = None) -> None:
    """Another website cannot add this header, so it cannot use someone's cookie."""
    if x_requested_with != "theekho":
        raise NotAllowed("Missing X-Requested-With header.")


def start_session(response: Response, user: User, refresh_token: str) -> Envelope[SessionOut]:
    settings = get_settings()
    response.set_cookie(
        COOKIE_NAME,
        refresh_token,
        max_age=settings.refresh_token_days * 24 * 60 * 60,
        path=COOKIE_PATH,
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
    )
    session = SessionOut(
        access_token=create_access_token(user.id),
        expires_in=settings.access_token_minutes * 60,
        user=UserOut.model_validate(user),
    )
    return Envelope(data=session)


@router.post(
    "/register", status_code=status.HTTP_201_CREATED, dependencies=[Depends(limit_by_address)]
)
async def register(
    request: RegisterRequest, response: Response, db: DbSession
) -> Envelope[SessionOut]:
    user = await accounts.register(db, request)
    return start_session(response, user, await accounts.issue_refresh_token(db, user.id))


@router.post("/login", dependencies=[Depends(limit_by_address)])
async def login(request: LoginRequest, response: Response, db: DbSession) -> Envelope[SessionOut]:
    # A second limit per email slows down guessing from many addresses.
    await check_rate_limit("login", hash_secret(request.email.lower()), limit=10, seconds=300)
    user = await accounts.sign_in(db, request.email, request.password)
    return start_session(response, user, await accounts.issue_refresh_token(db, user.id))


@router.post("/demo", status_code=status.HTTP_201_CREATED, dependencies=[Depends(limit_by_address)])
async def start_demo(
    request: DemoRequest, response: Response, db: DbSession
) -> Envelope[SessionOut]:
    user = await demo.create_demo(db, request.role)
    return start_session(response, user, await accounts.issue_refresh_token(db, user.id))


@router.post("/refresh", dependencies=[Depends(limit_refreshes), Depends(require_app_header)])
async def refresh(
    response: Response, db: DbSession, refresh_token: RefreshCookie = None
) -> Envelope[SessionOut]:
    if refresh_token is None:
        raise NotAuthenticated("Please sign in.")
    user, new_token = await accounts.rotate_refresh_token(db, refresh_token)
    return start_session(response, user, new_token)


@router.post(
    "/logout", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(require_app_header)]
)
async def logout(response: Response, db: DbSession, refresh_token: RefreshCookie = None) -> None:
    if refresh_token:
        await accounts.sign_out(db, refresh_token)
    response.delete_cookie(COOKIE_NAME, path=COOKIE_PATH)


@router.get("/me")
async def get_me(user: CurrentUser) -> Envelope[UserOut]:
    return Envelope(data=UserOut.model_validate(user))
