"""
Coder agent - Stage 2+ (deterministic models.py, ast consistency check).

models.py is now fully templated (never LLM-generated) - the
engine/Base/SessionLocal/get_db boilerplate and the entity's SQLAlchemy
model are always correct, always the same shape, never guessed at.

main.py is still LLM-generated, but its prompt now includes the REAL
generated models.py content, so it works from ground truth instead of
guessing what models.py contains.

Before returning, a static ast-based check verifies every name main.py
imports "from models" actually exists in the deterministic models.py.
If it doesn't, main.py is regenerated once with the exact mismatch
spelled out - a free, instant, deterministic check that runs before
the sandbox ever starts.
"""

import ast
import re
from pathlib import Path

from app.llm.client import generate
from app.agents.prompts.coder_prompt import build_main_py_prompt

TEMPLATES_DIR = Path(__file__).parent / "templates"
STATIC_UI_PATH = "generated_app/static/index.html"
MAIN_PY_PATH = "generated_app/main.py"
MODELS_PY_PATH = "generated_app/models.py"

STATIC_MOUNT_SNIPPET = """

# --- Static frontend (injected automatically, not LLM-generated) ---
from fastapi.staticfiles import StaticFiles
app.mount("/", StaticFiles(directory="static", html=True), name="static")
"""

SQLALCHEMY_TYPE_MAP = {
    "string": "String",
    "integer": "Integer",
    "boolean": "Boolean",
    "date": "Date",
    "datetime": "DateTime",
}


def _strip_markdown_fences(content: str) -> str:
    content = content.strip()
    content = re.sub(r"^```[a-zA-Z]*\n", "", content)
    content = re.sub(r"\n```$", "", content)
    return content.strip()


def build_models_py_content(architecture: dict) -> str:
    entity = architecture["entity_name"]
    fields = architecture["fields"]

    used_types = {"Integer", "String"}
    for f in fields:
        used_types.add(SQLALCHEMY_TYPE_MAP.get(f["type"], "String"))
    column_types_import = ", ".join(sorted(used_types))

    field_lines = "\n".join(
        f"    {f['name']} = Column({SQLALCHEMY_TYPE_MAP.get(f['type'], 'String')})"
        for f in fields
    )

    return f'''from sqlalchemy import Column, {column_types_import}
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy import create_engine

Base = declarative_base()


class {entity}(Base):
    __tablename__ = "{entity.lower()}"
    id = Column(Integer, primary_key=True, index=True)
{field_lines}


SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={{"check_same_thread": False}})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
'''


def _get_defined_names(models_content: str) -> set[str]:
    tree = ast.parse(models_content)
    names = set()
    for node in tree.body:
        if isinstance(node, (ast.ClassDef, ast.FunctionDef)):
            names.add(node.name)
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name):
                    names.add(target.id)
    return names


def _get_names_imported_from_models(main_content: str) -> set[str]:
    tree = ast.parse(main_content)
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "models":
            for alias in node.names:
                names.add(alias.name)
    return names


def _check_consistency(main_content: str, models_content: str) -> set[str]:
    try:
        imported = _get_names_imported_from_models(main_content)
        defined = _get_defined_names(models_content)
        return imported - defined
    except SyntaxError:
        return set()


def run_coder(architecture: dict) -> list[dict]:
    generated = []

    models_content = build_models_py_content(architecture)

    prompt = build_main_py_prompt(architecture, models_content)
    main_content = generate(prompt)
    main_content = _strip_markdown_fences(main_content)

    missing = _check_consistency(main_content, models_content)
    if missing:
        retry_prompt = prompt + (
            f"\n\nIMPORTANT CORRECTION: your previous attempt tried to import "
            f"{sorted(missing)} from models.py, but models.py does NOT define "
            f"{'these names' if len(missing) > 1 else 'this name'}. "
            f"The ONLY names available to import from models.py are: "
            f"{sorted(_get_defined_names(models_content))}. "
            f"Rewrite main.py using ONLY those names."
        )

        
        main_content = generate(retry_prompt)
        main_content = _strip_markdown_fences(main_content)

        # Deterministic guarantee: always ensure the models.py import line
    # exists with all 4 required names, regardless of what the LLM
    # wrote. This eliminates an entire class of "NameError: X is not
    # defined" bugs (Base/engine/SessionLocal used but never imported)
    # without relying on the LLM to remember it correctly.
    guaranteed_import = f"from models import {architecture['entity_name']}, get_db, Base, engine\n"
    main_content = guaranteed_import + main_content

    main_content = main_content + STATIC_MOUNT_SNIPPET

    for path in architecture["files_to_generate"]:
        if path == STATIC_UI_PATH:
            content = (TEMPLATES_DIR / "generic_index.html").read_text(encoding="utf-8")
            generated.append({"path": path, "content": content})
        elif path == MAIN_PY_PATH:
            generated.append({"path": path, "content": main_content})
        elif path == MODELS_PY_PATH:
            generated.append({"path": path, "content": models_content})

    return generated