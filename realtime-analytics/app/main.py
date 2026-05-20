import asyncio
import logging
import uvicorn
from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.config import settings
from app.redis_client import get_redis, close_redis
from app.kafka_consumer import start_consumer
from app.scheduler import aggregation_loop
from app.api import router as analytics_router
from app.websocket import router as ws_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s – %(message)s",
)
logger = logging.getLogger(__name__)

_background_tasks: list[asyncio.Task] = []


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ── Startup 
    logger.info("Analytics Service starting up …")

    # Warm up Redis connection
    await get_redis()

    # Launch background tasks
    consumer_task  = asyncio.create_task(start_consumer(),    name="kafka-consumer")
    scheduler_task = asyncio.create_task(aggregation_loop(),  name="scheduler")
    _background_tasks.extend([consumer_task, scheduler_task])

    yield
    # ── Shutdown 
    logger.info("Analytics Service shutting down …")
    for task in _background_tasks:
        task.cancel()
    await asyncio.gather(*_background_tasks, return_exceptions=True)
    await close_redis()
    logger.info("Shutdown complete.")


app = FastAPI(
    title="Analytics Service",
    description="Real-time streaming analytics on top of Kafka + Redis.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(analytics_router)
app.include_router(ws_router)


@app.get("/health", tags=["ops"])
async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    uvicorn.run(
        "app.main:app",
        host=settings.API_HOST,
        port=settings.API_PORT,
        reload=False,
    )
