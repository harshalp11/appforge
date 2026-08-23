"""
Celery task definitions.

Stage 2: health_check_path is now derived from the Architect's
collection_path (e.g. "/notes") and threaded through Tester, Fixer
retries, and Deployer - instead of every app being checked against a
hardcoded "/tasks", which always failed for any non-todo app
regardless of whether the generated code was correct.
"""

from app.queue.celery_app import celery_app
from app.db.database import SessionLocal
from app.db import crud
from app.db.models import BuildStatus
from app.agents.planner import run_planner
from app.agents.architect import run_architect
from app.agents.coder import run_coder
from app.agents.tester import run_tester
from app.agents.fixer import run_fixer
from app.deploy.deployer_client import deploy_build

MAX_FIX_RETRIES = 3


@celery_app.task(name="run_build_pipeline")
def run_build_pipeline(build_id: str):
    db = SessionLocal()
    build = None
    try:
        build = crud.get_build(db, build_id)
        if build is None:
            return {"error": "build not found"}

        crud.update_build_status(db, build, BuildStatus.PLANNING)
        spec = run_planner(build.user_prompt)
        crud.save_build_spec(db, build, spec)
        crud.log_step(db, build.id, agent_name="planner", status="succeeded", output_snapshot=spec)

        crud.update_build_status(db, build, BuildStatus.SCAFFOLDING)
        architecture = run_architect(spec)
        crud.log_step(db, build.id, agent_name="architect", status="succeeded", output_snapshot=architecture)

        health_check_path = "/" + architecture["collection_path"]

        crud.update_build_status(db, build, BuildStatus.CODING)
        generated_files = run_coder(architecture)
        for f in generated_files:
            crud.save_generated_file(db, build.id, path=f["path"], content=f["content"])
        crud.log_step(
            db, build.id, agent_name="coder", status="succeeded",
            output_snapshot={"files": [f["path"] for f in generated_files]},
        )

        crud.update_build_status(db, build, BuildStatus.TESTING)
        current_files = generated_files
        test_result = run_tester(current_files, health_check_path)

        attempt = 0
        while not test_result["success"] and attempt < MAX_FIX_RETRIES:
            attempt += 1
            crud.log_step(
                db, build.id, agent_name="tester", status="failed",
                output_snapshot={"logs": test_result["logs"], "attempt": attempt},
                error=test_result["error"],
            )

            crud.update_build_status(db, build, BuildStatus.FIXING)
            current_files = run_fixer(current_files, test_result["logs"])
            for f in current_files:
                crud.save_generated_file(db, build.id, path=f["path"], content=f["content"])
            crud.log_step(
                db, build.id, agent_name="fixer", status="succeeded",
                output_snapshot={"attempt": attempt, "files": [f["path"] for f in current_files]},
            )

            crud.update_build_status(db, build, BuildStatus.TESTING)
            test_result = run_tester(current_files, health_check_path)

        if test_result["success"]:
            crud.log_step(
                db, build.id, agent_name="tester", status="succeeded",
                output_snapshot={"logs": test_result["logs"], "attempt": attempt},
            )

            crud.update_build_status(db, build, BuildStatus.DEPLOYING)
            deploy_result = deploy_build(str(build.id), current_files, health_check_path)

            if deploy_result["success"]:
                crud.save_deployed_url(db, build, deploy_result["url"])
                crud.log_step(
                    db, build.id, agent_name="deployer", status="succeeded",
                    output_snapshot={"url": deploy_result["url"]},
                )
                crud.update_build_status(db, build, BuildStatus.LIVE)
                return {
                    "build_id": str(build.id),
                    "status": "live",
                    "fix_attempts": attempt,
                    "url": deploy_result["url"],
                }
            else:
                crud.log_step(
                    db, build.id, agent_name="deployer", status="failed",
                    error=deploy_result["error"],
                )
                crud.update_build_status(db, build, BuildStatus.FAILED)
                return {
                    "build_id": str(build.id),
                    "status": "tests_passed_deploy_failed",
                    "fix_attempts": attempt,
                    "error": deploy_result["error"],
                }
        else:
            crud.log_step(
                db, build.id, agent_name="tester", status="failed",
                output_snapshot={"logs": test_result["logs"], "attempt": attempt},
                error=test_result["error"],
            )
            crud.update_build_status(db, build, BuildStatus.FAILED)
            return {
                "build_id": str(build.id),
                "status": "tests_failed_after_retries",
                "fix_attempts": attempt,
                "error": test_result["error"],
            }

    except Exception as e:
        if build is not None:
            crud.update_build_status(db, build, BuildStatus.FAILED)
            crud.log_step(db, build.id, agent_name="pipeline", status="failed", error=str(e))
        raise
    finally:
        db.close()