# app/models.py

from sqlalchemy import Column, Integer, String, Text, DateTime, func
from app.db import Base


class User(Base):
    """사용자 계정 정보를 저장하는 테이블"""
    __tablename__ = "users" 

    id = Column(Integer, primary_key=True, index=True)          # 내부에서 사용하는 사용자 ID
    username = Column(String(50), unique=True, index=True, nullable=False)  # 로그인 ID
    password = Column(String(255), nullable=False)              # 비밀번호(해시값 등 저장용)


class BoardPost(Base):
    """게시판 글 정보를 저장하는 테이블"""
    __tablename__ = "board_posts"

    id = Column(Integer, primary_key=True, index=True)          # 게시글 번호
    title = Column(String(200), nullable=False)                 # 게시글 제목
    content = Column(Text, nullable=False)                      # 게시글 내용
    author = Column(String(50), nullable=True)                  # 작성자 이름 또는 닉네임
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),                              # 생성 시각 자동 기록
    )
