from abc import ABC, abstractmethod

from playground.handlers.base import HandlerResult


class BaseRule(ABC):
    rule_id: str = "BASE"
    applies_to: set[str] = set()

    @abstractmethod
    def evaluate(self, event: dict, stream_type: str, result: HandlerResult):
        """
        Inspect the event, add flags to result as needed.
        Set result.success = False if the event must NOT be stored
        (e.g. duplicate PK that would violate a DB unique constraint).
        """
