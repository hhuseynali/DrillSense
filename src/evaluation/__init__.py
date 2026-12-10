"""Unsupervised evaluation metrics and synthetic robustness verification."""

from src.evaluation.metrics import (
    compute_model_agreement,
    compute_unsupervised_eval_metrics,
)
from src.evaluation.synthetic_faults import (
    inject_synthetic_fault,
    run_synthetic_robustness_suite,
)

__all__ = [
    "compute_model_agreement",
    "compute_unsupervised_eval_metrics",
    "inject_synthetic_fault",
    "run_synthetic_robustness_suite",
]
