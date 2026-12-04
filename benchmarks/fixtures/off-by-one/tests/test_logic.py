from logic import last_index

def test_failure():
    assert last_index([4, 5]) == 1

def test_regression():
    values = [4, 5]
    last_index(values)
    assert values == [4, 5]
