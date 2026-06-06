from __future__ import annotations

from dataclasses import dataclass, replace

# Ranges from design §3
N_MIN, N_MAX = 1, 8
LAMBDA_MIN, LAMBDA_MAX = 0.1, 0.95
OMEGA_MIN, OMEGA_MAX = 0.2, 3.0
SPEED_MIN, SPEED_MAX = 0.25, 4.0


@dataclass(frozen=True)
class Params:
    n: int = 4
    lambda_: float = 0.5
    omega: float = 1.0
    speed: float = 1.0
    show_trail: bool = True
    show_accel: bool = True
    show_velocity: bool = False
    fit_fraction: float = 0.45
    phases: tuple[float, ...] = ()

    def normalized(self) -> Params:
        """Clamp values to UI ranges and ensure phases match N."""
        n = max(N_MIN, min(N_MAX, int(self.n)))
        lambda_ = max(LAMBDA_MIN, min(LAMBDA_MAX, self.lambda_))
        omega = max(OMEGA_MIN, min(OMEGA_MAX, self.omega))
        speed = max(SPEED_MIN, min(SPEED_MAX, self.speed))
        if len(self.phases) == n:
            phases = self.phases
        elif len(self.phases) > n:
            phases = self.phases[:n]
        elif len(self.phases) == 0:
            phases = tuple(0.0 for _ in range(n))
        else:
            phases = tuple(self.phases) + tuple(0.0 for _ in range(n - len(self.phases)))
        return replace(
            self,
            n=n,
            lambda_=lambda_,
            omega=omega,
            speed=speed,
            phases=phases,
        )
