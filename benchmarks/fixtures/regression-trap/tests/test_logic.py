from logic import divide

import pytest

def test_failure():
    with pytest.raises(ZeroDivisionError):
        divide(0, 0)

def test_regression():
    assert divide(3, 2) == 1.5
