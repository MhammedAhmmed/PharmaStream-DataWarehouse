import asyncio
import logging
from app.config import settings
from app.redis_client import get_redis
from app.metrics import compute_metrics
from app.broadcaster import manager as ws_manager

logger = logging.getLogger(__name__)


async def aggregation_loop() -> None:
    """Infinite loop: compute → broadcast → sleep."""
    logger.info(
        "Scheduler started – interval=%ds window=%ds",
        settings.SLIDE_INTERVAL_SECONDS,
        settings.WINDOW_SIZE_SECONDS,
    )
    while True:
        try:
            redis   = await get_redis()
            metrics = await compute_metrics(redis)

            logger.debug(
                "Metrics snapshot – factories=%d medicines=%d rejections=%d ws_clients=%d",
                metrics["total_factory_events"],
                metrics["total_medicine_events"],
                metrics["total_rejections"],
                ws_manager.connection_count,
            )

            await ws_manager.broadcast(metrics)

        except asyncio.CancelledError:
            logger.info("Scheduler cancelled – exiting.")
            break
        except Exception as exc:
            logger.exception("Scheduler cycle error: %s", exc)

        await asyncio.sleep(settings.SLIDE_INTERVAL_SECONDS)
