from fastapi import FastAPI, Depends, HTTPException, Path
from pydantic import BaseModel
from sqlalchemy.orm import Session
from datetime import datetime
from models import get_db, Task

app = FastAPI()

class TaskCreate(BaseModel):
    title: str

class TaskUpdate(BaseModel):
    done: bool

class TaskRead(BaseModel):
    id: int
    title: str
    done: bool
    created_at: datetime

@app.get("/tasks", response_model=list[TaskRead])
def read_tasks(db: Session = Depends(get_db)):
    tasks = db.query(Task).all()
    return [TaskRead.from_orm(task) for task in tasks]

@app.post("/tasks", response_model=TaskRead)
def create_task(task_create: TaskCreate, db: Session = Depends(get_db)):
    task = Task(title=task_create.title, done=False, created_at=datetime.now())
    db.add(task)
    db.commit()
    db.refresh(task)
    return TaskRead.from_orm(task)

@app.patch("/tasks/{task_id}", response_model=TaskRead)
def update_task(task_id: int = Path(..., gt=0), db: Session = Depends(get_db), task_update: TaskUpdate = None):
    task = db.query(Task).get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if task_update:
        task.done = task_update.done
    db.commit()
    db.refresh(task)
    return TaskRead.from_orm(task)

@app.delete("/tasks/{task_id}")
def delete_task(task_id: int = Path(..., gt=0), db: Session = Depends(get_db)):
    task = db.query(Task).get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    db.delete(task)
    db.commit()