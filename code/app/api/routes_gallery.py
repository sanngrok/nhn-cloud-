# app/api/routes_gallery.py

from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from fastapi.responses import RedirectResponse

from app.db import get_db
from app.models import BoardPost, User

router = APIRouter(prefix="/gallery")
templates = Jinja2Templates(directory="app/templates")


@router.get("/")
def gallery_list(
    request: Request,
    db: Session = Depends(get_db),
):
    """
    /outputs 폴더에 저장된 이미지를 갤러리로 보여주는 화면
    """
    username = request.cookies.get("user")
    images = []

    if username:
        user = db.query(User).filter(User.username == username).first()
        if user:
            # DB에서 현재 로그인된 사용자의 이미지들만 가져옴
            images = (
                db.query(BoardPost)
                .filter(BoardPost.user_id == user.id)
                .order_by(BoardPost.created_at.desc())
                .all()
            )

    return templates.TemplateResponse(
        "gallery_list.html",
        {
            "nickname" : db.query(User).filter(User.username == username).first().nickname if username else "",
            "request": request,
            "images": images,
            "user": username,
            "posts" : images,
        },
    )

@router.get("/{post_id}")
def gallery_detail(
    request: Request,
    post_id: int,
    db: Session = Depends(get_db),
):
    """
    /gallery/{post_id}로 요청이 들어오면, 해당 post_id에 해당하는 게시글을 보여주는 화면
    """
    username = request.cookies.get("user")
    post = db.query(BoardPost).filter(BoardPost.id == post_id).first()
    nickname = db.query(User).filter(User.username == username).first().nickname if username else ""
    
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    return templates.TemplateResponse(
        "gallery_detail.html",
        {
            "nickname" : nickname,
            "request": request,
            "images": post,
            "user": username,
            "post" : post,
        },
    )
