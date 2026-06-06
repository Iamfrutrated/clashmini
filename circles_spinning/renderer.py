from __future__ import annotations

import math
from typing import Sequence

import numpy as np
import pygame

from .geometry import GeometryResult, Mode
from .params import Params

# Palette from design §5 / HTML reference
COL_BG = (11, 17, 23)
COL_GRID = (24, 34, 46)
COL_CIRCLE = (56, 189, 248)
COL_RADIUS = (43, 111, 140)
COL_CENTER = (91, 113, 135)
COL_MASS = (251, 191, 36)
COL_TRAIL = (251, 191, 36)
COL_ACC = (244, 114, 182)
COL_VEL = (74, 222, 128)
COL_LABEL = (125, 147, 168)
COL_INK = (199, 212, 224)
COL_INK_DIM = (107, 124, 143)
COL_PANEL_EDGE = (29, 42, 58)

ACC_GAIN = 0.12
VEL_GAIN = 0.35

SUB = "₀₁₂₃₄₅₆₇₈₉"


def to_screen(pt: np.ndarray, cx: float, cy: float) -> tuple[float, float]:
    """Math coords (+y up) → pygame screen coords (+y down)."""
    return cx + float(pt[0]), cy - float(pt[1])


def draw_grid(surface: pygame.Surface, w: int, h: int) -> None:
    step = 40
    cx, cy = w / 2, h / 2
    ox = cx % step
    oy = cy % step
    for x in range(int(ox), w, step):
        pygame.draw.line(surface, COL_GRID, (x, 0), (x, h), 1)
    for y in range(int(oy), h, step):
        pygame.draw.line(surface, COL_GRID, (0, y), (w, y), 1)


def draw_arrow(
    surface: pygame.Surface,
    x: float,
    y: float,
    dx: float,
    dy: float,
    color: tuple[int, int, int],
    width: int = 2,
) -> None:
    length = math.hypot(dx, dy)
    if length < 0.5:
        return
    ux, uy = dx / length, dy / length
    ex, ey = x + dx, y + dy
    pygame.draw.line(surface, color, (x, y), (ex, ey), width)
    head = min(10.0, length * 0.4)
    angle = math.atan2(uy, ux)
    p1 = (ex - head * math.cos(angle - 0.4), ey - head * math.sin(angle - 0.4))
    p2 = (ex - head * math.cos(angle + 0.4), ey - head * math.sin(angle + 0.4))
    pygame.draw.polygon(surface, color, [(ex, ey), p1, p2])


def _capped_vector(
    vec: np.ndarray, gain: float, cap: float
) -> tuple[float, float]:
    sx, sy = vec[0] * gain, -vec[1] * gain
    length = math.hypot(sx, sy)
    if length > cap:
        sx *= cap / length
        sy *= cap / length
    return sx, sy


def draw_trail(
    surface: pygame.Surface,
    trail: Sequence[np.ndarray],
    cx: float,
    cy: float,
) -> None:
    if len(trail) < 2:
        return
    n = len(trail)
    for i in range(1, n):
        alpha = 0.05 + 0.5 * (i / n)
        color = (*COL_TRAIL, int(255 * alpha))
        a = to_screen(trail[i - 1], cx, cy)
        b = to_screen(trail[i], cx, cy)
        line_surf = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        pygame.draw.line(line_surf, color, a, b, 2)
        surface.blit(line_surf, (0, 0))


def draw_panel(
    surface: pygame.Surface,
    geom: GeometryResult,
    params: Params,
    r1: float,
    trail: Sequence[np.ndarray],
    font: pygame.font.Font,
    label_font: pygame.font.Font,
    mode: Mode,
) -> None:
    w, h = surface.get_size()
    cx, cy = w / 2, h / 2
    view_min = min(w, h)

    surface.fill(COL_BG)
    draw_grid(surface, w, h)

    if params.show_trail:
        draw_trail(surface, trail, cx, cy)

    p = params.normalized()
    r = r1
    centers = geom.centers
    for i in range(p.n):
        c = to_screen(centers[i], cx, cy)
        nxt = to_screen(centers[i + 1], cx, cy)
        alpha = max(0.18, 0.85 - 0.6 * (i / max(1, p.n - 1)))
        stroke = tuple(int(ch * alpha) for ch in COL_CIRCLE)
        pygame.draw.circle(surface, stroke, (int(c[0]), int(c[1])), int(r), 1)

        pygame.draw.line(surface, COL_RADIUS, c, nxt, 2)
        pygame.draw.circle(surface, COL_CENTER, (int(c[0]), int(c[1])), 3)

        if p.n <= 8:
            label = f"C{SUB[i + 1]}"
            text = label_font.render(label, True, COL_LABEL)
            surface.blit(text, (int(c[0]) + 6, int(c[1]) - 12))

        r *= p.lambda_

    m = to_screen(geom.mass, cx, cy)
    pygame.draw.circle(surface, COL_MASS, (int(m[0]), int(m[1])), 5)

    cap = view_min * 0.6
    if params.show_velocity:
        sx, sy = _capped_vector(geom.velocity, VEL_GAIN, cap)
        draw_arrow(surface, m[0], m[1], sx, sy, COL_VEL, 2)
    if params.show_accel:
        sx, sy = _capped_vector(geom.acceleration, ACC_GAIN, cap)
        draw_arrow(surface, m[0], m[1], sx, sy, COL_ACC, 3)


def draw_readouts(
    surface: pygame.Surface,
    geom: GeometryResult,
    omega: float,
    font: pygame.font.Font,
    spark_surface: pygame.Surface | None,
) -> None:
    w, h = surface.get_size()
    surface.fill((15, 23, 34))

    v_mag = float(np.hypot(*geom.velocity))
    a_mag = float(np.hypot(*geom.acceleration))
    t_period = 2.0 * math.pi / omega

    stats = (
        f"|R| {geom.r_net:.0f}   "
        f"|v| {v_mag:.0f}   "
        f"|a| {a_mag:.0f}   "
        f"T {t_period:.2f}s"
    )
    text = font.render(stats, True, COL_INK)
    surface.blit(text, (12, 8))

    if spark_surface is not None:
        label = font.render("|a|", True, COL_ACC)
        surface.blit(label, (w - spark_surface.get_width() - 20, 10))
        surface.blit(spark_surface, (w - spark_surface.get_width() - 8, 6))
