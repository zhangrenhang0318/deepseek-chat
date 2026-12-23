import logging
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import OperationalError

from . import models  # noqa: F401  确保模型注册到 Base.metadata
from .config import get_settings
from .database import Base, engine
from .routers import auth, balance, chat, conversations

logger = logging.getLogger("uvicorn.error")


def init_db(retries: int = 30, delay: float = 2.0) -> None:
    """创建数据表；容器启动时 MySQL 可能尚未就绪，带重试。"""
    for attempt in range(1, retries + 1):
        try:
            Base.metadata.create_all(bind=engine)
            return
        except OperationalError as exc:
            if attempt == retries:
                raise
            logger.warning("数据库未就绪（第 %s 次重试）：%s", attempt, exc)
            time.sleep(delay)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(title="DeepSeek Chat API", version="1.0.0", lifespan=lifespan)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(conversations.router)
app.include_router(chat.router)
app.include_router(balance.router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
