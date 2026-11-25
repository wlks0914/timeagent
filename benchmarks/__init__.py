"""Paper-grounded generalization benchmark suite for TimeAgent."""

from .dataset import (
    BENCHMARK_FAMILIES,
    SCENARIOS,
    get_scenarios,
    validate_dataset,
)
from .rubric import (
    DIMENSION_WEIGHTS,
    evaluate_scenario_run,
    evaluate_suite,
)

__all__ = [
    "BENCHMARK_FAMILIES",
    "DIMENSION_WEIGHTS",
    "SCENARIOS",
    "evaluate_scenario_run",
    "evaluate_suite",
    "get_scenarios",
    "validate_dataset",
]
