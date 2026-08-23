"""DB models. Session 2: Build + BuildStep only. GeneratedFile comes Session 3."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import Column, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, relationship


class Base(DeclarativeBase):
    pass


class BuildStatus(str, enum.Enum):
    QUEUED = "queued"
    PLANNING = "planning"
    SCAFFOLDING = "scaffolding"
    CODING = "coding"
    TESTING = "testing"
    FIXING = "fixing"
    DEPLOYING = "deploying"
    LIVE = "live"
    FAILED = "failed"


class Build(Base):
    __tablename__ = "builds"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_prompt = Column(Text, nullable=False)
    spec = Column(JSONB, nullable=True)  # Planner output
    status = Column(Enum(BuildStatus), default=BuildStatus.QUEUED, nullable=False)
    retry_count = Column(Integer, default=0)
    deployed_url = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    steps = relationship("BuildStep", back_populates="build")
    files = relationship("GeneratedFile", back_populates="build")


class BuildStep(Base):
    __tablename__ = "build_steps"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    build_id = Column(UUID(as_uuid=True), ForeignKey("builds.id"), nullable=False)
    agent_name = Column(String, nullable=False)  # planner/architect/coder/tester/fixer/deployer
    status = Column(String, nullable=False)  # started/succeeded/failed
    input_snapshot = Column(JSONB, nullable=True)
    output_snapshot = Column(JSONB, nullable=True)
    error = Column(Text, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)

    build = relationship("Build", back_populates="steps")


class GeneratedFile(Base):
    """
    NEW in Session 3. One row per generated source file.

    `version` increments every time the Fixer agent patches this file.
    Fixer doesn't exist yet in Session 3 — this column just needs to
    exist and default to 1 for now, so the schema is ready for it.
    """
    __tablename__ = "generated_files"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    build_id = Column(UUID(as_uuid=True), ForeignKey("builds.id"), nullable=False)
    path = Column(String, nullable=False)          # e.g. "generated_app/main.py"
    content = Column(Text, nullable=False)
    version = Column(Integer, nullable=False, default=1)

    build = relationship("Build", back_populates="files")