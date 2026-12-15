FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN groupadd -r labhub && useradd -r -g labhub -s /usr/sbin/nologin labhub \
    && mkdir -p /var/lib/labhub/audit \
    && chown labhub:labhub /var/lib/labhub/audit

WORKDIR /app
COPY app/ /app/

USER labhub
EXPOSE 8080
CMD ["python3", "/app/server.py"]
