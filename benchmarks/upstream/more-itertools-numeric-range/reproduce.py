"""Independent regression checks for more-itertools PR #1345."""
import pytest
from more_itertools import numeric_range


def test_huge_equality():
    limit = 10 ** 30
    assert numeric_range(0, limit, 2) == numeric_range(0, limit - 1, 2)
    assert numeric_range(0, limit) != numeric_range(1, limit + 1)


def test_huge_hash_and_length():
    limit = 10 ** 30
    value = numeric_range(0, limit, 2)
    assert hash(value) == hash(range(0, limit, 2))
    with pytest.raises(OverflowError):
        len(value)
