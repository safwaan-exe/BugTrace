import pytest
from more_itertools import one, only


class FalsyException(RuntimeError):
    def __bool__(self):
        return False


@pytest.mark.parametrize(
    "function,items,keyword",
    ((one, [], "too_short"), (one, [1, 2], "too_long"), (only, [1, 2], "too_long")),
)
def test_provided_exception_is_raised(function, items, keyword):
    expected = FalsyException("custom error")
    with pytest.raises(FalsyException) as caught:
        function(items, **{keyword: expected})
    assert caught.value is expected
