# 建置內容是專案根目錄（docker-compose.yml 那一層），需要 frontend/ 與 backend/ 兩個資料夾。

# 1) 建置 React PWA
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package*.json ./
RUN npm ci
COPY frontend ./
RUN npm run build

# 2) Python 後端，順便提供 PWA 靜態檔
FROM python:3.12-slim
WORKDIR /srv
COPY backend/pyproject.toml ./
RUN pip install --no-cache-dir uv && uv pip install --system -r pyproject.toml
COPY backend/app ./app
COPY --from=web /web/dist ./web
ENV TP_DB_PATH=/data/timeportal.db
VOLUME ["/data"]
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
