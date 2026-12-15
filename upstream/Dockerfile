FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd -r saas && useradd -r -g saas -s /usr/sbin/nologin saas

WORKDIR /app
COPY app/ /app/

USER saas
EXPOSE 9000
CMD ["python3", "/app/server.py"]
