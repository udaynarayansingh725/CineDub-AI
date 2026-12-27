"""Projects CRUD API routes."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import ProcessingJob, Project, User, VideoFile
from app.schemas import ProcessingJobResponse, ProjectCreateRequest, ProjectResponse, VideoFileResponse
from app.storage import get_storage

router = APIRouter(prefix="/api/projects", tags=["projects"])


def _serialize_project(project: Project, db: Session) -> ProjectResponse:
    videos = (
        db.query(VideoFile)
        .filter(VideoFile.project_id == project.id)
        .order_by(VideoFile.created_at.desc())
        .all()
    )
    latest_job = (
        db.query(ProcessingJob)
        .filter(ProcessingJob.project_id == project.id)
        .order_by(ProcessingJob.created_at.desc())
        .first()
    )
    return ProjectResponse(
        id=project.id,
        user_id=project.user_id,
        title=project.title,
        description=project.description,
        source_language_code=project.source_language_code,
        target_language_code=project.target_language_code,
        quality_mode=project.quality_mode,
        status=project.status,
        rights_confirmed=project.rights_confirmed,
        created_at=project.created_at,
        updated_at=project.updated_at,
        video_files=[VideoFileResponse.model_validate(v) for v in videos],
        latest_job=ProcessingJobResponse.model_validate(latest_job) if latest_job else None,
    )


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = Project(
        user_id=current_user.id,
        title=payload.title.strip(),
        description=payload.description,
        target_language_code=payload.target_language_code,
        quality_mode=payload.quality_mode,
        rights_confirmed=payload.rights_confirmed,
        status="draft",
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return _serialize_project(project, db)


@router.get("", response_model=list[ProjectResponse])
def list_projects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    projects = (
        db.query(Project)
        .filter(Project.user_id == current_user.id)
        .order_by(Project.created_at.desc())
        .all()
    )
    return [_serialize_project(p, db) for p in projects]


@router.get("/{project_id}", response_model=ProjectResponse)
def get_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project or (project.user_id != current_user.id and current_user.role != "admin"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")
    return _serialize_project(project, db)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project or (project.user_id != current_user.id and current_user.role != "admin"):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found.")

    storage = get_storage()
    for vf in project.video_files:
        try:
            storage.delete(vf.storage_key)
        except Exception:
            pass
    for sub in project.subtitles:
        try:
            storage.delete(sub.storage_key)
        except Exception:
            pass

    db.delete(project)
    db.commit()
    return None
