# [1] Base Image: Python 3.12 슬림 버전 사용
FROM python:3.12-slim

# [2] 시스템 패키지 업데이트 및 필수 도구 설치
# curl, ping: 네트워크 디버깅용
# build-essential: 일부 파이썬 라이브러리 컴파일용
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    iputils-ping \
    && rm -rf /var/lib/apt/lists/*

# [3] 작업 디렉토리 설정
WORKDIR /app

# [4] pip 및 빌드 도구 최신화 (Python 3.12 호환성 필수)
RUN pip install --upgrade pip setuptools wheel

# [5] 의존성 파일 복사 및 설치
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# [6] 소스 코드 복사
COPY src/ ./src/

# [7] PYTHONPATH 설정
ENV PYTHONPATH=/app

# [8] 기본 실행 명령
# (docker-compose에서 command로 덮어씌워지지만 명시적으로 작성)
CMD ["python", "src/main.py"]