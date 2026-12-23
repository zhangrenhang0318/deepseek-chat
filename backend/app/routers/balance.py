import httpx
from fastapi import APIRouter, Depends, HTTPException, status

from .. import deepseek
from ..deepseek import DeepSeekError
from ..models import User
from ..schemas import BalanceOut
from ..security import get_current_user

router = APIRouter(prefix="/api", tags=["balance"])


@router.get("/balance", response_model=BalanceOut)
async def balance(_: User = Depends(get_current_user)) -> BalanceOut:
    try:
        data = await deepseek.get_balance()
    except DeepSeekError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)
        ) from exc
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=f"查询余额失败：{exc}"
        ) from exc
    return BalanceOut(**data)
