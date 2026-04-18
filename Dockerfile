FROM python:3.13-slim

WORKDIR /app

# 앱 코드 + pyproject.toml 함께 복사
COPY pyproject.toml .
COPY librarian/ librarian/
COPY config.docker.yaml config.yaml

# 의존성 설치
RUN pip install --no-cache-dir .

# 위키 마운트 포인트
RUN mkdir -p /wikis

EXPOSE 8000

CMD ["python", "-m", "librarian"]
