from fastapi import FastAPI, File, Form, UploadFile, HTTPException
from fastapi.responses import JSONResponse, FileResponse
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd
import os
from typing import List
from pydantic import BaseModel
from werkzeug.utils import secure_filename

app = FastAPI()

# CORS setup
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # change to your React URL in production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Constants
EXCEL_FILE = "tasks.xlsx"
UPLOAD_FOLDER = "uploads"
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif"}

if not os.path.exists(UPLOAD_FOLDER):
    os.makedirs(UPLOAD_FOLDER)


# ---------- Excel Helpers ----------
def init_excel():
    if not os.path.exists(EXCEL_FILE):
        df = pd.DataFrame(columns=["id", "task", "status", "image"])
        df.to_excel(EXCEL_FILE, index=False)


def read_tasks():
    return pd.read_excel(EXCEL_FILE)


def write_tasks(df):
    df.to_excel(EXCEL_FILE, index=False)


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


init_excel()


# ---------- Models ----------
class Task(BaseModel):
    id: int
    task: str
    status: int
    image: str | None = None


# ---------- Routes ----------

# Serve uploaded images
@app.get("/uploads/{filename}")
def get_uploaded_file(filename: str):
    file_path = os.path.join(UPLOAD_FOLDER, filename)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File not found")
    return FileResponse(file_path)


# Get all tasks
@app.get("/tasks", response_model=List[Task])
def get_tasks():
    df = read_tasks()
    df = df.fillna("")
    return df.to_dict(orient="records")


# Add new task (with optional image)
@app.post("/tasks")
async def add_task(task: str = Form(...), image: UploadFile = File(None)):
    df = read_tasks()
    new_id = int(df["id"].max() + 1) if not df.empty else 1

    image_path = ""
    if image and allowed_file(image.filename):
        filename = secure_filename(f"{new_id}_{image.filename}")
        file_path = os.path.join(UPLOAD_FOLDER, filename)
        with open(file_path, "wb") as f:
            f.write(await image.read())
        image_path = f"/uploads/{filename}"

    new_task = pd.DataFrame(
        [{"id": new_id, "task": task, "status": 0, "image": image_path}]
    )
    df = pd.concat([df, new_task], ignore_index=True)
    write_tasks(df)

    return JSONResponse(content={"message": "Task added"}, status_code=201)


# Update task
@app.put("/tasks/{task_id}")
async def update_task(task_id: int, task: str = Form(None), image: UploadFile = File(None)):
    df = read_tasks()
    if task_id not in df["id"].values:
        raise HTTPException(status_code=404, detail="Task not found")

    if task:
        df.loc[df["id"] == task_id, "task"] = task

    if image and allowed_file(image.filename):
        filename = secure_filename(f"{task_id}_{image.filename}")
        file_path = os.path.join(UPLOAD_FOLDER, filename)
        with open(file_path, "wb") as f:
            f.write(await image.read())
        df.loc[df["id"] == task_id, "image"] = f"/uploads/{filename}"

    write_tasks(df)
    return {"message": "Task updated"}


# Mark complete
@app.put("/tasks/{task_id}/complete")
def complete_task(task_id: int):
    df = read_tasks()
    if task_id in df["id"].values:
        df.loc[df["id"] == task_id, "status"] = 1
        write_tasks(df)
        return {"message": "Task completed"}
    raise HTTPException(status_code=404, detail="Task not found")


# Delete task
@app.delete("/tasks/{task_id}")
def delete_task(task_id: int):
    df = read_tasks()
    if task_id in df["id"].values:
        df = df[df["id"] != task_id]
        write_tasks(df)
        return {"message": "Task deleted"}
    raise HTTPException(status_code=404, detail="Task not found")


# ---------- Run ----------
# Run with:  uvicorn main:app --reload
