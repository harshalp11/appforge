python
from fastapi import FastAPI, HTTPException, Depends, Body
from pydantic import BaseModel
from sqlalchemy.orm import Session
from datetime import datetime
from models import get_db, Task

app = FastAPI()

class TaskCreate(BaseModel):
    title: str

class TaskUpdate(BaseModel):
    done: bool

class TaskResponse(BaseModel):
    id: int
    title: str
    done: bool
    created_at: datetime

@app.get("/tasks", response_model=list[TaskResponse])
def read_tasks(db: Session = Depends(get_db)):
    tasks = db.query(Task).all()
    return [TaskResponse.from_orm(task) for task in tasks]

@app.post("/tasks", response_model=TaskResponse)
def create_task(task: TaskCreate, db: Session = Depends(get_db)):
    new_task = Task(title=task.title, done=False, created_at=datetime.now())
    db.add(new_task)
    db.commit()
    db.refresh(new_task)
    return TaskResponse.from_orm(new_task)

@app.patch("/tasks/{task_id}", response_model=TaskResponse)
def update_task(task_id: int, db: Session = Depends(get_db), task_data: TaskUpdate = Body(...)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    task.done = task_data.done
    db.commit()
    db.refresh(task)
    return TaskResponse.from_orm(task)

@app.delete("/tasks/{task_id}")
def delete_task(task_id: int, db: Session = Depends(get_db)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    db.delete(task)
    db.commit()
    return {"detail": "Task deleted"}
