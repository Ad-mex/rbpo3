from contextlib import asynccontextmanager
from fastapi import FastAPI

from src.payment_service.core.db.connection import init_payment_db
from src.payment_service.api.routes import router as payments_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_payment_db()
    yield


app = FastAPI(
    title="Payment Service",
    description="payments + inbox/outbox (RabbitMQ)",
    lifespan=lifespan,
)

app.include_router(payments_router, prefix="")

# service route to check if the service is running
@app.get("/", include_in_schema=False)
async def root():
    return {"service": "ok", "name": "payment_service", "docs": "/docs"}