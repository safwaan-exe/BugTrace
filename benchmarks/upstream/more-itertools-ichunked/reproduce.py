"""Independent regression checks for more-itertools PR #1305."""
import pytest
from more_itertools import ichunked


def test_zero_preserves_input():
    source = iter([10, 20, 30])
    sentinel = object()
    assert next(ichunked(source, 0), sentinel) is sentinel
    assert list(source) == [10, 20, 30]


def test_negative_preserves_input():
    source = iter([10, 20])
    with pytest.raises(ValueError, match="n must be at least 0"):
        next(ichunked(source, -1))
    assert list(source) == [10, 20]
