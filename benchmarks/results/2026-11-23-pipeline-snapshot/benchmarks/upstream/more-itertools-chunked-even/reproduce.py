"""Independent regression checks for more-itertools PR #1342."""
import pytest
from more_itertools import chunked_even


def test_zero_preserves_input():
    source = iter([10, 20, 30])
    assert list(chunked_even(source, 0)) == []
    assert list(source) == [10, 20, 30]


def test_negative_preserves_input():
    source = iter([10, 20])
    with pytest.raises(ValueError, match="n must be at least 0"):
        list(chunked_even(source, -1))
    assert list(source) == [10, 20]
