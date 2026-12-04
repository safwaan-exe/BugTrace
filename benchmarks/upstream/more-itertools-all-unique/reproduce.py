"""Independent reproducer for upstream more-itertools issue/PR #1311."""
from more_itertools import all_unique


class FalseyNormalizer:
    def __bool__(self):
        return False

    def __call__(self, value):
        return value.casefold()


def test_falsey_key_is_honoured():
    normalizer = FalseyNormalizer()
    assert not normalizer
    assert all_unique(["A", "B", "C", "b"], key=normalizer) is False
