"""Languages and voice profiles API routes."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Language
from app.schemas import LanguageResponse

router = APIRouter(prefix="/api/languages", tags=["languages"])


@router.get("", response_model=list[LanguageResponse])
def list_languages(db: Session = Depends(get_db)):
    langs = (
        db.query(Language)
        .options(joinedload(Language.voice_profiles))
        .filter(Language.is_enabled.is_(True))
        .order_by(Language.name.asc())
        .all()
    )
    return [LanguageResponse.model_validate(lang) for lang in langs]
