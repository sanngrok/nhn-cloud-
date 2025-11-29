# app/api/routes_gallery.py

from glob import glob

from fastapi import APIRouter, Request
from fastapi.templating import Jinja2Templates

router = APIRouter(prefix="/gallery")
templates = Jinja2Templates(directory="app/templates")


@router.get("")
def gallery_list(request: Request):
    """
    /outputs 폴더에 저장된 이미지를 갤러리로 보여주는 화면
    """
    user = request.cookies.get("user")

    # 생성된 이미지 파일 목록 수집
    pngs = glob("outputs/*.png")
    jpgs = glob("outputs/*.jpg")
    files = sorted(pngs + jpgs, reverse=True)  # 최신 파일이 위에 오도록 정렬

    # 템플릿에서 사용할 이미지 경로로 변환 (/outputs/...)
    images = [
        "/" + f.replace("\\", "/")  # 윈도우/리눅스 상관없이 슬래시 통일
        for f in files
    ]

    return templates.TemplateResponse(
        "gallery_list.html",
        {
            "request": request,
            "images": images,
            "user": user,
        },
    )
