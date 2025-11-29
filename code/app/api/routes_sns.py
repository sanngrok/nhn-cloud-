import time
import difflib
from fastapi import APIRouter, Request, Form, Depends
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

# 맞춤법 교정 LLM 함수
from app.services.llm_sns import call_llm_spell_check

# DB 세션 및 유저 모델
from app.db import get_db
from app.models import User

# 일기 서비스 로직
from app.services.diary_service import create_diary_comic

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


# --- [함수] 원본 vs 교정본 비교하여 HTML 생성 ---
def generate_diff_html(original: str, corrected: str) -> str:
    """
    두 문자열을 비교해, 수정된 부분(교정된 부분)을 빨간색으로 표시한 HTML을 반환
    """
    matcher = difflib.SequenceMatcher(None, original, corrected)
    result_html = ""
    
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == 'equal':
            result_html += corrected[j1:j2]
        elif tag == 'replace' or tag == 'insert':
            # 고쳐진 부분 (빨간색, 굵게, 밑줄)
            result_html += f'<span style="color: #ff4b4b; font-weight: bold; text-decoration: underline;">{corrected[j1:j2]}</span>'
        elif tag == 'delete':
            pass
            
    return result_html


# 1. 화면 보여주기
@router.get("/")
def get_sns_page(request: Request, db: Session = Depends(get_db)):
    username = request.cookies.get("user")
    nickname = ""
    if username:
        user_obj = db.query(User).filter(User.username == username).first()
        if user_obj:
            nickname = user_obj.nickname
            
    return templates.TemplateResponse("sns.html", {
        "request": request,
        "defaults": {"topic": ""},
        "user": username,
        "nickname": nickname
    })


# 2. 이미지/만화 생성 요청 처리
@router.post("/api/generate")
async def generate_sns(
    request: Request,
    topic: str = Form(...), # 일기 내용
    title: str = Form(...), # [중요] 제목 받기
    db: Session = Depends(get_db)
):
    start = time.time()
    
    if not topic:
        return {"ok": False, "error": "일기 내용을 입력해주세요."}

    # 현재 로그인한 유저 ID 찾기
    username = request.cookies.get("user")
    current_user_id = 1 # 기본값
    nickname = "익명"

    if username:
        user_obj = db.query(User).filter(User.username == username).first()
        if user_obj:
            current_user_id = user_obj.id
            nickname = user_obj.nickname

    try:
        # [수정] 서비스 함수에 필요한 모든 인자(title, content, author) 전달
        result = await create_diary_comic(
            diary_text=topic, 
            db=db, 
            user_id=current_user_id,
            title=title,       # 제목 전달
            content=topic,     # 원본 일기 내용 전달
            author=nickname    # 작성자 닉네임 전달
        )
        
        elapsed = round(time.time() - start, 2)
        
        # 요약글 리스트/문자열 처리
        summary_data = result["summary"]
        
        if isinstance(summary_data, list):
            caption_text = "\n".join(summary_data)
        else:
            caption_text = str(summary_data)

        return {
            "ok": True,
            "elapsed_sec": elapsed,
            "image": {
                "path": result["comic_image_path"] 
            },
            "llm": {
                "caption": caption_text,
                "image_prompt": "Generated via AI Diary Service (4-panel comic)", 
                "negative_prompt": "Standard Webtoon Negative Prompt"
            }
        }

    except Exception as e:
        print(f"Error in sns generation: {e}")
        return {"ok": False, "error": str(e)}


# 3. 맞춤법 교정 요청 처리
@router.post("/api/spellcheck")
async def spellcheck_sns(
    text: str = Form(...)
):
    if not text:
        return {"ok": False, "error": "텍스트가 없습니다."}

    try:
        # 1. LLM에게 교정 요청
        result = call_llm_spell_check(text)
        
        # LLM 결과에서 corrected 키를 가져오거나, 없으면 원본 사용
        corrected_text = result.get("corrected", text)
        
        # 2. 원본과 비교해 빨간색 태그 입힌 HTML 생성
        diff_html = generate_diff_html(text, corrected_text)
        
        return {
            "ok": True,
            "original": text,
            "corrected": corrected_text,
            "diff_html": diff_html 
        }
    except Exception as e:
        print(f"Spellcheck error: {e}")
        return {"ok": False, "error": str(e)}