"""Prescriptions and discharge papers: upload, watch the reading, check it, confirm it."""

from uuid import UUID

from fastapi import APIRouter, Response, UploadFile, status

from app.dependencies import AddPaper, DbSession, ViewPatient
from app.errors import NotFound
from app.schemas import (
    Envelope,
    PaperConfirm,
    PaperOut,
    PaperSavedOut,
    SafetyCheckRequest,
    SafetyFlag,
)
from app.services import care, papers, safety_check, storage
from app.services.cache import check_rate_limit

router = APIRouter(prefix="/patients/{patient_id}/papers", tags=["papers"])


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def upload_paper(file: UploadFile, access: AddPaper, db: DbSession) -> Envelope[PaperOut]:
    """Answers at once with status "reading". Ask again with GET until it changes."""
    await check_rate_limit("gemini", str(access.user.id), limit=20, seconds=3600)
    content = await file.read(storage.max_upload_bytes() + 1)
    paper = await papers.start_from_file(db, access.patient.id, access.user, content)
    return Envelope(data=await papers.to_paper_out(paper))


@router.post("/sample", status_code=status.HTTP_201_CREATED)
async def use_sample_paper(access: AddPaper, db: DbSession) -> Envelope[PaperOut]:
    paper = await papers.start_from_sample(db, access.patient.id, access.user)
    return Envelope(data=await papers.to_paper_out(paper))


@router.post("/check")
async def check_medicines(
    request: SafetyCheckRequest, access: AddPaper, db: DbSession
) -> Envelope[list[SafetyFlag]]:
    """The cautions for a list of new medicines, before anything is saved."""
    flags = await safety_check.check_new_medicines(
        db, access.patient.id, request.medicines, request.replaces
    )
    return Envelope(data=flags)


@router.get("/latest")
async def get_latest(access: ViewPatient, db: DbSession) -> Envelope[PaperOut | None]:
    """The last confirmed paper, for the "explained" and "get help" pages."""
    paper = await papers.latest_confirmed(db, access.patient.id)
    return Envelope(data=await papers.to_paper_out(paper) if paper else None)


@router.get("/{paper_id}")
async def get_paper(paper_id: UUID, access: ViewPatient, db: DbSession) -> Envelope[PaperOut]:
    paper = await papers.get_paper(db, access.patient.id, paper_id)
    return Envelope(data=await papers.to_paper_out(paper))


@router.get("/{paper_id}/file")
async def get_file(paper_id: UUID, access: ViewPatient, db: DbSession) -> Response:
    paper = await papers.get_paper(db, access.patient.id, paper_id)
    if paper.file_key is None:
        raise NotFound("This paper has no file.")
    await care.record_view(access.user, access.patient.id, "a paper")
    content = await storage.load_file(paper.file_key)
    return Response(content, media_type=paper.content_type)


@router.post("/{paper_id}/confirm")
async def confirm_paper(
    paper_id: UUID, request: PaperConfirm, access: AddPaper, db: DbSession
) -> Envelope[PaperSavedOut]:
    paper, flags = await papers.confirm(db, access.patient, access.user, paper_id, request)
    return Envelope(data=PaperSavedOut(paper=await papers.to_paper_out(paper), flags=flags))
