from fastapi import Depends
from sqlalchemy.orm import Session

from app.database.base import SessionLocal, get_db


def get_db_session() -> Session:
    return SessionLocal()
