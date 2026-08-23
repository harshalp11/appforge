"""
Deployer agent. Given a passing build's files, builds a Docker image
and runs it as a LONG-LIVED container (unlike the sandbox runner, which
always tears its container down). Returns a reachable URL.

Reuses the sandbox's _wait_for_ready / _health_check (real HTTP-based
readiness check, not just Docker's port mapping) instead of duplicating
that logic. health_check_path is threaded through so the returned URL
points at the app's actual collection endpoint (e.g. /notes), not a
hardcoded /tasks.
"""

import shutil
import tempfile
import uuid
from pathlib import Path

import docker

from app.sandbox.runner import (
    SANDBOX_DOCKERFILE,
    STARTUP_TIMEOUT_SECONDS,
    DEFAULT_HEALTH_CHECK_PATH,
    _wait_for_ready,
)


def deploy_build(build_id: str, files: list[dict], health_check_path: str = DEFAULT_HEALTH_CHECK_PATH) -> dict:
    client = docker.from_env()
    image_tag = f"appforge-deploy-{build_id[:8]}-{str(uuid.uuid4())[:6]}"
    container_name = f"appforge-live-{build_id[:8]}"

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
            image, _ = client.images.build(path=str(build_path), tag=image_tag, rm=True, forcerm=True)
        except docker.errors.BuildError as e:
            return {"success": False, "url": None, "container_id": None, "error": f"Image build failed: {e}"}

        try:
            container = client.containers.run(
                image_tag,
                detach=True,
                name=container_name,
                ports={"9000/tcp": None},
                mem_limit="256m",
                cpu_quota=50000,
                network_mode="bridge",
                restart_policy={"Name": "unless-stopped"},
            )
        except docker.errors.APIError as e:
            return {"success": False, "url": None, "container_id": None, "error": f"Container start failed: {e}"}

        success, detail = _wait_for_ready(client, container, health_check_path, timeout=STARTUP_TIMEOUT_SECONDS)

        if not success:
            logs = container.logs().decode("utf-8", errors="replace")
            container.remove(force=True)
            return {"success": False, "url": None, "container_id": None, "error": f"{detail}\n\nLogs:\n{logs[-500:]}"}

        container.reload()
        host_port = container.attrs["NetworkSettings"]["Ports"]["9000/tcp"][0]["HostPort"]
        url = f"http://localhost:{host_port}{health_check_path}"
        return {"success": True, "url": url, "container_id": container.id, "error": None}