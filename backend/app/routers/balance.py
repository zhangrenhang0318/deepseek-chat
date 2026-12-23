import logging

import httpx
from fastapi import APIRouter, Depends

from .. import deepseek
from ..deepseek import DeepSeekError
from ..models import User
from ..schemas import BalanceOut
from ..security import get_current_user

logger = logging.getLogger("uvicorn.error")

router = APIRouter(prefix="/api", tags=["balance"])


@router.get("/balance", response_model=BalanceOut | None)
async def balance(_: User = Depends(get_current_user)) -> BalanceOut | None:
    """查询账户余额；上游不支持或查询失败时返回 null，前端显示「—」。"""
    try:
        data = await deepseek.get_balance()
    except DeepSeekError as exc:
        logger.info("余额查询不可用：%s", exc)
        return None
    except httpx.HTTPError as exc:
        logger.warning("余额查询失败：%s", exc)
        return None
    return BalanceOut(**data)
