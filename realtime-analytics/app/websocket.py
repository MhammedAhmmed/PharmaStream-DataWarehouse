import json
import logging
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.broadcaster import manager
from app.redis_client import get_redis
from app.metrics import compute_metrics

logger = logging.getLogger(__name__)

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/dashboard")
async def dashboard_ws(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        # Send an immediate snapshot on connect so the client isn't blank
        # for the first SLIDE_INTERVAL_SECONDS seconds.
        redis   = await get_redis()
        initial = await compute_metrics(redis)
        await websocket.send_text(json.dumps(initial))

        # Keep the connection alive; the scheduler drives further updates.
        # We still read from the socket to detect clean client closes.
        while True:
            # wait for any client message (ping / close frame)
            await websocket.receive_text()

    except WebSocketDisconnect:
        logger.info("WebSocket client disconnected normally.")
    except Exception as exc:
        logger.warning("WebSocket error: %s", exc)
    finally:
        await manager.disconnect(websocket)
