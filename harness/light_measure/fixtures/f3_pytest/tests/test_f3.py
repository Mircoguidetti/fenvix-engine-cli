from tests.slow_import import VALUE


def test_a3():
    assert VALUE == 42


def test_b3():
    assert "x" == "x"


def test_c3():
    assert len([1]) == 1
