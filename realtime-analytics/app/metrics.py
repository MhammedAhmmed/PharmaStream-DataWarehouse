import logging
from collections import Counter
from redis.asyncio import Redis

from app.topics import StreamKey
from app.window import get_window, trim_window
from app.config import settings

logger = logging.getLogger(__name__)


def _top_n(entities: list[str], n: int = settings.TOP_N) -> list[dict]:
    """Return top-N entities with their counts, sorted descending."""
    counts = Counter(entities)
    return [
        {"entity": entity, "count": count}
        for entity, count in counts.most_common(n)
    ]


async def compute_metrics(redis: Redis) -> dict:
    """
    Compute all KPIs from the current sliding window.

    Returns a snapshot dict safe for JSON serialisation.
    """
    # ── Trim stale entries first ──────────────────────────────────────────────
    for key in StreamKey:
        await trim_window(redis, key.value)

    # ── Read windows ──────────────────────────────────────────────────────────
    factories_raw  = await get_window(redis, StreamKey.FACTORIES)
    medicines_raw  = await get_window(redis, StreamKey.MEDICINES)
    rejections_raw = await get_window(redis, StreamKey.REJECTIONS)
    sig_fail_raw   = await get_window(redis, StreamKey.INVALID_SIGNATURE)
    pharmacies_raw = await get_window(redis, StreamKey.PHARMACIES)

    # ── Derived counts ────────────────────────────────────────────────────────
    total_events     = len(factories_raw) + len(medicines_raw)
    total_rejections = len(rejections_raw)
    total_sig_fails  = len(sig_fail_raw)

    rejection_rate      = _safe_rate(total_rejections, total_events + total_rejections)
    invalid_sig_rate    = _safe_rate(total_sig_fails,  total_events + total_rejections)

    # Pharmacy average orders
    pharmacy_counts  = Counter(pharmacies_raw)
    avg_orders_per_pharmacy = (
        sum(pharmacy_counts.values()) / len(pharmacy_counts)
        if pharmacy_counts else 0.0
    )

    return {
        "top_factories":            _top_n(factories_raw),
        "top_medicines":            _top_n(medicines_raw),
        "top_rejections":           _top_n(rejections_raw),
        "top_sig_failure_entities": _top_n(sig_fail_raw),
        "rejection_rate":           round(rejection_rate,   4),
        "invalid_signature_rate":   round(invalid_sig_rate, 4),
        "total_factory_events":     len(factories_raw),
        "total_medicine_events":    len(medicines_raw),
        "total_rejections":         total_rejections,
        "total_invalid_signatures": total_sig_fails,
        "avg_orders_per_pharmacy":  round(avg_orders_per_pharmacy, 2),
        "active_pharmacies":        len(pharmacy_counts),
    }


def _safe_rate(numerator: int, denominator: int) -> float:
    if denominator == 0:
        return 0.0
    return numerator / denominator
