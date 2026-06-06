from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np

from .params import Params

Mode = Literal["shared", "relative"]


@dataclass(frozen=True)
class GeometryResult:
    centers: np.ndarray  # shape (N+1, 2)
    mass: np.ndarray  # shape (2,)
    r_net: float
    r_net_vec: np.ndarray  # shape (2,)
    velocity: np.ndarray  # shape (2,)
    acceleration: np.ndarray  # shape (2,)


def radii(n: int, lambda_: float, r1: float) -> np.ndarray:
    """Radii r_i = lambda_ * r_{i-1} for i = 1..N."""
    rs = np.empty(n, dtype=float)
    r = r1
    for i in range(n):
        rs[i] = r
        r *= lambda_
    return rs


def max_reach(r1: float, n: int, lambda_: float) -> float:
    if abs(1.0 - lambda_) < 1e-9:
        return r1 * n
    return r1 * (1.0 - lambda_**n) / (1.0 - lambda_)


def auto_fit_r1(n: int, lambda_: float, canvas_min_dim: float, fill: float = 0.45) -> float:
    """Solve r1 so max_reach fits `fill` fraction of min(canvas dim)."""
    target = fill * canvas_min_dim
    if abs(1.0 - lambda_) < 1e-9:
        geom = n
    else:
        geom = (1.0 - lambda_**n) / (1.0 - lambda_)
    return target / geom


def _phase_offsets(n: int, phases: tuple[float, ...]) -> list[float]:
    if len(phases) >= n:
        return list(phases[:n])
    return list(phases) + [0.0] * (n - len(phases))


def compute_positions(
    params: Params,
    t: float,
    mode: Mode,
    r1: float,
) -> GeometryResult:
    """
    Compute nested circle geometry in math coords (origin = C1 center, +y up).

    shared:   angle_i advances at rate omega (k=1 for all circles)
    relative: angle_i advances at rate (i+1)*omega relative to inertial frame
    """
    p = params.normalized()
    n = p.n
    ph = _phase_offsets(n, p.phases)
    omega = p.omega
    lambda_ = p.lambda_

    centers = np.zeros((n + 1, 2), dtype=float)
    net = np.zeros(2, dtype=float)
    vel = np.zeros(2, dtype=float)
    acc = np.zeros(2, dtype=float)

    r = r1
    for i in range(n):
        k = 1 if mode == "shared" else (i + 1)
        angle = k * omega * t + ph[i]
        c, s = math.cos(angle), math.sin(angle)
        dx, dy = r * c, r * s
        centers[i + 1] = centers[i] + (dx, dy)
        net += (dx, dy)
        w = k * omega
        vel += (-r * w * s, r * w * c)
        acc += (-r * w * w * c, -r * w * w * s)
        r *= lambda_

    mass = centers[n]
    r_net = float(np.hypot(net[0], net[1]))
    return GeometryResult(
        centers=centers,
        mass=mass,
        r_net=r_net,
        r_net_vec=net,
        velocity=vel,
        acceleration=acc,
    )


def period(omega: float) -> float:
    return 2.0 * math.pi / omega
