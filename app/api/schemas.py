import uuid

from pydantic import BaseModel


class BuildCreateRequest(BaseModel):
    prompt: str


class BuildResponse(BaseModel):
    id: uuid.UUID
    status: str
    spec: dict | None = None
    deployed_url: str | None = None

    class Config:
        from_attributes = True
