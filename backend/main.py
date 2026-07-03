import logging
import time
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from backend.app.routes.upload import router as upload_router
from backend.app.routes.chat import router as chat_router
from backend.app.routes.summary import router as summary_router

logging.basicConfig(
    level   = logging.INFO,
    format  = "%(asctime)s | %(levelname)-8s | %(message)s",
    datefmt = "%H:%M:%S"
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title       = "RAG Chatbot API",
    description = "Upload PDF documents and ask intelligent questions about them.",
    version     = "1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins      = ["*"],
    allow_credentials  = True,
    allow_methods      = ["*"],
    allow_headers      = ["*"],
)

@app.middleware("http")
async def log_requests(request: Request, call_next):
    if request.method == "OPTIONS":
        return await call_next(request)
    start = time.time()
    logger.info(f"→  {request.method:<6} {request.url.path}")
    response = await call_next(request)
    duration = round((time.time() - start) * 1000, 1)
    status   = response.status_code
    if status >= 500:
        logger.error  (f"←  {status} {request.url.path} [{duration}ms] ❌ SERVER ERROR")
    elif status >= 400:
        logger.warning(f"←  {status} {request.url.path} [{duration}ms] ⚠️  CLIENT ERROR")
    else:
        logger.info   (f"←  {status} {request.url.path} [{duration}ms] ✅")
    return response

app.include_router(upload_router,  prefix="/api", tags=["Upload"])
app.include_router(chat_router,    prefix="/api", tags=["Chat"])
app.include_router(summary_router, prefix="/api", tags=["Summary"])

@app.get("/", tags=["Health"])
async def root():
    logger.info("Health check pinged")
    return {
        "status" : "Server is running successfully.",
        "docs"   : "http://localhost:8000/docs",
    }

if __name__ == "__main__":
    import uvicorn