# app/api/routes_board.py
from datetime import timedelta
from typing import Optional, Dict, Any
# [수정] HTTPException 추가
from fastapi import APIRouter, Request, Form, Depends, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.db import get_db
from app.models import BoardPost, User, Comment, Like, Dislike

router = APIRouter(prefix="/board")
templates = Jinja2Templates(directory="app/templates")

# [추가할 코드] 한국 시간(KST) 변환 필터 정의
# ==========================================
def format_datetime_kst(value):
    if not value:
        return ""
    # UTC 시간에 9시간을 더해 KST로 변환
    kst_time = value + timedelta(hours=9)
    # 원하는 포맷으로 문자열 반환 (예: 2024-05-20 15:30)
    return kst_time.strftime("%Y-%m-%d %H:%M")

# 템플릿 엔진에 필터 등록
templates.env.filters["datetime_kst"] = format_datetime_kst

@router.get("")
def board_list(request: Request, db: Session = Depends(get_db)):
    """
    게시판 목록: post_type이 'board'인 게시글만 가져와서 보여줌
    """
    # [수정] 기존의 잘못된 필터링(BoardPost.id == userid)을 제거하고
    # post_type이 'board'인 글을 최신순으로 조회하도록 변경
    posts = db.query(BoardPost).filter(BoardPost.post_type == "board").order_by(BoardPost.created_at.desc()).all()
    
    user_cookie = request.cookies.get("user")
    nickname = ""
    if user_cookie:
        user_obj = db.query(User).filter(User.username == user_cookie).first()
        if user_obj:
            nickname = user_obj.nickname
    
    return templates.TemplateResponse(
        "board_list.html",
        {
            "request": request, 
            "posts": posts, 
            "user": user_cookie, 
            "nickname": nickname,
        },
    )

# [신규 추가] 갤러리의 일기를 게시판으로 이동(공유)하는 기능
@router.post("/move/{post_id}")
def move_to_board(
    post_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    # 1. 로그인 확인
    user_cookie = request.cookies.get("user")
    if not user_cookie:
        return RedirectResponse("/login", status_code=303)

    user = db.query(User).filter(User.username == user_cookie).first()
    if not user:
        return RedirectResponse("/login", status_code=303)

    # 2. 게시글 조회
    post = db.query(BoardPost).filter(BoardPost.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="게시글을 찾을 수 없습니다.")
    
    # 3. 작성자 본인 확인 (내 일기만 공유 가능)
    if post.user_id != user.id:
         raise HTTPException(status_code=403, detail="본인의 일기만 공유할 수 있습니다.")

    # 4. 상태 변경 (gallery -> board) 및 저장
    post.post_type = "board"
    db.commit()

    # 5. 게시판 목록으로 이동
    return RedirectResponse("/board", status_code=303)

@router.post("/{post_id}/comment")
def add_comment(
    post_id: int,
    request: Request,
    content: str = Form(...),
    db: Session = Depends(get_db),
):
    """
    댓글 추가
    """
    user_cookie = request.cookies.get("user")
    if not user_cookie:
        return RedirectResponse("/login", status_code=303)

    user = db.query(User).filter(User.username == user_cookie).first()
    if not user:
        return RedirectResponse("/login", status_code=303)

    post = db.query(BoardPost).filter(BoardPost.id == post_id).first()
    if not post:
        return RedirectResponse("/board", status_code=303)

    comment = Comment(
        post_id=post.id,
        user_id=user.id,
        author=user.nickname,
        content=content,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)

    return RedirectResponse(f"/board/{post_id}", status_code=303)


@router.post("/{post_id}/like")
def like_post(
    post_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    게시글 좋아요
    """
    user_cookie = request.cookies.get("user")
    if not user_cookie:
        return RedirectResponse("/login", status_code=303)

    user = db.query(User).filter(User.username == user_cookie).first()
    if not user:
        return RedirectResponse("/login", status_code=303)

    post = db.query(BoardPost).filter(BoardPost.id == post_id).first()
    if not post:
        return RedirectResponse("/board", status_code=303)

    existing_like = db.query(Like).filter(
        Like.post_id == post_id, Like.user_id == user.id
    ).first()
    existing_dislike = db.query(Dislike).filter(
        Dislike.post_id == post_id, Dislike.user_id == user.id
    ).first()

    if existing_dislike:
        db.delete(existing_dislike)
        post.dislikes_count -= 1

    if existing_like:
        db.delete(existing_like)
        post.likes_count -= 1
    else:
        new_like = Like(post_id=post_id, user_id=user.id)
        db.add(new_like)
        post.likes_count += 1

    db.commit()
    db.refresh(post)

    return RedirectResponse(f"/board/{post_id}", status_code=303)


@router.post("/{post_id}/dislike")
def dislike_post(
    post_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    게시글 싫어요
    """
    user_cookie = request.cookies.get("user")
    if not user_cookie:
        return RedirectResponse("/login", status_code=303)

    user = db.query(User).filter(User.username == user_cookie).first()
    if not user:
        return RedirectResponse("/login", status_code=303)

    post = db.query(BoardPost).filter(BoardPost.id == post_id).first()
    if not post:
        return RedirectResponse("/board", status_code=303)

    existing_dislike = db.query(Dislike).filter(
        Dislike.post_id == post_id, Dislike.user_id == user.id
    ).first()
    existing_like = db.query(Like).filter(
        Like.post_id == post_id, Like.user_id == user.id
    ).first()
    
    if existing_like:
        db.delete(existing_like)
        post.likes_count -= 1

    if existing_dislike:
        db.delete(existing_dislike)
        post.dislikes_count -= 1
    else:
        new_dislike = Dislike(post_id=post_id, user_id=user.id)
        db.add(new_dislike)
        post.dislikes_count += 1

    db.commit()
    db.refresh(post)

    return RedirectResponse(f"/board/{post_id}", status_code=303)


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

    user_cookie = request.cookies.get("user")
    current_user_id = None
    if user_cookie:
        current_user = db.query(User).filter(User.username == user_cookie).first()
        if current_user:
            current_user_id = current_user.id
            
    comments = db.query(Comment).filter(Comment.post_id == post_id).order_by(Comment.created_at.asc()).all()

    user_liked = False
    user_disliked = False

    # [추가] 작성자 본인 확인 로직
    is_owner = False
    
    if current_user_id:
        user_liked = db.query(Like).filter(Like.post_id == post_id, Like.user_id == current_user_id).first() is not None
        user_disliked = db.query(Dislike).filter(Dislike.post_id == post_id, Dislike.user_id == current_user_id).first() is not None
        
        # 현재 로그인한 유저 ID와 글 작성자(user_id)가 같으면 주인
        if post.user_id == current_user_id:
            is_owner = True
        
    return templates.TemplateResponse(
        "board_detail.html",
        {
            "nickname" : db.query(User).filter(User.username == user_cookie).first().nickname if user_cookie else "",
            "request": request,
            "post": post,
            "user": user_cookie,
            "comments": comments,
            "user_liked": user_liked,
            "user_disliked": user_disliked,
            "is_owner": is_owner,  # [추가] 템플릿으로 플래그 전달
        },
    )
# [신규 추가] 공유 취소 기능 라우터
@router.post("/unshare/{post_id}")
def unshare_post(
    post_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    게시판에 공유된 글을 다시 갤러리(나만 보기)로 되돌리기
    """
    # 1. 로그인 확인
    user_cookie = request.cookies.get("user")
    if not user_cookie:
        return RedirectResponse("/login", status_code=303)

    user = db.query(User).filter(User.username == user_cookie).first()
    if not user:
        return RedirectResponse("/login", status_code=303)

    # 2. 게시글 조회
    post = db.query(BoardPost).filter(BoardPost.id == post_id).first()
    if not post:
        raise HTTPException(status_code=404, detail="게시글을 찾을 수 없습니다.")

    # 3. 권한 확인 (본인 글만 취소 가능)
    if post.user_id != user.id:
        raise HTTPException(status_code=403, detail="본인의 글만 공유를 취소할 수 있습니다.")

    # 4. 상태 변경 (board -> gallery)
    post.post_type = "gallery"
    db.commit()

    # 5. 내 갤러리(내가 쓴 일기) 페이지로 이동
    return RedirectResponse("/gallery", status_code=303)