import pytest
from more_itertools import split_after, split_before, split_when


@pytest.mark.parametrize("split", (split_before, split_after, split_when))
def test_empty_input_has_no_groups(split):
    def predicate(*items):
        pytest.fail("maxsplit=0 should not evaluate the predicate")

    assert list(split(iter([1, 2]), predicate, maxsplit=0)) == [[1, 2]]
    assert list(split(iter(()), predicate, maxsplit=0)) == []
