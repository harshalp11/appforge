"""
Tester agent. Thin wrapper around app/sandbox/runner.py - takes the
files the Coder agent produced, runs them through the sandbox, and
returns a structured result the pipeline (tasks.py) can act on.

Stage 2: health_check_path is now required, threaded from the
Architect's collection_path (e.g. "/notes") instead of always
checking "/tasks".
"""

from app.sandbox.runner import run_sandbox


def run_tester(files: list[dict], health_check_path: str) -> dict:
    """
    files: list of {"path": ..., "content": ...} dicts.
    health_check_path: e.g. "/notes" - the app's actual collection endpoint.
    Returns: {"success": bool, "logs": str, "error": str | None}
    """
    return run_sandbox(files, health_check_path=health_check_path)