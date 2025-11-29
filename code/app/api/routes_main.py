# app/api/routes_main.py
from fastapi import APIRouter, Request, Form, Depends
from requests import Session
from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates
from app.db import get_db
from app.models import User

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


@router.get("/")
def landing(request: Request, db: Session = Depends(get_db)):
    """
    서비스 메인 화면
    """
    # 로그인 쿠키가 있으면 사용자 이름으로 표시
    user = request.cookies.get("user")
    nickname = None
    if user:
        user_obj = db.query(User).filter(User.username == user).first()
        if user_obj:
            nickname = user_obj.nickname

    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "user": user,
            "nickname": nickname,
        },
    )
