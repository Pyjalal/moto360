# One image: build the React app, then serve it and the API from FastAPI on one origin.
FROM node:22-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 MOTO360_DB=/tmp/moto360.sqlite3
WORKDIR /app
# Vision (ultralytics + torch) is left out on purpose: it needs far more memory than a
# small machine has. vision.py already treats it as optional; camera start returns 409.
RUN pip install "fastapi>=0.115,<1" "uvicorn[standard]>=0.30,<1" "opencv-python-headless>=4.8,<5" "numpy<3" python-multipart
COPY backend/ backend/
COPY companion/ companion/
COPY data/ data/
COPY --from=web /web/dist frontend/dist
EXPOSE 8080
CMD ["python", "-m", "uvicorn", "main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8080"]
