from app.db.database import SessionLocal
from app.db.models import GeneratedFile
from app.sandbox.runner import run_sandbox

db = SessionLocal()
files = [
    {"path": f.path, "content": f.content}
    for f in db.query(GeneratedFile)
    .filter(GeneratedFile.build_id == "7fa7614d-63cb-4e88-8762-fc1c1c5b9e60")
    .all()
]
print(f"Found {len(files)} files")
result = run_sandbox(files)
print("RESULT:", result)