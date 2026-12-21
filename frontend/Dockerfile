# =============================================
#   Stage 1 — Build React App
#   Node 22 — React 19 + Vite 8 ke liye
# =============================================
FROM node:22-alpine@sha256:83d923b3c7447fd998cbada9d918d67f64efc7375a104f4ce681f0e8cd496400 AS builder

WORKDIR /app

# Install dependencies
# context = frontend/ folder hai — seedha copy karo
COPY package*.json ./
RUN npm install --legacy-peer-deps

COPY index.html vite.config.js ./
COPY src/ ./src/
COPY public/ ./public/

# Build React app
RUN npm run build

# =============================================
#   Stage 2 — Serve with Nginx
# =============================================
FROM nginx:alpine@sha256:25a0ee122bb000ec1286aa01f6dd34c8e01fb1a2c730e723398c513093cdc2c8

RUN apk add --no-cache --upgrade 'busybox>=1.37.0-r35' 'busybox-binsh>=1.37.0-r35' 'ssl_client>=1.37.0-r35'

# Copy built files to nginx
COPY --from=builder /app/dist /usr/share/nginx/html

COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]