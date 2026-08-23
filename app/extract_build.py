"""
One-off utility: pull all GeneratedFile rows for a given build_id and
write them to disk under app/extracted_builds/<build_id>/.

Since app/ is bind-mounted into the container (see docker-compose.yml),
files written here also appear on the host machine automatically —
no extra copy step needed.

Run from inside the container:
    docker exec appforge-app python -m app.extract_build <build_id>
"""

import sys
from pathlib import Path

from app.db.database import SessionLocal
from app.db.models import GeneratedFile


def extract(build_id: str):
    db = SessionLocal()
    try:
        files = (
            db.query(GeneratedFile)
            .filter(GeneratedFile.build_id == build_id)
            .all()
        )
        if not files:
            print(f"No generated files found for build_id={build_id}")
            return

        out_dir = Path("app/extracted_builds") / build_id
        out_dir.mkdir(parents=True, exist_ok=True)

        for f in files:
            file_path = out_dir / f.path
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_text(f.content, encoding="utf-8")
            print(f"Wrote {file_path} (version {f.version})")

        print(f"\nDone. {len(files)} file(s) written to {out_dir}")
    finally:
        db.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python -m app.extract_build <build_id>")
        sys.exit(1)
    extract(sys.argv[1])
