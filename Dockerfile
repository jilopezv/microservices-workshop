FROM python:3.13-slim AS backend
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    LAB_DATA_DIR=/data \
    LAB_TRACE_STDOUT=1
WORKDIR /app
COPY inventory-lab/*.py ./
RUN mkdir /data && chown 10001:10001 /data
USER 10001:10001

FROM backend AS inventory
ARG RELEASE_SHA=local
ENV LAB_RELEASE=$RELEASE_SHA
EXPOSE 8766
CMD ["python", "inventory.py", "--host", "0.0.0.0"]

FROM backend AS orders
EXPOSE 8765
CMD ["python", "orders.py", "--host", "0.0.0.0", "--inventory-url", "http://inventory:8766", "--checkpoint"]

FROM nginx:1.28-alpine AS frontend
ENV NGINX_ENTRYPOINT_LOCAL_RESOLVERS=1 \
    ORDERS_HOST=orders \
    INVENTORY_HOST=inventory
COPY frontend/nginx.conf /etc/nginx/templates/default.conf.template
COPY frontend/index.html frontend/styles.css frontend/app.js /usr/share/nginx/html/
EXPOSE 80
