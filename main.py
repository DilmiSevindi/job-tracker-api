from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends
from sqlmodel import Session, text
from database import create_db_and_tables, get_session


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    yield


app = FastAPI(title="Job Application Tracker API", lifespan=lifespan)


@app.get("/health")
def health_check(session: Session = Depends(get_session)):
    session.exec(text("SELECT 1"))
    return {"status": "ok", "database": "mysql connected"}