from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone


class Clock:
    def now(self) -> datetime:
        raise NotImplementedError


@dataclass(frozen=True, slots=True)
class SystemClock(Clock):
    def now(self) -> datetime:
        return datetime.now(tz=timezone.utc)


@dataclass(slots=True)
class FixedClock(Clock):
    current: datetime

    def now(self) -> datetime:
        return self.current

