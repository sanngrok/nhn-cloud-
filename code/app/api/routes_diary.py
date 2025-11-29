# app/api/routes_diary.py

from fastapi import APIRouter, HTTPException, Depends ,Request
from pydantic import BaseModel
from app.db import get_db
# 방금 만든 서비스 로직을 가져옵니다.
from app.services.diary_service import create_diary_comic

router = APIRouter()

# 요청 받을 데이터 모델 (일기 내용)
class DiaryRequest(BaseModel):
    content: str

@router.post("/generate")
def generate_diary_mic_api(request: DiaryRequest, db=Depends(get_db), user_id: int = 1, title: str = "My Diary", author_name: str = "Anonymous"):
    """
    [POST] /api/diary/generate
    일기 텍스트를 받아서 -> SD3.5로 네컷만화를 그리고 -> 결과 경로를 반환
    """
    if not request.content:
        raise HTTPException(status_code=400, detail="일기 내용을 입력해주세요.")

    try:
        # 서비스(diary_service.py) 호출
        result = create_diary_comic(
        diary_text= request.content,
        db=db,
        user_id=user_id,
        title=title,
        content=request.content,
        author=author_name
        )
        return result
    except Exception as e:
        print(f"Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))