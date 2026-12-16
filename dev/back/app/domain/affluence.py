"""D10–D12: affluence index of a zone from Lovélo arrivals, compared with the same slot of past weeks."""
from dataclasses import dataclass

from app.domain.rules import RULES, TIER_LABELS, Rules, tier_for_index


@dataclass(frozen=True)
class AffluenceInputs:
    stations: int
    live_readings: int
    live_arrivals: float | None
    reference_weeks: int
    reference_arrivals: float | None


@dataclass(frozen=True)
class Affluence:
    index: float | None
    tier: int
    label: str
    data_status: str  # ok | no_station | stale | no_history
    live_arrivals: float | None
    reference_arrivals: float | None

    def as_dict(self) -> dict:
        return {
            "index": None if self.index is None else round(self.index, 3),
            "tier": self.tier,
            "label": self.label if self.data_status == "ok" else "inconnue",
            "data_status": self.data_status,
            "live_arrivals": self.live_arrivals,
            "reference_arrivals": None if self.reference_arrivals is None else round(self.reference_arrivals, 2),
        }


def evaluate(inputs: AffluenceInputs, rules: Rules = RULES) -> Affluence:
    if inputs.stations == 0:
        status = "no_station"
    elif inputs.live_readings == 0:
        status = "stale"
    elif inputs.reference_weeks < rules.affluence_min_reference_weeks:
        status = "no_history"
    else:
        status = "ok"
    if status != "ok":
        return Affluence(None, 1, TIER_LABELS[1], status, inputs.live_arrivals, inputs.reference_arrivals)
    live = float(inputs.live_arrivals or 0)
    reference = float(inputs.reference_arrivals or 0)
    index = (live + rules.affluence_smoothing) / (reference + rules.affluence_smoothing)
    # Small counts are noise: 4 bikes instead of 1 is not a crowd (D11).
    tier = tier_for_index(index, rules) if live - reference >= rules.affluence_min_excess else 1
    return Affluence(index, tier, TIER_LABELS[tier], status, live, reference)
