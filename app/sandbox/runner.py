"""
Sandbox runner. Takes a list of generated files, writes them to a temp
folder, builds a disposable Docker image around them (using
Dockerfile.sandbox as the template), starts a container, checks if it
comes up healthy, captures logs either way, then tears the container
down.

Stage 2: health_check_path is now a parameter instead of a hardcoded
"/tasks" - different generated apps expose different collection paths
(e.g. /notes, /contacts), and checking the wrong path always fails
regardless of whether the generated code is correct.
"""

import shutil
import tempfile
import time
import uuid
from pathlib import Path

import docker
import httpx

SANDBOX_DOCKERFILE = Path(__file__).parent / "docker" / "Dockerfile.sandbox"
STARTUP_TIMEOUT_SECONDS = 30
DEFAULT_HEALTH_CHECK_PATH = "/tasks"  # fallback only, used if caller doesn't specify


def run_sandbox(files: list[dict], health_check_path: str = DEFAULT_HEALTH_CHECK_PATH) -> dict:
    """
    files: list of {"path": ..., "content": ...} dicts, same shape
    Coder agent already produces.
    health_check_path: the app-specific collection endpoint to probe,
    e.g. "/notes" for a notes app. Defaults to "/tasks" for backward
    compatibility with older callers.

    Returns:
        {
            "success": bool,
            "logs": str,          # container stdout/stderr, for debugging
            "error": str | None,  # short human-readable failure reason
        }
    """
    client = docker.from_env()
    run_id = str(uuid.uuid4())[:8]
    image_tag = f"appforge-sandbox-{run_id}"
    container = None

    with tempfile.TemporaryDirectory() as build_dir:
        build_path = Path(build_dir)

        for f in files:
            relative_path = f["path"]
            if relative_path.startswith("generated_app/"):
                relative_path = relative_path[len("generated_app/"):]
            file_path = build_path / relative_path
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(f["content"], encoding="utf-8")

        shutil.copy(SANDBOX_DOCKERFILE, build_path / "Dockerfile")

        try:
            image, build_logs = client.images.build(
                path=str(build_path),
                tag=image_tag,
                rm=True,
                forcerm=True,
            )
        except docker.errors.BuildError as e:
            return {
                "success": False,
                "logs": str(e),
                "error": "Docker image build failed (likely a syntax error "
                "in generated code, or a missing dependency).",
            }

        try:
            container = client.containers.run(
                image_tag,
                detach=True,
                ports={"9000/tcp": None},
                mem_limit="256m",
                cpu_quota=50000,
                network_mode="bridge",
            )

            success, detail = _wait_for_ready(client, container, health_check_path)
            logs = container.logs().decode("utf-8", errors="replace")
            return {
                "success": success,
                "logs": logs,
                "error": detail,
            }

        finally:
            if container:
                container.remove(force=True)
            client.images.remove(image_tag, force=True)


def _wait_for_ready(client, container, health_check_path, timeout=STARTUP_TIMEOUT_SECONDS):
    """
    Polls the sandbox's actual health-check endpoint via its internal
    Docker bridge IP - NOT via the host-published port. This code runs
    inside the `app` container itself (a sibling of the sandbox, via the
    mounted docker.sock), so "localhost" here means the app container,
    not the host machine or the sandbox.
    """
    deadline = time.time() + timeout
    last_error = "app never started responding"

    while time.time() < deadline:
        container.reload()
        if container.status != "running":
            return False, last_error

        networks = container.attrs["NetworkSettings"]["Networks"]
        bridge_ip = networks.get("bridge", {}).get("IPAddress")
        if bridge_ip:
            success, detail = _health_check(bridge_ip, 9000, health_check_path)
            if success:
                return True, None
            last_error = detail

        time.sleep(0.5)

    return False, last_error


def _health_check(host: str, port: int, health_check_path: str) -> tuple[bool, str]:
    url = f"http://{host}:{port}{health_check_path}"
    try:
        r = httpx.get(url, timeout=10.0)
        if r.status_code == 200:
            return True, ""
        return False, f"{health_check_path} returned {r.status_code}: {r.text[:200]}"
    except httpx.RequestError as e:
        return False, f"Could not reach {health_check_path}: {e}"