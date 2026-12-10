"""
Контракт инициатора на основе секрета (HMAC).

Клиент генерирует случайный секрет, хранит у себя
и передаёт в заголовке X-User-Secret в каждом запросе.

Сервер детерминированно вычисляет:
    user_id = HMAC-SHA256(USER_ID_PEPPER, secret)[:16]  -> UUID

USER_ID_PEPPER - серверный секрет, который никогда не передаётся по сети.

Свойства:
- user_id нельзя вычислить без secret и pepper;
- secret нельзя вычислить из user_id (HMAC one-way);
- утечка user_id не даёт подделать запросы (нужен secret);
- утечка secret даёт доступ только к одному пользователю.

Это НЕ полноценная аутентификация (нет пароля/токена), но строго лучше,
чем доверять body.user_id: клиент больше не передаёт user_id, сервер
вычисляет его сам из секрета.
"""

import hashlib
import hmac as hmac_lib
import os
from uuid import UUID

from fastapi import Header, HTTPException, status


def _get_pepper() -> bytes:
    pepper = os.environ.get("USER_ID_PEPPER", "").strip()
    if not pepper:
        raise RuntimeError(
            "USER_ID_PEPPER env var is not set. Set it in docker-compose.yml "
            "or export in shell. Use a long random string (e.g. openssl rand -hex 32)."
        )
    return pepper.encode()


def derive_user_id(secret: str) -> UUID:
    digest = hmac_lib.new(_get_pepper(), secret.encode(), hashlib.sha256).digest()
    return UUID(bytes=digest[:16])


async def get_current_user_id(
    x_user_secret: str | None = Header(default=None, alias="X-User-Secret"),
) -> UUID:
    if not x_user_secret:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="X-User-Secret header is required",
        )
    if len(x_user_secret) < 16:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="X-User-Secret must be at least 16 characters",
        )
    return derive_user_id(x_user_secret)