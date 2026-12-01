from tests.slow_import import VALUE


def test_a2():
    assert VALUE == 42


def test_b2():
    assert "x" == "x"


def test_c2():
    assert len([1]) == 1
