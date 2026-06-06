from __future__ import annotations

from collections import deque
from typing import Sequence

import numpy as np
import pygame
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

SPARK_MAX = 200
SPARK_W, SPARK_H = 160, 30
SPARK_COLOR = "#f472b6"


class SparklineBuffer:
    def __init__(self, maxlen: int = SPARK_MAX) -> None:
        self._buf: deque[float] = deque(maxlen=maxlen)

    def push(self, value: float) -> None:
        self._buf.append(value)

    def clear(self) -> None:
        self._buf.clear()

    @property
    def values(self) -> list[float]:
        return list(self._buf)


def render_sparkline(values: Sequence[float], color: str = SPARK_COLOR) -> pygame.Surface:
    surf = pygame.Surface((SPARK_W, SPARK_H), pygame.SRCALPHA)
    if len(values) < 2:
        return surf

    arr = np.asarray(values, dtype=float)
    vmin, vmax = float(arr.min()), float(arr.max())
    span = vmax - vmin
    flat = span <= max(1e-9, abs(vmax) * 1e-3)

    fig = Figure(figsize=(SPARK_W / 100, SPARK_H / 100), dpi=100)
    fig.patch.set_alpha(0.0)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_facecolor((0, 0, 0, 0.25))
    ax.axis("off")

    xs = np.linspace(0, 1, len(arr))
    if flat:
        ys = np.full_like(arr, 0.5)
    else:
        ys = (arr - vmin) / span

    ax.plot(xs, ys, color=color, linewidth=1.5)
    for spine in ax.spines.values():
        spine.set_visible(False)

    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    buf = np.asarray(canvas.buffer_rgba())
    pygame_surf = pygame.image.frombuffer(buf.tobytes(), (buf.shape[1], buf.shape[0]), "RGBA")
    surf.blit(pygame.transform.smoothscale(pygame_surf, (SPARK_W, SPARK_H)), (0, 0))
    return surf
