from fastapi import APIRouter, Depends

from backend.chatbot import answer_recruiter_question
from backend.database import get_db
from backend.models import User
from backend.schemas import ChatInput
from backend.security import require_role

router = APIRouter(prefix="/api/chat", tags=["Recruiter assistant"])


@router.post("")
def chat(
    payload: ChatInput,
    db=Depends(get_db),
    recruiter: User = Depends(require_role("recruiter")),
):
    return {"answer": answer_recruiter_question(db, recruiter.id, payload.question)}
