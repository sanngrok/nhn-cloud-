import os
import time
from typing import List, Dict, Any
from PIL import Image
from sqlalchemy.orm import Session

# [추가] DB 저장을 위해 모델 가져오기 (PIL Image와 이름 겹침 방지)
from app.models import BoardPost as ImageModel

# LLM 기획 모듈
from app.services.llm_sns import call_llm_diary_plan

# 이미지 생성 모듈
from app.services.image_sd3_api import generate_image_from_sd3

# 결과물 저장 폴더 설정
OUTPUT_DIR = "outputs"
os.makedirs(OUTPUT_DIR, exist_ok=True)


def stitch_images_2x2(images: List[Image.Image], padding: int = 20, bg_color=(255, 255, 255)) -> Image.Image:
    """
    [수정됨] 메모리에 있는 이미지 객체 4개를 받아 2x2 격자로 합친 '새로운 이미지 객체'를 반환합니다.
    (저장은 이 함수 밖에서 합니다)
    """
    if not images:
        raise ValueError("합칠 이미지가 없습니다.")

    # 첫 번째 이미지 기준으로 사이즈 측정 (모두 같다고 가정)
    w, h = images[0].size

    # 전체 캔버스 크기 계산 (여백 포함)
    total_width = (w * 2) + (padding * 3)
    total_height = (h * 2) + (padding * 3)

    # 새 캔버스 생성
    grid_img = Image.new('RGB', (total_width, total_height), color=bg_color)

    # 이미지 붙이기 위치 계산 (좌상, 우상, 좌하, 우하)
    positions = [
        (padding, padding),                        # 1컷
        (w + padding * 2, padding),                # 2컷
        (padding, h + padding * 2),                # 3컷
        (w + padding * 2, h + padding * 2)         # 4컷
    ]

    # 이미지 붙이기
    for i, img in enumerate(images):
        if i < 4:  # 최대 4장까지만 처리
            grid_img.paste(img, positions[i])
            
    return grid_img


async def create_diary_comic(diary_text: str, db: Session, user_id: int, title: str, content: str, author: str) -> Dict[str, Any]:
    """
    일기 텍스트를 받아 네컷만화 이미지와 요약글을 반환하는 메인 서비스 함수.
    """
    
    # 1. LLM에게 네컷만화 기획 요청
    print(f"[Diary Service] LLM 기획 요청: {diary_text[:20]}...")
    plan_data = call_llm_diary_plan(diary_text)
    
    summary_text = plan_data["summary_kr"]
    
    # 공통 프롬프트 조립
    base_prompt = (
        f"{plan_data['style_prompt_en']}, "
        f"{plan_data['character_fixed_en']}, "
        f"{plan_data['atmosphere_fixed_en']}"
    )
    
    negative_prompt = "photorealistic, realistic, 3d render, text, speech bubble, watermark, blurry, ugly, deformed hands, extra fingers"

    # 이미지 객체를 담을 리스트
    generated_pil_images = []
    TARGET_SIZE = (600, 600)
    
    print("[Diary Service] 이미지 4컷 생성 시작...")
    
    # 2. 4컷 이미지 순차적 생성
    for idx, scene_prompt in enumerate(plan_data["scene_prompts_en"]):
        print(f"  - {idx+1}번째 컷 생성 중...")
        
        final_prompt = f"{base_prompt}. Scene: {scene_prompt}. Masterpiece, high quality."
        
        # [이미지 생성] 파일 저장을 끄고(save_file=False) 메모리로 받음
        result = await generate_image_from_sd3(
            prompt=final_prompt,
            negative_prompt=negative_prompt,
            aspect_ratio="1:1",
            seed=None,
            db=db,
            user_id=user_id,
            save_file=False,  
            output_format="jpeg",
            # 개별 컷 생성 시엔 DB 저장을 안 하므로 더미 데이터 전달
            title=title,
            content=content,
            author=author,
        )
        
        # 이미지 크기 최적화 (Resize)
        img = result["pil_image"]
        img.thumbnail(TARGET_SIZE, Image.LANCZOS)
        generated_pil_images.append(img)

    # 3. 이미지 합치기 및 저장
    # 합쳐진 이미지 객체를 받음
    final_grid_img = stitch_images_2x2(generated_pil_images)
 

    # 파일명 생성
    ts = time.strftime("%Y%m%d-%H%M%S")
    final_comic_filename = f"diary_comic_{ts}.jpg" # jpg로 고정
    
    save_path = os.path.join(OUTPUT_DIR, final_comic_filename)
    
    # [수정] JPEG 포맷, 품질 90으로 저장
    final_grid_img.save(save_path, format="JPEG", quality=90)
    
    # 웹 접근 경로 (윈도우 경로인 역슬래시를 슬래시로 변경)
    final_web_path = "/" + save_path.replace("\\", "/")
    
    print(f"[Diary Service] 최종 네컷만화 저장 완료: {save_path}")


    # 4. DB 저장 (순서 수정됨: return 전에 실행해야 함)
    if db and user_id:
        try:
            print(f"[Diary Service] DB 저장 시도: user_id={user_id}, path={save_path}")
            
            # [핵심 수정 3] title, content, author를 포함해서 저장해야 에러가 안 납니다!
            new_image_record = ImageModel(
                user_id=user_id,
                path=final_web_path,
                title=title,      # <--- 추가됨
                content=content,  # <--- 추가됨
                author=author     # <--- 추가됨
            )
            db.add(new_image_record)
            db.commit()
            db.refresh(new_image_record)
            print("[Diary Service] DB 저장 성공")
        except Exception as e:
            print(f"[Diary Service] DB 저장 실패: {e}")
            db.rollback()

    # 5. 최종 결과 반환
    return {
        "comic_image_path": final_web_path,
        "summary": summary_text
    }