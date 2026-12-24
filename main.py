import os
import shutil
import uuid
from contextlib import asynccontextmanager
from typing import List, Optional

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session, select, text

from auth import create_access_token, get_current_user, hash_password, verify_password
from database import create_db_and_tables, get_session
from models import (
    ApplicationStatus,
    JobApplication,
    JobApplicationCreate,
    JobApplicationUpdate,
    User,
    UserLogin,
    UserProfileUpdate,
    UserPublic,
    UserRegister,
)

UPLOAD_DIR = "static/uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    yield


app = FastAPI(title="Job Application Tracker API", lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")


# ---------- FRONTEND PAGE ----------
@app.get("/")
def root():
    return FileResponse("static/index.html")


@app.get("/health")
def health_check(session: Session = Depends(get_session)):
    session.exec(text("SELECT 1"))
    return {"status": "ok", "database": "mysql connected"}


# ---------- AUTH ROUTES ----------
@app.post("/auth/register", status_code=201)
def register(payload: UserRegister, session: Session = Depends(get_session)):
    existing = session.exec(select(User).where(User.email == payload.email.lower())).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email is already registered")

    user = User(
        full_name=payload.full_name.strip(),
        email=payload.email.lower().strip(),
        hashed_password=hash_password(payload.password),
    )
    session.add(user)
    session.commit()
    session.refresh(user)

    token = create_access_token(user.id)
    return {"access_token": token, "user": UserPublic.model_validate(user)}


@app.post("/auth/login")
def login(payload: UserLogin, session: Session = Depends(get_session)):
    user = session.exec(select(User).where(User.email == payload.email.lower())).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = create_access_token(user.id)
    return {"access_token": token, "user": UserPublic.model_validate(user)}


# ---------- PROFILE ROUTES ----------
@app.get("/profile", response_model=UserPublic)
def get_profile(current_user: User = Depends(get_current_user)):
    return current_user


@app.patch("/profile", response_model=UserPublic)
def update_profile(
    payload: UserProfileUpdate,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    update_data = payload.model_dump(exclude_unset=True)
    current_user.sqlmodel_update(update_data)
    session.add(current_user)
    session.commit()
    session.refresh(current_user)
    return current_user


@app.post("/profile/avatar", response_model=UserPublic)
def upload_avatar(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    if not file.content_type or not file.content_type.startswith("image/"):
        raise HTTPException(status_code=400, detail="Please upload an image file")

    ext = os.path.splitext(file.filename or "avatar.png")[1].lower() or ".png"
    filename = f"{uuid.uuid4().hex}{ext}"
    filepath = os.path.join(UPLOAD_DIR, filename)

    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    current_user.avatar_url = f"/static/uploads/{filename}"
    session.add(current_user)
    session.commit()
    session.refresh(current_user)
    return current_user


# ---------- JOB APPLICATION CRUD (USER-PRIVATE) ----------
@app.post("/applications", response_model=JobApplication, status_code=201)
def create_application(
    payload: JobApplicationCreate,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    application = JobApplication(**payload.model_dump(), owner_id=current_user.id)
    session.add(application)
    session.commit()
    session.refresh(application)
    return application


@app.get("/applications", response_model=List[JobApplication])
def list_applications(
    status: Optional[ApplicationStatus] = Query(default=None),
    company: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    statement = select(JobApplication).where(JobApplication.owner_id == current_user.id)
    if status:
        statement = statement.where(JobApplication.status == status)
    if company:
        statement = statement.where(JobApplication.company.contains(company))
    return session.exec(statement).all()


@app.get("/applications/{app_id}", response_model=JobApplication)
def get_application(
    app_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    application = session.get(JobApplication, app_id)
    if not application or application.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Job application not found")
    return application


@app.patch("/applications/{app_id}", response_model=JobApplication)
def update_application(
    app_id: int,
    payload: JobApplicationUpdate,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    application = session.get(JobApplication, app_id)
    if not application or application.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Job application not found")

    update_data = payload.model_dump(exclude_unset=True)
    application.sqlmodel_update(update_data)
    session.add(application)
    session.commit()
    session.refresh(application)
    return application


@app.delete("/applications/{app_id}", status_code=204)
def delete_application(
    app_id: int,
    current_user: User = Depends(get_current_user),
    session: Session = Depends(get_session),
):
    application = session.get(JobApplication, app_id)
    if not application or application.owner_id != current_user.id:
        raise HTTPException(status_code=404, detail="Job application not found")
    session.delete(application)
    session.commit()
    return None