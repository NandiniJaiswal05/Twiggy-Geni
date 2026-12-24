FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TWIGGY_DB=/data/twiggy.db PORT=8080
WORKDIR /app
COPY requirements.txt ./
RUN python -m pip install --no-cache-dir -r requirements.txt && python -m pip check
RUN mkdir -p /data && chown 10001:10001 /data
COPY app.py ./
COPY twiggy ./twiggy
COPY model ./model
COPY static ./static
COPY data/twiggy_genie_v1 ./data/twiggy_genie_v1
USER 10001:10001
RUN python -c "from app import app; from twiggy.commerce import DISHES; assert len(DISHES)==3000"
EXPOSE 8080
CMD ["sh", "-c", "exec python -m uvicorn app:app --host 0.0.0.0 --port ${PORT} --workers 1 --no-access-log"]
