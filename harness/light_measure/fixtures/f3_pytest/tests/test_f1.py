from tests.slow_import import VALUE


def test_a1():
    assert VALUE == 42


def test_b1():
    assert "x" == "x"


def test_c1():
    assert len([1]) == 1
