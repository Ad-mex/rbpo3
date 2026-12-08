from src.config import PAYMENT_DATABASE_URL
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from sqlalchemy.orm import declarative_base

engine = create_async_engine(PAYMENT_DATABASE_URL, echo=True)

async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False
)

Base = declarative_base()

async def init_payment_db():
    """Сreates all tables at start"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all) # TODO: check that