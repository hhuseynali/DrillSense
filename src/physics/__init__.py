"""Drilling physics engine: Mechanical Specific Energy (MSE) and physics residuals."""

from src.physics.features import PhysicsResidualModel, engineer_physics_features
from src.physics.mse import (
    compute_bit_area_m2,
    compute_surface_mse_components_si,
    compute_surface_mse_si,
    compute_teale_mse_field_psi,
)

__all__ = [
    "PhysicsResidualModel",
    "compute_bit_area_m2",
    "compute_surface_mse_components_si",
    "compute_surface_mse_si",
    "compute_teale_mse_field_psi",
    "engineer_physics_features",
]
