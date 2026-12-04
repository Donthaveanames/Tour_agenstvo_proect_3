
from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session
from database import get_db
from models import Person


def ensure_owner(obj, user: Person) -> None:
    if obj.owner_id != user.id:
        raise HTTPException(
            status_code=403,
            detail="You can modify only your own records",
        )