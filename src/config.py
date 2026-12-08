from pathlib import Path
from dotenv import load_dotenv

# .env file is located next to this file: src/.env
_ENV_PATH = Path(__file__).resolve().parent / ".env"
load_dotenv(_ENV_PATH)

# gets URLs from .env with errors handling
def _require_env(name: str) -> str:
    value = __import__("os").environ.get(name, "").strip()
    if not value:
        raise RuntimeError(
            f"Environment variable {name} is not set. "
            f"Check {_ENV_PATH} or export in shell."
        )
    return value


ORDER_DATABASE_URL = _require_env("ORDER_DATABASE_URL")     # URL where order_service DB (PostgreSQL) is located
PAYMENT_DATABASE_URL = _require_env("PAYMENT_DATABASE_URL")     # URL where payment_service DB (PostgreSQL) is located
RABBIT_URL = _require_env("RABBIT_URL")     # URL where RabbitMQ is located