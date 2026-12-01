# syntax=docker.io/docker/dockerfile:1
FROM --platform=$BUILDPLATFORM node:22-alpine AS builder

ENV NODE_ENV=production

WORKDIR /app
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm ci --no-audit --no-fund

COPY frontend/ ./
RUN npm run generate:api
RUN npm run build

FROM node:22-alpine AS runtime

ENV NODE_ENV=production \
    PORT=5173 \
    VITE_API_BASE_URL= \
    VITE_WS_BASE_URL= \
    VITE_PROXY_TARGET=http://backend:8000

WORKDIR /app
RUN addgroup -S app && adduser -S app -G app
COPY --from=builder /app/dist ./dist
COPY --from=builder /app/index.html ./index.html
COPY frontend/public ./public

USER app
EXPOSE 5173

# serve the static build through a tiny static server; nginx is recommended in
# production (see docker-compose.nginx.yml).
CMD ["npx", "vite", "preview", "--host", "0.0.0.0", "--port", "5173"]
