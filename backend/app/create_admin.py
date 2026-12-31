"""Makes the first admin. Run on your own computer: `python -m app.create_admin`."""

import asyncio
from getpass import getpass

from sqlalchemy import select

from app.db import close_connections, get_session_factory
from app.models import Role, User
from app.services.security import hash_password

MIN_PASSWORD_LENGTH = 12


async def save_admin(email: str, full_name: str, password: str) -> None:
    async with get_session_factory()() as db:
        if await db.scalar(select(User.id).where(User.email == email)):
            raise SystemExit("An account with this email already exists.")
        db.add(
            User(
                email=email,
                full_name=full_name,
                password_hash=hash_password(password),
                role=Role.ADMIN,
                is_approved=True,
            )
        )
        await db.commit()
    await close_connections()


def main() -> None:
    email = input("Admin email: ").strip().lower()
    full_name = input("Name: ").strip()
    password = getpass(f"Password, at least {MIN_PASSWORD_LENGTH} characters: ")
    if "@" not in email or not full_name or len(password) < MIN_PASSWORD_LENGTH:
        raise SystemExit("Check the email, the name and the password length.")
    asyncio.run(save_admin(email, full_name, password))
    print("Admin account made. Sign in on the website.")


if __name__ == "__main__":
    main()
