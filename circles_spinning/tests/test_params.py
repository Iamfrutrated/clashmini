from circles_spinning.params import Params


def test_normalized_clamps_ranges() -> None:
    p = Params(n=99, lambda_=2.0, omega=10.0, speed=0.01).normalized()
    assert p.n == 8
    assert p.lambda_ == 0.95
    assert p.omega == 3.0
    assert p.speed == 0.25


def test_phases_padded_to_n() -> None:
    p = Params(n=4, phases=(0.1,)).normalized()
    assert p.phases == (0.1, 0.0, 0.0, 0.0)
