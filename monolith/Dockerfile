FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LAB_DATA_DIR=/data \
    LAB_TRACE_STDOUT=1 \
    WORKSHOP_RESET_ENABLED=1

WORKDIR /app
COPY workshop_core/*.py ./workshop_core/
COPY monolith/*.py monolith/openapi.json ./monolith/

RUN mkdir /data && chown 10001:10001 /data
USER 10001:10001
EXPOSE 8767
CMD ["python", "-m", "monolith.app", "--host", "0.0.0.0"]
