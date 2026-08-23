"""
One-off test script: constructs the KNOWN-GOOD, hand-fixed todo app
directly in code, then runs it through Tester and Deployer to prove
their wiring works end-to-end, independent of whether Coder/Fixer can
produce passing code on their own.
"""

from app.agents.tester import run_tester
from app.deploy.deployer_client import deploy_build

KNOWN_GOOD_MAIN_PY = '''from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from datetime import datetime
from typing import Optional
from models import get_db, Task, Base, engine

app = FastAPI()
Base.metadata.create_all(bind=engine)

class TaskCreate(BaseModel):
    title: str

class TaskUpdate(BaseModel):
    done: Optional[bool] = None

@app.get("/tasks")
def read_tasks(db: Session = Depends(get_db)):
    tasks = db.query(Task).all()
    return tasks

@app.post("/tasks")
def create_task(task: TaskCreate, db: Session = Depends(get_db)):
    new_task = Task(title=task.title, created_at=datetime.utcnow())
    db.add(new_task)
    db.commit()
    db.refresh(new_task)
    return new_task

@app.patch("/tasks/{id}")
def update_task(id: int, task_update: TaskUpdate, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task_update.done is not None:
        task.done = task_update.done
    db.commit()
    db.refresh(task)
    return task

@app.delete("/tasks/{id}")
def delete_task(id: int, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    db.delete(task)
    db.commit()
    return id
'''

KNOWN_GOOD_MODELS_PY = '''from sqlalchemy import Column, Integer, String, Boolean, DateTime
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy import create_engine
from datetime import datetime

Base = declarative_base()

class Task(Base):
    __tablename__ = 'Task'
    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, index=True)
    done = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"
engine = create_engine(SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
'''

files = [
    {"path": "generated_app/main.py", "content": KNOWN_GOOD_MAIN_PY},
    {"path": "generated_app/models.py", "content": KNOWN_GOOD_MODELS_PY},
]

print("--- Running Tester against known-good files ---")
test_result = run_tester(files)
print(test_result)

if test_result["success"]:
    print("\n--- Tester passed. Running Deployer ---")
    deploy_result = deploy_build("known-good-test", files)
    print(deploy_result)
else:
    print("\n--- Tester failed, not attempting deploy ---")