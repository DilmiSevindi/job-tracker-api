from datetime import date
from enum import Enum
from typing import Optional
from sqlmodel import SQLModel, Field


class ApplicationStatus(str, Enum):
    applied = "applied"
    interviewing = "interviewing"
    offer = "offer"
    rejected = "rejected"


# ---------- USER MODELS ----------
class User(SQLModel, table=True):
    __tablename__ = "users"
    id: Optional[int] = Field(default=None, primary_key=True)
    email: str = Field(unique=True, index=True, max_length=150)
    full_name: str = Field(max_length=120)
    hashed_password: str = Field(max_length=255)
    target_role: Optional[str] = Field(default=None, max_length=120)
    bio: Optional[str] = Field(default=None, max_length=500)
    avatar_url: Optional[str] = Field(default=None, max_length=255)


class UserRegister(SQLModel):
    full_name: str
    email: str
    password: str


class UserLogin(SQLModel):
    email: str
    password: str


class UserPublic(SQLModel):
    id: int
    email: str
    full_name: str
    target_role: Optional[str] = None
    bio: Optional[str] = None
    avatar_url: Optional[str] = None


class UserProfileUpdate(SQLModel):
    full_name: Optional[str] = None
    target_role: Optional[str] = None
    bio: Optional[str] = None


# ---------- JOB APPLICATION MODELS ----------
class JobApplicationBase(SQLModel):
    company: str = Field(index=True, max_length=120)
    role: str = Field(max_length=120)
    status: ApplicationStatus = Field(default=ApplicationStatus.applied)
    applied_date: date = Field(default_factory=date.today)
    job_url: Optional[str] = Field(default=None, max_length=500)
    notes: Optional[str] = None


class JobApplication(JobApplicationBase, table=True):
    __tablename__ = "job_applications"
    id: Optional[int] = Field(default=None, primary_key=True)
    owner_id: int = Field(foreign_key="users.id", index=True)


class JobApplicationCreate(JobApplicationBase):
    pass


class JobApplicationUpdate(SQLModel):
    company: Optional[str] = None
    role: Optional[str] = None
    status: Optional[ApplicationStatus] = None
    applied_date: Optional[date] = None
    job_url: Optional[str] = None
    notes: Optional[str] = None