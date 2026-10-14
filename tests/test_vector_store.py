import math

import pytest

from app.phase1.vector_store import _matches, _normalized_vector


def test_normalized_vector_has_unit_length() -> None:
    vector = _normalized_vector([3, 4])
    assert vector == pytest.approx((0.6, 0.8))
    assert math.fsum(value * value for value in vector) == pytest.approx(1.0)


@pytest.mark.parametrize("values", [[], [0, 0], [float("nan")], [float("inf")]])
def test_normalized_vector_rejects_invalid_values(values: list[float]) -> None:
    with pytest.raises(ValueError):
        _normalized_vector(values)


def test_metadata_filters_match_scalar_and_list_values() -> None:
    metadata = {"subject": "Networks", "modules": [2, 3]}
    assert _matches(metadata, {"subject": "Networks", "modules": 3})
    assert not _matches(metadata, {"subject": "DBMS"})
    assert not _matches(metadata, {"modules": 4})
