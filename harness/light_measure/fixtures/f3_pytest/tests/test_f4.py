from tests.slow_import import VALUE


def test_a4():
    assert VALUE == 42


def test_b4():
    assert "x" == "x"


def test_c4():
    assert len([1]) == 1
