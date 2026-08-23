"""
Prompt builders for the Coder agent - Stage 2 (generalized).

Replaces the old static, todo-only CODER_FILE_PROMPTS dict with
functions that build a prompt dynamically from whatever entity/fields
the Architect produced. Also explicitly warns against known bug
classes discovered during manual testing - baking known fixes into
the prompt so fewer builds need the Fixer at all.
"""


def _fields_description(fields: list[dict]) -> str:
    lines = ["- id: integer, primary key, auto-increment"]
    for f in fields:
        lines.append(f"- {f['name']}: {f['type']}")
    return "\n".join(lines)


def build_main_py_prompt(architecture: dict) -> str:
    entity = architecture["entity_name"]
    collection = architecture["collection_path"]
    fields_desc = _fields_description(architecture["fields"])

    return f"""
Write a complete FastAPI app for a {entity} backend.

Fields:
{fields_desc}

Requirements:
- GET /{collection} - list all {collection}
- POST /{collection} - create a new {entity.lower()}
- PATCH /{collection}/{{{{id}}}} - update a {entity.lower()} (any field)
- DELETE /{collection}/{{{{id}}}} - delete a {entity.lower()}
- Import ONLY the {entity} model and get_db from models.py (assume
  models.py exists and defines just these two things - the {entity}
  SQLAlchemy model and get_db).
- Define your Pydantic request/response schema classes (e.g.
  {entity}Create, {entity}Update) DIRECTLY in this main.py file -
  do NOT import them from models.py. models.py only contains the
  SQLAlchemy model and get_db, nothing else.
- If you define any Pydantic schema classes, you MUST include
  "from pydantic import BaseModel" at the top of this file.
- After creating the FastAPI app instance, you MUST call
  Base.metadata.create_all(bind=engine) - import Base and engine from
  models.py. Do not skip this step; the database tables will not exist
  without it.
- Do NOT use response_model=SomeModel where SomeModel is the raw
  SQLAlchemy model (e.g. response_model={entity}) - this causes a
  runtime error. Either omit response_model entirely, or define a
  separate Pydantic schema class for it.
- Use plain imports only (e.g. "from models import X") - never relative
  imports ("from .models import X") and never package-qualified imports
  ("from generated_app.models import X"). All files run flat in the
  same directory.
- For PATCH and DELETE endpoints, the path parameter (e.g. "id: int")
  must be a PLAIN type annotation with no default value and no
  Path(...) validator - do NOT write "id: int = Path(..., gt=0)". Keep
  it simple: "id: int". This avoids a Python syntax error where a
  parameter with a default value comes before one without a default.
- Output ONLY the Python code, no explanation, no markdown fences.
"""


def build_models_py_prompt(architecture: dict) -> str:
    entity = architecture["entity_name"]
    fields_desc = _fields_description(architecture["fields"])

    return f"""
Write a SQLAlchemy models.py for a SQLite {entity} app.

Fields:
{fields_desc}

Requirements:
- A {entity} model matching the fields exactly (map "string" to String,
  "integer" to Integer, "boolean" to Boolean, "date" to Date, "datetime"
  to DateTime)
- A SessionLocal / get_db dependency function, and expose "engine" and
  "Base" at module level (main.py needs to import both)
- Do NOT define any Pydantic BaseModel classes here - only the
  SQLAlchemy model, engine, Base, SessionLocal, and get_db. Pydantic
  schemas belong in main.py, not here.
- Output ONLY the Python code, no explanation, no markdown fences.
"""


CODER_PROMPT_BUILDERS = {
    "generated_app/main.py": build_main_py_prompt,
    "generated_app/models.py": build_models_py_prompt,
}