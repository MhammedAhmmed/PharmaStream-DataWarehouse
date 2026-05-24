from dataclasses import dataclass, field

from enums.severity import Severity


# ── Handler result ────────────────────────────────────────────

@dataclass
class HandlerResult:
    success:    bool # False for integrity-blocking flags.
    stream_id:  int | None = None        # PK of the inserted/updated stream row if success = True
    flags:      list[dict] = field(default_factory=list)
    error:      str | None = None

    # Convenience
    @property
    def has_flags(self) -> bool:
        return len(self.flags) > 0

    def add_flag(self, rule_id: str, severity: Severity, evidence: dict):
        self.flags.append({
            'rule_id':  rule_id,
            'severity': severity,
            'evidence': evidence,
        })

