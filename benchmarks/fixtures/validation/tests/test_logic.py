from logic import valid_age

def test_failure():
    assert valid_age(0) is True

def test_regression():
    assert valid_age(-1) is False
