"""Simple garden bed layout planner.

Implements a grid-based planning heuristic for plant placement based on
in-row spacing and row spacing. The goal is to give a quick estimate of how
many plants can fit and a sample of coordinates to visualize layout.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import floor
from typing import Any


@dataclass(frozen=True)
class PlantSpec:
    """Specification for a plant type.

    Attributes:
        name: Common name of the plant.
        spacing_cm: Distance between plants within a row in centimeters.
        row_spacing_cm: Distance between rows in centimeters. If omitted,
            defaults to `spacing_cm` (square grid).
    """

    name: str
    spacing_cm: float
    row_spacing_cm: float | None = None


def plan_bed_layout(
    bed_length_m: float, bed_width_m: float, plants: list[dict[str, Any]]
) -> dict[str, Any]:
    """Plan a simple grid layout for the provided bed and plants.

    Args:
        bed_length_m: Bed length in meters (X dimension).
        bed_width_m: Bed width in meters (Y dimension).
        plants: List of plant specs as dicts; each must have `name` and
            `spacing_cm` and optional `row_spacing_cm`.

    Returns:
        Dict with bed dimensions, and `plans` per plant including counts
        and a sample of grid positions.
    """

    # Normalize and validate inputs.
    if bed_length_m <= 0 or bed_width_m <= 0:
        raise ValueError("Bed dimensions must be positive numbers.")

    bed_length_cm = bed_length_m * 100.0
    bed_width_cm = bed_width_m * 100.0

    def _normalize(p: dict[str, Any]) -> PlantSpec:
        if "name" not in p or "spacing_cm" not in p:
            raise ValueError("Each plant requires 'name' and 'spacing_cm'.")
        name = str(p["name"]).strip()
        spacing = float(p["spacing_cm"]) if p["spacing_cm"] else 0.0
        if spacing <= 0:
            raise ValueError("'spacing_cm' must be a positive number.")
        row_spacing = float(p.get("row_spacing_cm", spacing))
        if row_spacing <= 0:
            raise ValueError("'row_spacing_cm' must be positive when provided.")
        return PlantSpec(name=name, spacing_cm=spacing, row_spacing_cm=row_spacing)

    plans: list[dict[str, Any]] = []
    for raw in plants:
        spec = _normalize(raw)

        # Compute how many plants fit along each axis.
        count_x = floor(bed_length_cm / spec.spacing_cm)
        count_y = floor(bed_width_cm / (spec.row_spacing_cm or spec.spacing_cm))
        total = int(count_x * count_y)

        # Generate a sample of coordinates (in cm) for visualization/debugging.
        # We cap sample size for readability and performance.
        positions: list[dict[str, float]] = []
        max_samples = min(50, total)
        for j in range(count_y):
            y = (j + 0.5) * (spec.row_spacing_cm or spec.spacing_cm)
            for i in range(count_x):
                x = (i + 0.5) * spec.spacing_cm
                if len(positions) < max_samples:
                    positions.append({"x_cm": round(x, 2), "y_cm": round(y, 2)})
                else:
                    break
            if len(positions) >= max_samples:
                break

        plans.append(
            {
                "plant": spec.name,
                "per_row": int(count_x),
                "rows": int(count_y),
                "total": total,
                "sample_positions": positions,
            }
        )

    return {
        "bed": {"length_m": bed_length_m, "width_m": bed_width_m},
        "plans": plans,
    }
