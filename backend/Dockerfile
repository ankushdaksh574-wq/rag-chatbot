# =============================================
#   Base Image — Python 3.11 slim
# =============================================
FROM python:3.11-slim@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34

# =============================================
#   Working Directory
# =============================================
WORKDIR /app

# =============================================
#   System Dependencies
# =============================================
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# =============================================
#   Install Python Dependencies
# =============================================
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# =============================================
#   Copy Backend Code Only
#   - .env nahi copy karenge — Railway env variables use karega
# =============================================
COPY backend/main.py ./backend/
COPY backend/app/ ./backend/app/

# =============================================
#   Create Required Directories
#   - documents/ = Uploaded PDFs store hongi
#   - chroma_db/ = Vector database store hoga
# =============================================
RUN mkdir -p documents chroma_db

# =============================================
#   Expose Port
#   - Railway PORT env variable khud set karta hai
# =============================================
EXPOSE 8000

# =============================================
#   Start Command
# =============================================
CMD ["sh", "-c", "uvicorn backend.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
