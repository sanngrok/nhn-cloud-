# app/api/routes_board.py

from fastapi import APIRouter, Request, Form, Depends
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import BoardPost

router = APIRouter(prefix="/board")
templates = Jinja2Templates(directory="app/templates")


@router.get("")
def board_list(request: Request, db: Session = Depends(get_db)):
    """
    게시판 목록
    """
    posts = db.query(BoardPost).order_by(BoardPost.id.desc()).all()
    user = request.cookies.get("user")
    return templates.TemplateResponse(
        "board_list.html",
        {"request": request, "posts": posts, "user": user},
    )


@router.get("/new")
def board_new_form(request: Request):
    """
    글쓰기 화면
    - 로그인 안 되어 있으면 로그인 페이지로 보냄
    """
    user = request.cookies.get("user")
    if not user:
        return RedirectResponse("/login", status_code=303)

    return templates.TemplateResponse(
        "board_new.html",
        {"request": request, "user": user},
    )


@router.post("/new")
def board_new_post(
    request: Request,
    title: str = Form(...),
    content: str = Form(...),
    db: Session = Depends(get_db),
):
    """
    새 글 등록
    - 로그인 상태에서만 작성 가능
    """
    user = request.cookies.get("user")
    if not user:
        # 새로고침 등으로 쿠키가 없어진 경우 방어
        return RedirectResponse("/login", status_code=303)

    post = BoardPost(
        title=title,
        content=content,
        author=user,  # 현재 로그인한 사용자 이름
    )
    db.add(post)
    db.commit()
    db.refresh(post)

    # 글 상세 페이지로 이동 (/board/{id})
    return RedirectResponse(f"/board/{post.id}", status_code=303)


@router.get("/{post_id}")
def board_detail(
    post_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    게시글 상세 보기
    """
    post = db.query(BoardPost).filter(BoardPost.id == post_id).first()
    if not post:
        # 없는 글이면 목록으로
        return RedirectResponse("/board", status_code=303)

    user = request.cookies.get("user")
    return templates.TemplateResponse(
        "board_detail.html",
        {"request": request, "post": post, "user": user},
    )
