from dataclasses import dataclass


@dataclass(frozen=True)
class Health:
    status: str = "ok"
    service: str = "riveo-api"
