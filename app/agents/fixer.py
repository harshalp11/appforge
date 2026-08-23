"""
Fixer agent. Given the files Coder produced and a failing traceback
(from Tester), identifies the failing file AND any file it imports
from, asks the LLM to decide what actually needs to change, and
returns the updated file list.
"""

import re
import json

from app.llm.client import generate
from app.agents.coder import _strip_markdown_fences
from app.agents.prompts.fixer_prompt import FIXER_SYSTEM_PROMPT, build_fixer_prompt




def _find_failing_file(traceback: str, files: list[dict]) -> dict | None:
    matches = re.findall(r'File "(/generated_app/[^"]+)"', traceback)
    if not matches:
        return None
    failing_filename = matches[-1].split("/")[-1]
    for f in files:
        if f["path"].split("/")[-1] == failing_filename:
            return f
    return None


def _find_local_imports(file_content: str, files: list[dict]) -> list[dict]:
    imported_names = set(re.findall(r"^from (\w+) import", file_content, re.MULTILINE))
    imported_names |= set(re.findall(r"^import (\w+)", file_content, re.MULTILINE))

    matched = []
    for f in files:
        module_name = f["path"].split("/")[-1].replace(".py", "")
        if module_name in imported_names:
            matched.append(f)
    return matched


def run_fixer(files: list[dict], traceback: str) -> list[dict]:
    failing_file = _find_failing_file(traceback, files)
    if failing_file is None:
        return files

    candidate_files = [failing_file] + _find_local_imports(failing_file["content"], files)
    seen_paths = set()
    unique_candidates = []
    for f in candidate_files:
        if f["path"] not in seen_paths:
            unique_candidates.append(f)
            seen_paths.add(f["path"])

    prompt = build_fixer_prompt(traceback=traceback, candidate_files=unique_candidates)
    raw_response = generate(prompt, system=FIXER_SYSTEM_PROMPT)
    raw_response = _strip_markdown_fences(raw_response)

    try:
        parsed = json.loads(raw_response)
        patched_files = {pf["path"]: pf["content"] for pf in parsed.get("files", [])}
    except (json.JSONDecodeError, KeyError, TypeError):
        return files

    if not patched_files:
        return files

    unknown_paths = set(patched_files.keys()) - {f["path"] for f in files}
    if unknown_paths:
        return files

    updated_files = []
    for f in files:
        if f["path"] in patched_files:
            updated_files.append({"path": f["path"], "content": patched_files[f["path"]]})
        else:
            updated_files.append(f)
    return updated_files