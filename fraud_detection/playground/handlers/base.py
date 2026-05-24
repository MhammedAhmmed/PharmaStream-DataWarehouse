# handlers/base.py
# ============================================================
# Base handler and shared utilities for all stream handlers.
# ============================================================

import logging
from abc import ABC, abstractmethod

from enums.event_type import EventType
from enums.severity import Severity
from handlers.handler_result import HandlerResult

from django.db import transaction
from playground.models import FlaggedEvent, EventFlag
from playground.rules.rule_engine import RuleEngine

logger = logging.getLogger(__name__)

# ── Severity weights for aggregate fraud_score ───────────────

_SEVERITY_WEIGHT = {
    'low':      0.10,
    'medium':   0.25,
    'high':     0.45,
    'critical': 0.70,
}

_SEVERITY_RANK = {'low': 0, 'medium': 1, 'high': 2, 'critical': 3}


def compute_fraud_score(flags: list[dict]) -> float:
    score = sum(_SEVERITY_WEIGHT.get(f['severity'], 0) for f in flags)
    return round(min(score, 1.0), 3)


def max_severity(flags: list[dict]) -> Severity:
    if not flags:
        return Severity.LOW
    return max(flags, key=lambda f: _SEVERITY_RANK.get(f['severity'], 0))['severity']


# ── Base handler ──────────────────────────────────────────────

class BaseHandler(ABC):
    """
    Every topic handler inherits from this.
    Subclasses implement:
      - validate(msg)  → raise ValueError with a description if the message is malformed
      - handle(msg)    → write to DB, run fraud checks, return HandlerResult
    """

    def process(self, raw_msg: dict, stream_type: str) -> HandlerResult:
        """Entry point called by the consumer loop."""
        rule_engine = RuleEngine()
        try:
            self.validate(raw_msg)
        except ValueError as exc:
            logger.warning('[%s] Validation failed: %s | msg=%s', stream_type, exc, raw_msg)
            return HandlerResult(success=False, error=str(exc))

        try:
            result = HandlerResult(success=True)
            rule_engine.check_frauds(raw_msg, stream_type, result)
            if result.success:
                self.handle(raw_msg, result)
            self._persist_flags(result, stream_type)
            return result
        except Exception as exc:
            logger.exception('[%s] Unhandled error: %s | msg=%s', stream_type, exc, raw_msg)
            return HandlerResult(success=False, error=str(exc))

    @abstractmethod
    def validate(self, msg: dict):
        """Raise ValueError if required fields are missing or malformed."""

    @abstractmethod
    def handle(self, msg: dict, result: HandlerResult):
        """Write to DB and return a HandlerResult with any fraud flags."""

    # ── Shared helpers ────────────────────────────────────────

    def _require(self, msg: dict, *fields):
        missing = [f for f in fields if not msg.get(f)]
        if missing:
            raise ValueError(f'Missing required fields: {missing}')

    def _persist_flags(self, result: HandlerResult, stream_type: str):
        """
        If the result has any flags, insert a flagged_events row
        and the associated event_flags rows.
        Imported here to avoid circular imports at module level.
        """

        if not result.has_flags or result.stream_id is None:
            return

        score    = compute_fraud_score(result.flags)
        severity = max_severity(result.flags)

        with transaction.atomic():
            flagged, _ = FlaggedEvent.objects.get_or_create(
                stream_type=EventType.absolute(stream_type),
                stream_id=result.stream_id,
                defaults={
                    'fraud_score':  score,
                    'max_severity': severity.value,
                    'status':       FlaggedEvent.Status.OPEN,
                },
            )
            for flag in result.flags:
                EventFlag.objects.get_or_create(
                    flagged_event=flagged,
                    rule_id=flag['rule_id'],
                    defaults={
                        'severity': flag['severity'].value,
                        'evidence': flag['evidence'],
                    },
                )

        logger.info(
            '[%s] Flagged stream_id=%s score=%.3f max_severity=%s flags=%d',
            stream_type, result.stream_id, score, severity, len(result.flags)
        )