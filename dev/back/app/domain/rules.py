"""Starting values of every business rule (docs/DECISIONS.md). Change them here only."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Rules:
    qr_window_seconds: int = 30            # D6
    qr_accepted_previous_windows: int = 1  # D6
    gps_tolerance_m: float = 50.0          # D6
    transport_to_presence_max_min: int = 60  # D4
    passage_ttl_hours: int = 3             # D18
    max_credited_per_day: int = 3          # D17
    affluence_window_min: int = 60         # D10
    affluence_reference_weeks: int = 4     # D10
    affluence_min_reference_weeks: int = 2  # D12
    affluence_smoothing: float = 2.0       # D10
    affluence_min_excess: float = 5.0      # D11: at least 5 more arrivals than usual to go above x1
    tier2_threshold: float = 1.2           # D11
    tier3_threshold: float = 1.8           # D11
    crossing_bonus: int = 1                # D13
    voucher_validity_days: int = 30        # D22


RULES = Rules()

TIER_LABELS = {1: "habituelle", 2: "soutenue", 3: "forte"}


def tier_for_index(index: float | None, rules: Rules = RULES) -> int:
    """D11: unknown affluence never raises the multiplier (D12)."""
    if index is None:
        return 1
    if index >= rules.tier3_threshold:
        return 3
    if index >= rules.tier2_threshold:
        return 2
    return 1


def multiplier(tier: int, crossing: bool, rules: Rules = RULES) -> int:
    """D14: tier frozen at opening plus the other-bank bonus."""
    return tier + (rules.crossing_bonus if crossing else 0)
