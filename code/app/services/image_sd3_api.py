import os
import time
import secrets
from io import BytesIO
from typing import Optional, Dict, Any

import httpx  # [필수] requests 대신 비동기 통신 라이브러리 사용
from PIL import Image
from sqlalchemy.orm import Session

from app.core.config import settings
# [핵심] DB 모델 이름 충돌 방지 (BoardPost 테이블에 저장)
from app.models import BoardPost as ImageModel 

# Stability AI SD3/SD3.5 이미지 생성 엔드포인트
SD35_API_URL = "https://api.stability.ai/v2beta/stable-image/generate/sd3"
SD35_API_KEY = settings.SD35_API_KEY

# 생성된 이미지를 저장할 로컬 폴더
os.makedirs("outputs", exist_ok=True)


async def generate_image_from_sd3(
    prompt: str,
    db: Session,
    user_id: int,
    # ----------------------------------------
    # [필수] 라우터와 서비스에서 넘겨주는 메타데이터
    title: str,
    content: str,
    author: str,
    # ----------------------------------------
    negative_prompt: Optional[str] = None,
    aspect_ratio: str = "4:5",
    seed: Optional[int] = None,
    output_format: str = "jpeg", 
    save_file: bool = True
) -> Dict[str, Any]:
    
    # 1. API 키 확인
    if not SD35_API_KEY:
        raise RuntimeError("SD35_API_KEY 환경변수가 설정되어 있지 않습니다.")

    # 2. 시드값 설정
    if seed is None:
        seed = secrets.randbelow(2**31)

    headers = {
        "authorization": f"Bearer {SD35_API_KEY}",
        "accept": "image/*",
    }

    # 3. 요청 데이터 구성
    data: Dict[str, Any] = {
        "prompt": prompt,
        "output_format": output_format,
        "aspect_ratio": aspect_ratio,
        "seed": seed,
        "model": "sd3.5-medium",
        "mode": "text-to-image",
    }
    if negative_prompt:
        data["negative_prompt"] = negative_prompt

    print(f"[SD3.5 API] request: aspect_ratio={aspect_ratio}, seed={seed}, save_file={save_file}")

    # 4. [핵심] 실제 비동기 API 호출 (httpx 사용)
    # files={"none": ""} 는 multipart/form-data 형식을 맞추기 위한 트릭입니다.
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            SD35_API_URL,
            headers=headers,
            data=data,
            files={"none": ""}, 
            timeout=120.0
        )

    if resp.status_code != 200:
        raise RuntimeError(f"SD3.5 API error: {resp.status_code} {resp.text}")

    # 응답 헤더에 seed 값이 있으면 갱신
    header_seed = resp.headers.get("seed")
    if header_seed is not None:
        try:
            seed = int(header_seed)
        except ValueError:
            pass

    # 5. PIL Image로 변환 (메모리 로드)
    image_bytes = resp.content
    img = Image.open(BytesIO(image_bytes)).convert("RGB")
    width, height = img.size

    file_path = ""

    # 6. save_file이 True일 때만 저장 (최종 결과물 저장용)
    # (diary_service에서 개별 컷 생성할 때는 False로 호출해서 저장을 안 하게 됨)
    if save_file:
        ts = time.strftime("%Y%m%d-%H%M%S")
        filename = f"outputs/sd35_{ts}_seed{seed}.{output_format}"
        
        # (1) 로컬 파일 저장
        img.save(filename)
        file_path = "/" + filename.replace("\\", "/")

        # (2) DB 저장 (제목, 내용, 작성자 포함)
        image_obj = ImageModel(
            user_id=user_id,
            path=file_path,
            title=title,     # DB에 제목 저장
            content=content, # DB에 내용 저장
            author=author    # DB에 작성자 저장
        )
        
        db.add(image_obj)
        db.commit()
        db.refresh(image_obj)
    
    # 7. 결과 반환
    return {
        "path": file_path,
        "width": width,
        "height": height,
        "seed": seed,
        "pil_image": img  # diary_service에서 합치기 위해 이미지 객체 자체를 반환
    }