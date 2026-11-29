FROM node:24-alpine AS api-docs
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci --omit=dev --ignore-scripts

FROM nginx:1.28-alpine

ENV NGINX_ENTRYPOINT_LOCAL_RESOLVERS=1 \
    ORDERS_HOST=orders \
    INVENTORY_HOST=inventory \
    MONOLITH_HOST=monolith

COPY nginx.conf /etc/nginx/templates/default.conf.template
COPY index.html styles.css app.js /usr/share/nginx/html/
COPY docs/ /usr/share/nginx/html/docs/
COPY --from=api-docs /app/node_modules/swagger-ui-dist/swagger-ui.css \
    /app/node_modules/swagger-ui-dist/swagger-ui-bundle.js \
    /app/node_modules/swagger-ui-dist/swagger-ui-bundle.js.LICENSE.txt \
    /app/node_modules/swagger-ui-dist/swagger-ui-standalone-preset.js \
    /app/node_modules/swagger-ui-dist/swagger-ui-standalone-preset.js.LICENSE.txt \
    /app/node_modules/swagger-ui-dist/LICENSE \
    /app/node_modules/swagger-ui-dist/NOTICE \
    /usr/share/nginx/html/docs/
EXPOSE 80
