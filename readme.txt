# 쉘을 실행하여 Docker 설치
sudo sh ./install-docker.sh

# Docker 컨테이너를 새로 빌드하고, 백그라운드(-d)로 실행
sudo docker compose up -d --build

# 실행 중인 Docker 컨테이너 확인
sudo docker compose ps -a

# 실행 중인 project_day 컨테이너 안으로 들어가기 (개발용 쉘 열기)
sudo docker compose exec project_day bash

# 실행 중인 Docker 컨테이너와 네트워크 종료
sudo docker compose down

# FastAPI 개발 서버 직접 실행 (컨테이너 안에서 실행)
uvicorn app.main:app\
 --host 0.0.0.0 --port 8000 --reload\
 > /var/log/backend.log 2>&1


# Stable Diffusion 3.5 Medium – 지원 화면 비율
'21:9' | '16:9' | '3:2' | '5:4' | '1:1' | '4:5' | '2:3' | '9:16' | '9:2'

#로그 보기
sudo docker exec -it project_day_container tail -f /var/log/backend.log