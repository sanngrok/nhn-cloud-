# app/models.py

from sqlalchemy import Column, Integer, String, Text, DateTime, func, ForeignKey
from app.db import Base


class User(Base):
    """사용자 계정 정보를 저장하는 테이블"""
    __tablename__ = "users" 

    id = Column(Integer, primary_key=True, index=True)          # 내부에서 사용하는 사용자 ID
    username = Column(String(50), unique=True, index=True, nullable=False)  # 로그인 ID
    password = Column(String(255), nullable=False)              # 비밀번호(해시값 등 저장용)
    nickname = Column(String(50), unique=True, index=True, nullable=False) # 닉네임


class BoardPost(Base):
    """게시판 글 정보를 저장하는 테이블"""
    __tablename__ = "board_posts"

    id = Column(Integer, primary_key=True, index=True)          # 게시글 번호
    title = Column(String(200), nullable=True)                 # 게시글 제목
    content = Column(Text, nullable=True)                      # 게시글 내용
    author = Column(String(50), nullable=True)                  # 작성자 이름 또는 닉네임
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),           # 생성 시각 자동 기록
    )
    user_id = Column(Integer, ForeignKey("users.id"))
    path = Column(String, nullable=False)
    post_type = Column(String(20), default="gallery", nullable=False) # 'gallery' or 'board'
    likes_count = Column(Integer, default=0, nullable=False)
    dislikes_count = Column(Integer, default=0, nullable=False)

class Comment(Base):
    """댓글 정보를 저장하는 테이블"""
    __tablename__ = "comments"

    id = Column(Integer, primary_key=True, index=True)
    post_id = Column(Integer, ForeignKey("board_posts.id"))
    user_id = Column(Integer, ForeignKey("users.id"))
    author = Column(String(50), nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
    )


class Like(Base):
    """게시글 좋아요 정보를 저장하는 테이블"""
    __tablename__ = "likes"

    id = Column(Integer, primary_key=True, index=True)
    post_id = Column(Integer, ForeignKey("board_posts.id"))
    user_id = Column(Integer, ForeignKey("users.id"))


class Dislike(Base):
    """게시글 싫어요 정보를 저장하는 테이블"""
    __tablename__ = "dislikes"

    id = Column(Integer, primary_key=True, index=True)
    post_id = Column(Integer, ForeignKey("board_posts.id"))
    user_id = Column(Integer, ForeignKey("users.id"))