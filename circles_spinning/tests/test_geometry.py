import math

import numpy as np
import pytest

from circles_spinning.geometry import auto_fit_r1, compute_positions, max_reach
from circles_spinning.params import Params


@pytest.fixture
def default_params() -> Params:
    return Params(n=4, lambda_=0.5, omega=1.0).normalized()


def test_max_reach_geometric_series() -> None:
    r1 = 100.0
    n, lam = 4, 0.5
    expected = r1 * (1 - lam**n) / (1 - lam)
    assert max_reach(r1, n, lam) == pytest.approx(expected)


def test_r_net_constant_in_shared_mode(default_params: Params) -> None:
    r1 = auto_fit_r1(default_params.n, default_params.lambda_, 400)
    magnitudes = []
    for t in np.linspace(0, 2 * math.pi, 50):
        geom = compute_positions(default_params, float(t), "shared", r1)
        magnitudes.append(geom.r_net)
    assert np.std(magnitudes) < 1e-6


def test_mass_on_circle_shared_mode(default_params: Params) -> None:
    r1 = auto_fit_r1(default_params.n, default_params.lambda_, 400)
    for t in np.linspace(0, 2 * math.pi, 30):
        geom = compute_positions(default_params, float(t), "shared", r1)
        dist = float(np.hypot(geom.mass[0], geom.mass[1]))
        assert dist == pytest.approx(geom.r_net, rel=1e-9)


def test_accel_magnitude_shared_mode(default_params: Params) -> None:
    r1 = auto_fit_r1(default_params.n, default_params.lambda_, 400)
    omega = default_params.omega
    for t in np.linspace(0, math.pi, 20):
        geom = compute_positions(default_params, float(t), "shared", r1)
        a_mag = float(np.hypot(*geom.acceleration))
        assert a_mag == pytest.approx(omega**2 * geom.r_net, rel=1e-9)


def test_relative_accel_not_constant(default_params: Params) -> None:
    r1 = auto_fit_r1(default_params.n, default_params.lambda_, 400)
    mags = []
    period = 2 * math.pi / default_params.omega
    for t in np.linspace(0, period, 80):
        geom = compute_positions(default_params, float(t), "relative", r1)
        mags.append(float(np.hypot(*geom.acceleration)))
    assert np.std(mags) > 0.01


def test_shared_relative_same_at_t0(default_params: Params) -> None:
    r1 = auto_fit_r1(default_params.n, default_params.lambda_, 400)
    shared = compute_positions(default_params, 0.0, "shared", r1)
    relative = compute_positions(default_params, 0.0, "relative", r1)
    np.testing.assert_allclose(shared.mass, relative.mass, atol=1e-12)
