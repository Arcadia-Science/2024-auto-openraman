"""Tests for stage-position parsing that do not require Micro-Manager."""

import json
from pathlib import Path

import numpy as np
import pytest

from autoopenraman.utils import extract_stage_positions


def _write_position_file(path: Path, positions: list[dict]) -> None:
    payload = {"map": {"StagePositions": {"array": positions}}}
    path.write_text(json.dumps(payload))


def _xy_device(name: str, x: float, y: float) -> dict:
    return {
        "Device": {"type": "STRING", "scalar": name},
        "Position_um": {"type": "DOUBLE", "array": [x, y]},
    }


def _z_device(name: str, z: float) -> dict:
    return {
        "Device": {"type": "STRING", "scalar": name},
        "Position_um": {"type": "DOUBLE", "array": [z]},
    }


def _position(label: str, devices: list[dict], default_xy: str = "XY") -> dict:
    return {
        "DefaultXYStage": {"type": "STRING", "scalar": default_xy},
        "DevicePositions": {"type": "PROPERTY_MAP", "array": devices},
        "Label": {"type": "STRING", "scalar": label},
    }


def test_extract_ignores_focus_device(tmp_path: Path) -> None:
    """A Z drive stored next to XY must not become a second stage position."""
    position_file = tmp_path / "positions.pos"
    _write_position_file(
        position_file,
        [
            _position(
                "A1",
                [_xy_device("XY", 10.0, 20.0), _z_device("Z", 5.0)],
            ),
            _position(
                "A2",
                [_z_device("Z", 7.0), _xy_device("XY", 30.0, 40.0)],
            ),
        ],
    )

    coordinates, labels = extract_stage_positions(position_file)

    assert labels == ["A1", "A2"]
    np.testing.assert_allclose(coordinates, [[10.0, 20.0], [30.0, 40.0]])
    assert coordinates.shape == (2, 2)


def test_extract_uses_named_default_xy_stage(tmp_path: Path) -> None:
    """DefaultXYStage selects the stage when another two-axis device is listed first."""
    position_file = tmp_path / "positions.pos"
    _write_position_file(
        position_file,
        [
            _position(
                "Site",
                [_xy_device("OtherXY", 1.0, 2.0), _xy_device("XY", 9.0, 8.0)],
                default_xy="XY",
            )
        ],
    )

    coordinates, labels = extract_stage_positions(position_file)

    assert labels == ["Site"]
    np.testing.assert_allclose(coordinates, [[9.0, 8.0]])


def test_extract_xy_only_list_without_device_names(tmp_path: Path) -> None:
    """Older lists that only store Position_um still yield one row per label."""
    position_file = tmp_path / "positions.json"
    _write_position_file(
        position_file,
        [
            {
                "DevicePositions": {"array": [{"Position_um": {"array": [1.0, 2.0]}}]},
                "Label": {"scalar": "Position1"},
            }
        ],
    )

    coordinates, labels = extract_stage_positions(position_file)

    assert labels == ["Position1"]
    np.testing.assert_allclose(coordinates, [[1.0, 2.0]])


def test_extract_raises_when_default_xy_stage_is_missing(tmp_path: Path) -> None:
    position_file = tmp_path / "positions.pos"
    _write_position_file(
        position_file,
        [_position("A1", [_z_device("Z", 1.0)], default_xy="XY")],
    )

    with pytest.raises(ValueError, match="Default XY stage"):
        extract_stage_positions(position_file)
