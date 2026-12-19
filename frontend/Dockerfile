# =============================================
#   Stage 1 — Build React App
#   Node 22 — React 19 + Vite 8 ke liye
# =============================================
FROM node:22-alpine AS builder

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
FROM nginx:alpine

# Copy built files to nginx
COPY --from=builder /app/dist /usr/share/nginx/html

COPY nginx.conf /etc/nginx/conf.d/default.conf

EXPOSE 80

CMD ["nginx", "-g", "daemon off;"]