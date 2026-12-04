from logic import highest

def test_failure():
    assert highest([2, 9, 3]) == 9

def test_regression():
    assert highest([4, 4]) == 4
