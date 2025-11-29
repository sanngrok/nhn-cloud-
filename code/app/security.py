# app/security.py

from fastapi import Depends, HTTPException, Request
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import User

# bcrypt 기반 비밀번호 해시/검증용 컨텍스트
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """사용자 비밀번호를 해시로 변환"""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """입력 비밀번호와 저장된 해시값이 일치하는지 확인"""
    return pwd_context.verify(plain_password, hashed_password)


def get_current_user(
    request: Request, db: Session = Depends(get_db)
) -> User:
    """
    요청 쿠키를 기반으로 현재 로그인된 사용자 정보를 가져오는 Dependency
    """
    username = request.cookies.get("user")
    if not username:
        raise HTTPException(status_code=401, detail="Not authenticated")
    user = db.query(User).filter(User.username == username).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    return user
