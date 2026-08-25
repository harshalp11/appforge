"""
Prompt builder for the Coder agent - Stage 2+ (deterministic models.py).

models.py is no longer LLM-generated - only main.py still needs a
prompt, and it now receives the REAL generated models.py content as
ground truth, instead of guessing what interface models.py exposes.
"""


def _fields_description(fields: list[dict]) -> str:
    lines = ["- id: integer, primary key, auto-increment"]
    for f in fields:
        lines.append(f"- {f['name']}: {f['type']}")
    return "\n".join(lines)


def build_main_py_prompt(architecture: dict, models_py_content: str) -> str:
    entity = architecture["entity_name"]
    collection = architecture["collection_path"]
    fields_desc = _fields_description(architecture["fields"])

    return f"""
Write a complete FastAPI app for a {entity} backend.

Fields:
{fields_desc}

Here is the EXACT, REAL content of models.py that already exists.
You MUST import only from this file, using only the names it actually
defines - do not guess or invent names that aren't here:

--- models.py ---
{models_py_content}
--- end models.py ---

Requirements:
- GET /{collection} - list all {collection}
- POST /{collection} - create a new {entity.lower()}
- PATCH /{collection}/{{{{id}}}} - update a {entity.lower()} (any field)
- DELETE /{collection}/{{{{id}}}} - delete a {entity.lower()}
- Import ONLY the {entity} model and get_db from models.py - these are
  the only two names defined there. Do NOT import engine or Base from
  models.py in your route logic unless you need create_all (see below).
- Define your Pydantic request/response schema classes (e.g.
  {entity}Create, {entity}Update) DIRECTLY in this main.py file - do
  NOT import them from models.py, they do not exist there.
- If you define any Pydantic schema classes, you MUST include
  "from pydantic import BaseModel" at the top of this file.
- After creating the FastAPI app instance, you MUST call
  Base.metadata.create_all(bind=engine) - import Base and engine from
  models.py for this ONE purpose. Do not skip this step.
-  Do NOT use the response_model parameter on ANY endpoint decorator,
  in any form whatsoever - not response_model={entity}, not
  response_model=List[{entity}], not response_model=list[{entity}],
  nothing. Omit response_model entirely from every single route. Just
  return the SQLAlchemy object(s) directly (a single object, or a list
  from a query) - FastAPI will serialize them automatically without it.
- Use plain imports only (e.g. "from models import X") - never relative
  imports ("from .models import X") and never package-qualified imports
  ("from generated_app.models import X"). All files run flat in the
  same directory.
- - Do NOT call .from_orm() on any Pydantic model to convert a database
  object - this requires special config in this environment and will
  crash. Instead, simply return the SQLAlchemy object(s) directly from
  each endpoint (e.g. "return db_note" for one item, or
  "return db.query({entity}).all()" for a list) - no manual conversion
  needed.
- For PATCH and DELETE endpoints, the path parameter (e.g. "id: int")
- Output ONLY the Python code, no explanation, no markdown fences.
"""