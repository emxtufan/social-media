FROM node:24-bookworm-slim AS build
WORKDIR /app
COPY package*.json ./
RUN npm ci --legacy-peer-deps
COPY src src
COPY public public
COPY tsconfig.json vite.config.ts index.html ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd --create-home esa && mkdir -p /data/media && chown -R esa:esa /data
COPY --from=build /app/dist dist
COPY server server
COPY migrations migrations
COPY alembic.ini .
USER esa
CMD ["uvicorn","server.main:app","--host","0.0.0.0","--port","8000","--no-access-log","--proxy-headers","--forwarded-allow-ips=*"]
