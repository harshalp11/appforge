"""
POST /builds — Session 2: runs Planner synchronously, no queue yet.
Celery/async queue gets added in Session 3 once there's more than one
agent step, since that's when "takes too long for one HTTP request"
actually becomes true.
"""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.schemas import BuildCreateRequest, BuildResponse
from app.db import crud
from app.db.database import get_db
from app.db.models import BuildStatus
from app.queue.tasks import run_build_pipeline

router = APIRouter()


@router.post("", response_model=BuildResponse)
def create_build(request: BuildCreateRequest, db: Session = Depends(get_db)):
    build = crud.create_build(db, user_prompt=request.prompt)

    crud.update_build_status(db, build, BuildStatus.PLANNING)
    run_build_pipeline.delay(str(build.id))
    return build


@router.get("/{build_id}", response_model=BuildResponse)
def get_build(build_id: uuid.UUID, db: Session = Depends(get_db)):
    build = crud.get_build(db, build_id)
    if not build:
        raise HTTPException(status_code=404, detail="Build not found")
    return build
