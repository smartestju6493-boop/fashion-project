FROM apache/airflow:2.8.1

# 1. Root 권한으로 전환 (시스템 패키지 설치를 위해)
USER root

# 2. 시스템 패키지 업데이트 및 필수 의존성 설치
# (Playwright가 필요로 하는 리눅스 라이브러리들입니다)
RUN apt-get update && apt-get install -y \
    libglib2.0-0 \
    libnss3 \
    libnspr4 \
    libdbus-1-3 \
    libatk1.0-0 \
    libcups2 \
    libdrm2 \
    libxcb1 \
    libxkbcommon0 \
    libx11-6 \
    libxcomposite1 \
    libxdamage1 \
    libxext6 \
    libxfixes3 \
    libxrandr2 \
    libgbm1 \
    libpango-1.0-0 \
    libcairo2 \
    libasound2 \
    && apt-get clean

# 3. 다시 Airflow 계정으로 전환 (보안 및 실행 권한 위해 필수)
USER airflow

# 4. 파이썬 라이브러리 설치
COPY requirements.txt /requirements.txt
RUN pip install --no-cache-dir -r /requirements.txt

# 5. Playwright 브라우저 설치
RUN python -m playwright install chromium