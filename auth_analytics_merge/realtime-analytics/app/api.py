"""
REST API endpoints.

All endpoints read directly from Redis so they always reflect
the current sliding window, independent of the scheduler cycle.
"""

from fastapi import APIRouter, Depends, HTTPException
from redis.asyncio import Redis

from app.redis_client import get_redis
from app.metrics import compute_metrics
from app.topics import StreamKey
from app.window import get_window

router = APIRouter(prefix="/analytics", tags=["analytics"])


# ── Dependency ────────────────────────────────────────────────────────────────

async def _redis() -> Redis:
    return await get_redis()


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/factories/top")
async def get_top_factories(redis: Redis = Depends(_redis)):
    """Top producing factories in the current sliding window."""
    metrics = await compute_metrics(redis)
    return {
        "window_seconds": metrics.get("window_seconds", 60),
        "top_factories":  metrics["top_factories"],
        "total_events":   metrics["total_factory_events"],
    }


@router.get("/medicines/top")
async def get_top_medicines(redis: Redis = Depends(_redis)):
    """Most requested medicines in the current sliding window."""
    metrics = await compute_metrics(redis)
    return {
        "top_medicines": metrics["top_medicines"],
        "total_events":  metrics["total_medicine_events"],
    }


@router.get("/rejections/rate")
async def get_rejection_rate(redis: Redis = Depends(_redis)):
    """Rejection rate and breakdown in the current sliding window."""
    metrics = await compute_metrics(redis)
    return {
        "rejection_rate":           metrics["rejection_rate"],
        "invalid_signature_rate":   metrics["invalid_signature_rate"],
        "total_rejections":         metrics["total_rejections"],
        "total_invalid_signatures": metrics["total_invalid_signatures"],
        "top_rejections":           metrics["top_rejections"],
        "top_sig_failure_entities": metrics["top_sig_failure_entities"],
    }


@router.get("/pharmacies")
async def get_pharmacy_stats(redis: Redis = Depends(_redis)):
    """Pharmacy order activity in the current sliding window."""
    metrics = await compute_metrics(redis)
    return {
        "avg_orders_per_pharmacy": metrics["avg_orders_per_pharmacy"],
        "active_pharmacies":       metrics["active_pharmacies"],
    }


@router.get("/summary")
async def get_summary(redis: Redis = Depends(_redis)):
    """Full metrics snapshot – same payload pushed via WebSocket."""
    return await compute_metrics(redis)
