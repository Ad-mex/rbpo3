from contextlib import asynccontextmanager
from fastapi import FastAPI

from src.order_service.core.db.connection import init_order_db
from src.order_service.api.routes import router as orders_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_order_db()
    yield


app = FastAPI(
    title="Order Service",
    description="orders + outbox (RabbitMQ)",
    lifespan=lifespan,
)

app.include_router(orders_router, prefix="")

# service route to check if the service is running
@app.get("/", include_in_schema=False)
async def root():
    return {"service": "ok", "name": "order_service", "docs": "/docs"}