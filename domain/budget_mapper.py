"""Map budget tiers (low / medium / high) to cost-for-two ranges in INR."""

from dataclasses import dataclass

from domain.models import BudgetTier, Restaurant

# Default INR bands for two people (used when dataset has too few cost values).
# Boundaries are inclusive on both ends; tiers must not overlap.
DEFAULT_LOW_MAX = 400
DEFAULT_MEDIUM_MIN = 401
DEFAULT_MEDIUM_MAX = 700
DEFAULT_HIGH_MIN = 701


@dataclass(frozen=True)
class CostRange:
    """Inclusive min/max cost for two people (INR)."""

    min_cost: int
    max_cost: int

    def contains(self, cost: int) -> bool:
        return self.min_cost <= cost <= self.max_cost


class BudgetMapper:
    """
    Maps user budget tier to restaurant cost bands.

    Call ``fit_from_restaurants`` to derive percentile-based thresholds from data;
    otherwise documented defaults apply.
    """

    def __init__(self) -> None:
        self._low = CostRange(0, DEFAULT_LOW_MAX)
        self._medium = CostRange(DEFAULT_MEDIUM_MIN, DEFAULT_MEDIUM_MAX)
        self._high = CostRange(DEFAULT_HIGH_MIN, 50_000)
        self._fitted = False

    @property
    def low_range(self) -> CostRange:
        return self._low

    @property
    def medium_range(self) -> CostRange:
        return self._medium

    @property
    def high_range(self) -> CostRange:
        return self._high

    @property
    def is_fitted(self) -> bool:
        return self._fitted

    def fit_from_restaurants(self, restaurants: list[Restaurant]) -> None:
        """
        Set tier boundaries from 33rd and 66th percentiles of cost_for_two.

        Requires at least 10 non-null cost values; otherwise keeps defaults.
        """
        costs = sorted(r.cost_for_two for r in restaurants if r.cost_for_two is not None)
        if len(costs) < 10:
            return

        p33_idx = max(0, int(len(costs) * 0.33) - 1)
        p66_idx = min(len(costs) - 1, int(len(costs) * 0.66))

        p33 = costs[p33_idx]
        p66 = costs[p66_idx]
        if p33 >= p66:
            return

        self._low = CostRange(0, p33)
        self._medium = CostRange(p33 + 1, p66)
        self._high = CostRange(p66 + 1, max(costs) + 1000)
        self._fitted = True

    def get_range(self, tier: BudgetTier) -> CostRange:
        if tier == BudgetTier.LOW:
            return self._low
        if tier == BudgetTier.HIGH:
            return self._high
        return self._medium

    def describe_ranges(self) -> dict[str, str]:
        """Human-readable tier boundaries for logging and docs."""
        return {
            "low": f"INR {self._low.min_cost}-{self._low.max_cost}",
            "medium": f"INR {self._medium.min_cost}-{self._medium.max_cost}",
            "high": f"INR {self._high.min_cost}-{self._high.max_cost}",
            "fitted_from_data": str(self._fitted),
        }
