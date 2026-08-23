"""DB helpers. Keep raw SQLAlchemy queries out of routes/agents — call these instead."""

import uuid

from sqlalchemy.orm import Session
from app.db.models import Build, BuildStatus, BuildStep, GeneratedFile


def create_build(db: Session, user_prompt: str) -> Build:
    build = Build(user_prompt=user_prompt, status=BuildStatus.QUEUED)
    db.add(build)
    db.commit()
    db.refresh(build)
    return build


def get_build(db: Session, build_id: uuid.UUID) -> Build | None:
    return db.query(Build).filter(Build.id == build_id).first()


def update_build_status(db: Session, build: Build, status: BuildStatus) -> Build:
    build.status = status
    db.commit()
    db.refresh(build)
    return build


def save_build_spec(db: Session, build: Build, spec: dict) -> Build:
    build.spec = spec
    db.commit()
    db.refresh(build)
    return build


def save_deployed_url(db: Session, build: Build, url: str) -> Build:
    build.deployed_url = url
    db.commit()
    db.refresh(build)
    return build


def log_step(
    db: Session,
    build_id: uuid.UUID,
    agent_name: str,
    status: str,
    input_snapshot: dict | None = None,
    output_snapshot: dict | None = None,
    error: str | None = None,
) -> BuildStep:
    step = BuildStep(
        build_id=build_id,
        agent_name=agent_name,
        status=status,
        input_snapshot=input_snapshot,
        output_snapshot=output_snapshot,
        error=error,
    )
    db.add(step)
    db.commit()
    db.refresh(step)
    return step


def save_generated_file(db: Session, build_id: str, path: str, content: str):
    gf = GeneratedFile(build_id=build_id, path=path, content=content)
    db.add(gf)
    db.commit()
    return gf