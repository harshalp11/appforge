"""
Coder agent - Stage 2 (generalized).

Generates backend files via functions that build a prompt dynamically
from whatever entity/fields the Architect produced (see
coder_prompt.py), instead of a fixed todo-only template dict. The
frontend (static/index.html) is still NOT LLM-generated - copied in
from the schema-driven generic template. main.py's static-file mounting
is ALSO not LLM-generated - injected deterministically after generation,
since the model was unreliable at adding it itself.
"""

import re
from pathlib import Path

from app.llm.client import generate
from app.agents.prompts.coder_prompt import CODER_PROMPT_BUILDERS

TEMPLATES_DIR = Path(__file__).parent / "templates"
STATIC_UI_PATH = "generated_app/static/index.html"
MAIN_PY_PATH = "generated_app/main.py"

STATIC_MOUNT_SNIPPET = """

# --- Static frontend (injected automatically, not LLM-generated) ---
from fastapi.staticfiles import StaticFiles
app.mount("/", StaticFiles(directory="static", html=True), name="static")
"""


def _strip_markdown_fences(content: str) -> str:
    content = content.strip()
    content = re.sub(r"^```[a-zA-Z]*\n", "", content)
    content = re.sub(r"\n```$", "", content)
    return content.strip()


def run_coder(architecture: dict) -> list[dict]:
    generated = []
    for path in architecture["files_to_generate"]:
        if path == STATIC_UI_PATH:
            content = (TEMPLATES_DIR / "generic_index.html").read_text(encoding="utf-8")
            generated.append({"path": path, "content": content})
            continue

        prompt_builder = CODER_PROMPT_BUILDERS.get(path)
        if prompt_builder is None:
            raise ValueError(f"No prompt builder for {path} - update coder_prompt.py")

        prompt = prompt_builder(architecture)
        content = generate(prompt)
        content = _strip_markdown_fences(content)

        if path == MAIN_PY_PATH:
            content = content + STATIC_MOUNT_SNIPPET

        generated.append({"path": path, "content": content})

    return generated