from logic import display_name

def test_failure():
    assert display_name(None) == "Anonymous"

def test_regression():
    assert display_name(" Ada ") == "Ada"
