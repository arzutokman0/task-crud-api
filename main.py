from typing import Optional
from fastapi import FastAPI, HTTPException, Response
from pydantic import BaseModel
from db import get_connection, init_db

app = FastAPI()


@app.on_event("startup")
def on_startup():
    init_db()


def row_to_task(row) -> dict:
    return {
        "id": row["id"],
        "title": row["title"],
        "done": bool(row["done"]),
    }


class TaskCreate(BaseModel):
    title: str


class TaskUpdate(BaseModel):
    title: Optional[str] = None
    done: Optional[bool] = None


@app.get("/")
def read_root():
    return {
        "name": "Task API",
        "version": "1.0",
        "endpoints": ["/tasks"],
    }


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.get("/tasks")
def get_tasks():
    with get_connection() as conn:
        rows = conn.execute("SELECT id, title, done FROM tasks ORDER BY id").fetchall()
    return [row_to_task(r) for r in rows]


@app.get("/tasks/{id}")
def get_task(id: int):
    with get_connection() as conn:
        row = conn.execute(
            "SELECT id, title, done FROM tasks WHERE id = ?",
            (id,),
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Task {id} not found")
    return row_to_task(row)


# Stage 2'de burayı veritabanına bağlayacağız
@app.post("/tasks", status_code=201)
def create_task(task_data: TaskCreate):
    if not task_data.title or task_data.title.strip() == "":
        raise HTTPException(status_code=400, detail="Task title cannot be empty")

    clean_title = task_data.title.strip()

    with get_connection() as conn:
        cursor = conn.execute(
            "INSERT INTO tasks (title, done) VALUES (?, ?)",
            (clean_title, False),
        )
        new_id = cursor.lastrowid
        row = conn.execute(
            "SELECT id, title, done FROM tasks WHERE id = ?",
            (new_id,),
        ).fetchone()

    return row_to_task(row)

# Stage 3'te burayı veritabanına bağlayacağız
@app.put("/tasks/{id}")
def update_task(id: int, task_data: TaskUpdate):
    with get_connection() as conn:
        existing = conn.execute(
            "SELECT id, title, done FROM tasks WHERE id = ?",
            (id,),
        ).fetchone()

        if existing is None:
            raise HTTPException(status_code=404, detail=f"Task {id} not found")

        if task_data.title is None and task_data.done is None:
            raise HTTPException(status_code=400, detail="Request body cannot be empty")

        new_title = existing["title"]
        if task_data.title is not None:
            if task_data.title.strip() == "":
                raise HTTPException(status_code=400, detail="Task title cannot be empty")
            new_title = task_data.title.strip()

        new_done = bool(existing["done"])
        if task_data.done is not None:
            new_done = task_data.done

        conn.execute(
            "UPDATE tasks SET title = ?, done = ? WHERE id = ?",
            (new_title, new_done, id),
        )

        updated = conn.execute(
            "SELECT id, title, done FROM tasks WHERE id = ?",
            (id,),
        ).fetchone()

    return row_to_task(updated)


@app.delete("/tasks/{id}", status_code=204)
def delete_task(id: int):
    with get_connection() as conn:
        cursor = conn.execute("DELETE FROM tasks WHERE id = ?", (id,))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail=f"Task {id} not found")

    return Response(status_code=204)