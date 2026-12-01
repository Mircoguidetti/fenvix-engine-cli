from tests.slow_import import VALUE


def test_a5():
    assert VALUE == 42


def test_b5():
    assert "x" == "x"


def test_c5():
    assert len([1]) == 1
