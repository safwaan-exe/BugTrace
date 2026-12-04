from logic import inclusive_range

def test_failure():
    assert inclusive_range(1, 3) == [1, 2, 3]

def test_regression():
    assert inclusive_range(3, 1) == []
