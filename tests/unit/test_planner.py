from __future__ import annotations

from garden_mcp_server.tools.planner import plan_bed_layout


def test_plan_bed_layout_basic() -> None:
    """Tomato spacing 45 cm in-row and 60 cm row spacing in 2m x 1m bed."""

    plan = plan_bed_layout(
        bed_length_m=2.0,
        bed_width_m=1.0,
        plants=[{"name": "tomato", "spacing_cm": 45, "row_spacing_cm": 60}],
    )

    assert plan["bed"] == {"length_m": 2.0, "width_m": 1.0}
    tomato = plan["plans"][0]
    # Along length: floor(200 / 45) = 4. rows: floor(100 / 60) = 1.
    assert tomato["per_row"] == 4
    assert tomato["rows"] == 1
    assert tomato["total"] == 4
    assert 1 <= len(tomato["sample_positions"]) <= 4


def test_plan_bed_layout_square_grid() -> None:
    """Square grid when row_spacing_cm omitted; spacing 30 cm in 1m x 1m."""

    plan = plan_bed_layout(
        bed_length_m=1.0,
        bed_width_m=1.0,
        plants=[{"name": "lettuce", "spacing_cm": 30}],
    )
    lettuce = plan["plans"][0]
    # floor(100/30) = 3 along both axes -> 9 total
    assert lettuce["per_row"] == 3
    assert lettuce["rows"] == 3
    assert lettuce["total"] == 9


def test_plan_bed_layout_invalid_inputs() -> None:
    """Invalid dimensions or spacing raise ValueError."""

    try:
        plan_bed_layout(0, 1.0, plants=[])
        raise AssertionError("Expected ValueError for zero length")
    except ValueError:
        pass

    try:
        plan_bed_layout(1.0, -1.0, plants=[])
        raise AssertionError("Expected ValueError for negative width")
    except ValueError:
        pass

    try:
        plan_bed_layout(1.0, 1.0, plants=[{"name": "x", "spacing_cm": 0}])
        raise AssertionError("Expected ValueError for zero spacing")
    except ValueError:
        pass

