from logic import total

def test_failure():
    assert total([2, 2, 3]) == 7

def test_regression():
    assert total([]) == 0
