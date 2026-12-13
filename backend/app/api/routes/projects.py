from __future__ import annotations

from fastapi import APIRouter, Depends

from app.api.deps import get_spec_repo
from app.domain.schemas import ProjectCreate, ProjectOut

router = APIRouter(prefix="/api/v1/projects", tags=["projects"])


@router.get("", response_model=list[ProjectOut])
async def list_projects(repo=Depends(get_spec_repo)) -> list[ProjectOut]:
    return await repo.list_projects()


@router.post("", response_model=ProjectOut)
async def create_or_update_project(body: ProjectCreate, repo=Depends(get_spec_repo)) -> ProjectOut:
    return await repo.upsert_project(
        slug=body.slug,
        name=body.name,
        description=body.description,
        spec_text=body.spec_text,
    )
