# app/api/routes_gallery_detail.py

from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from fastapi.responses import RedirectResponse

from app.db import get_db
from app.models import BoardPost, User

router = APIRouter(prefix="/gallery")
templates = Jinja2Templates(directory="app/templates")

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

    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    return templates.TemplateResponse(
        "gallery_detail.html",
        {
            "request": request,
            "post": post,
            "user": username,
        },
    )


@router.post("/delete/{post_id}") # 🌟 경로 오타 수정: /detete -> /delete
def gallery_delete(
    request: Request,
    post_id: int,
    db: Session = Depends(get_db),
):
    """
    /gallery/delete/{post_id}로 요청이 들어오면, 해당 post_id에 해당하는 게시글을 삭제하고 갤러리 목록으로 리다이렉트
    """
    username = request.cookies.get("user")
    
    # 🌟 로그인 체크 강화: 유저가 없으면 로그인 페이지로 리다이렉트
    if not username:
        return RedirectResponse(url="/login", status_code=303)
        
    user = db.query(User).filter(User.username == username).first()
    
    # 🌟 사용자 객체 체크: user가 DB에 없으면 로그인 페이지로 리다이렉트
    if not user:
        return RedirectResponse(url="/login", status_code=303)
    
    # 게시글 조회 및 권한 체크
    post = db.query(BoardPost).filter(
        BoardPost.id == post_id, 
        BoardPost.user_id == user.id
    ).first()
    
    if not post:
        raise HTTPException(status_code=404, detail="Post not found or you do not have permission to delete it")

    db.delete(post)
    db.commit()

    return RedirectResponse(url="/gallery", status_code=303) # trailing slash 제거