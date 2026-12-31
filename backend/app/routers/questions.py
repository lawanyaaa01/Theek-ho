"""The patient's questions for the next visit. They are printed on the doctor summary."""

from uuid import UUID

from fastapi import APIRouter, status

from app.dependencies import DbSession, PatientUser
from app.errors import NotFound
from app.models import Question
from app.schemas import Envelope, QuestionIn, QuestionOut

router = APIRouter(prefix="/questions", tags=["questions"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def add_question(
    request: QuestionIn, user: PatientUser, db: DbSession
) -> Envelope[QuestionOut]:
    question = Question(patient_id=user.id, body=request.body)
    db.add(question)
    await db.commit()
    return Envelope(data=QuestionOut.model_validate(question))


@router.delete("/{question_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_question(question_id: UUID, user: PatientUser, db: DbSession) -> None:
    question = await db.get(Question, question_id)
    if question is None or question.patient_id != user.id:
        raise NotFound("We could not find that question.")
    await db.delete(question)
    await db.commit()
