#!/usr/bin/env python3
"""Interactive nested rotating circles simulator — shared-ω vs relative-ω."""

from __future__ import annotations

import sys
from dataclasses import dataclass, replace
from pathlib import Path

if __name__ == "__main__" and __package__ is None:
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from typing import Callable

import numpy as np
import pygame

from circles_spinning.geometry import Mode, auto_fit_r1, compute_positions
from circles_spinning.params import (
    LAMBDA_MAX,
    LAMBDA_MIN,
    N_MAX,
    N_MIN,
    OMEGA_MAX,
    OMEGA_MIN,
    SPEED_MAX,
    SPEED_MIN,
    Params,
)
from circles_spinning.renderer import (
    COL_BG,
    COL_CIRCLE,
    COL_INK,
    COL_INK_DIM,
    COL_PANEL_EDGE,
    draw_panel,
    draw_readouts,
)
from circles_spinning.sparkline import SparklineBuffer, render_sparkline

COL_CYAN = COL_CIRCLE

SIDEBAR_W = 280
HEADER_H = 50
READOUT_H = 44
PANEL_LABEL_H = 28
TRAIL_MAX = 600
MAX_DT = 0.05
DEFAULT_W, DEFAULT_H = 1280, 720


@dataclass
class Panel:
    mode: Mode
    title: str
    subtitle: str
    canvas: pygame.Surface
    readout: pygame.Surface
    trail: list[np.ndarray]
    spark: SparklineBuffer

    def clear_buffers(self) -> None:
        self.trail.clear()
        self.spark.clear()


class Slider:
    def __init__(
        self,
        rect: pygame.Rect,
        vmin: float,
        vmax: float,
        value: float,
        *,
        step: float = 0.01,
        fmt: Callable[[float], str] | None = None,
        on_change: Callable[[], None] | None = None,
    ) -> None:
        self.rect = rect
        self.track = pygame.Rect(rect.x, rect.y + 18, rect.width, 6)
        self.vmin = vmin
        self.vmax = vmax
        self.step = step
        self.value = value
        self.fmt = fmt or (lambda v: f"{v:.2f}")
        self.on_change = on_change
        self.dragging = False

    def _knob_x(self) -> int:
        t = (self.value - self.vmin) / (self.vmax - self.vmin)
        return int(self.track.x + t * self.track.width)

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            knob = pygame.Rect(self._knob_x() - 8, self.track.y - 5, 16, 16)
            if self.track.collidepoint(event.pos) or knob.collidepoint(event.pos):
                self.dragging = True
                self._set_from_mouse(event.pos[0])
                return True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
            if self.dragging:
                self.dragging = False
                return True
        elif event.type == pygame.MOUSEMOTION and self.dragging:
            self._set_from_mouse(event.pos[0])
            return True
        return False

    def _set_from_mouse(self, mx: int) -> None:
        t = (mx - self.track.x) / self.track.width
        t = max(0.0, min(1.0, t))
        raw = self.vmin + t * (self.vmax - self.vmin)
        if self.step >= 1:
            self.value = round(raw / self.step) * self.step
        else:
            steps = round((raw - self.vmin) / self.step)
            self.value = self.vmin + steps * self.step
        self.value = max(self.vmin, min(self.vmax, self.value))
        if self.on_change:
            self.on_change()

    def draw(self, surface: pygame.Surface, label: str, font: pygame.font.Font) -> None:
        label_surf = font.render(f"{label} {self.fmt(self.value)}", True, COL_INK)
        surface.blit(label_surf, (self.rect.x, self.rect.y))
        pygame.draw.rect(surface, COL_PANEL_EDGE, self.track, border_radius=3)
        knob_x = self._knob_x()
        pygame.draw.circle(surface, COL_CYAN, (knob_x, self.track.centery), 7)


class Checkbox:
    def __init__(self, rect: pygame.Rect, label: str, checked: bool) -> None:
        self.rect = rect
        self.label = label
        self.checked = checked

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.rect.collidepoint(event.pos):
                self.checked = not self.checked
                return True
        return False

    def draw(self, surface: pygame.Surface, font: pygame.font.Font) -> None:
        box = pygame.Rect(self.rect.x, self.rect.y, 14, 14)
        pygame.draw.rect(surface, COL_PANEL_EDGE, box, 1, border_radius=2)
        if self.checked:
            inner = box.inflate(-4, -4)
            pygame.draw.rect(surface, COL_CYAN, inner, border_radius=1)
        text = font.render(self.label, True, COL_INK)
        surface.blit(text, (box.right + 8, self.rect.y - 1))


class SimulatorApp:
    def __init__(self) -> None:
        pygame.init()
        pygame.display.set_caption("Nested Rotating Circles")
        self.screen = pygame.display.set_mode((DEFAULT_W, DEFAULT_H), pygame.RESIZABLE)
        self.clock = pygame.time.Clock()

        self.params = Params().normalized()
        self.sim_time = 0.0
        self.playing = True
        self.advanced = False

        self.font = pygame.font.SysFont("menlo,consolas,monospace", 12)
        self.label_font = pygame.font.SysFont("menlo,consolas,monospace", 10)
        self.heading_font = pygame.font.SysFont("inter,helvetica,arial,sans-serif", 16)
        self.sub_font = pygame.font.SysFont("menlo,consolas,monospace", 11)
        self.section_font = pygame.font.SysFont("inter,helvetica,arial,sans-serif", 11, bold=True)

        self.panels = [
            Panel("shared", "shared-ω", "rigid · circle", None, None, [], SparklineBuffer()),
            Panel("relative", "relative-ω", "compound · spirograph", None, None, [], SparklineBuffer()),
        ]

        self.sliders: list[Slider] = []
        self.checkboxes: list[Checkbox] = []
        self.play_btn: pygame.Rect | None = None
        self.reset_btn: pygame.Rect | None = None
        self._layout_controls()
        self._resize_surfaces()

    def _clear_trails(self) -> None:
        for panel in self.panels:
            panel.clear_buffers()

    def _layout_controls(self) -> None:
        x = 18
        y = HEADER_H + 42
        w = SIDEBAR_W - 36
        gap = 42

        def add_slider(
            label: str,
            vmin: float,
            vmax: float,
            val: float,
            step: float,
            fmt: Callable[[float], str],
            on_change: Callable[[], None] | None = None,
        ) -> Slider:
            nonlocal y
            s = Slider(pygame.Rect(x, y, w, 30), vmin, vmax, val, step=step, fmt=fmt, on_change=on_change)
            self.sliders.append(s)
            y += gap
            s._label = label  # type: ignore[attr-defined]
            return s

        self.sliders.clear()
        self.checkboxes.clear()

        add_slider("N (circles)", N_MIN, N_MAX, self.params.n, 1, lambda v: str(int(v)), self._clear_trails)
        add_slider("λ (radius ratio)", LAMBDA_MIN, LAMBDA_MAX, self.params.lambda_, 0.01, lambda v: f"{v:.2f}", self._clear_trails)
        add_slider("ω (rad/s)", OMEGA_MIN, OMEGA_MAX, self.params.omega, 0.05, lambda v: f"{v:.2f}")
        add_slider("speed", SPEED_MIN, SPEED_MAX, self.params.speed, 0.05, lambda v: f"{v:.2f}×")

        y += 8
        self.checkboxes = [
            Checkbox(pygame.Rect(x, y, w, 18), "Trail", self.params.show_trail),
            Checkbox(pygame.Rect(x, y + 24, w, 18), "Acceleration vector", self.params.show_accel),
            Checkbox(pygame.Rect(x, y + 48, w, 18), "Velocity vector", self.params.show_velocity),
        ]
        y += 90

        self.play_btn = pygame.Rect(x, y, 100, 30)
        self.reset_btn = pygame.Rect(x + 110, y, 80, 30)
        y += 50
        self._time_label_y = y

    def _resize_surfaces(self) -> None:
        sw, sh = self.screen.get_size()
        main_x = SIDEBAR_W
        main_y = HEADER_H
        main_w = max(1, sw - SIDEBAR_W)
        main_h = max(1, sh - HEADER_H)
        panel_w = main_w // 2
        canvas_h = max(1, main_h - READOUT_H - PANEL_LABEL_H)

        for i, panel in enumerate(self.panels):
            panel.canvas = pygame.Surface((panel_w, canvas_h))
            panel.readout = pygame.Surface((panel_w, READOUT_H))

    def _panel_layout(self) -> list[tuple[Panel, int, int]]:
        sw, sh = self.screen.get_size()
        main_x = SIDEBAR_W
        main_y = HEADER_H
        main_w = max(1, sw - SIDEBAR_W)
        panel_w = main_w // 2
        canvas_h = max(1, sh - HEADER_H - READOUT_H - PANEL_LABEL_H)
        layouts = []
        for i, panel in enumerate(self.panels):
            px = main_x + i * panel_w
            layouts.append((panel, px, main_y))
        return layouts

    def _sync_params_from_ui(self) -> None:
        self.params = replace(
            self.params.normalized(),
            n=int(self.sliders[0].value),
            lambda_=self.sliders[1].value,
            omega=self.sliders[2].value,
            speed=self.sliders[3].value,
            show_trail=self.checkboxes[0].checked,
            show_accel=self.checkboxes[1].checked,
            show_velocity=self.checkboxes[2].checked,
        ).normalized()

    def _reset_sim(self) -> None:
        self.sim_time = 0.0
        self._clear_trails()

    def handle_event(self, event: pygame.event.Event) -> bool:
        if event.type == pygame.QUIT:
            return False
        if event.type == pygame.VIDEORESIZE:
            self.screen = pygame.display.set_mode(event.size, pygame.RESIZABLE)
            self._resize_surfaces()
            return True
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return False
            if event.key == pygame.K_SPACE:
                self.playing = not self.playing
            if event.key == pygame.K_r:
                self._reset_sim()
            return True

        for slider in self.sliders:
            if slider.handle_event(event):
                self._sync_params_from_ui()
                return True
        for cb in self.checkboxes:
            if cb.handle_event(event):
                self._sync_params_from_ui()
                return True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.play_btn and self.play_btn.collidepoint(event.pos):
                self.playing = not self.playing
            elif self.reset_btn and self.reset_btn.collidepoint(event.pos):
                self._reset_sim()
        return True

    def update(self, dt: float) -> None:
        self.advanced = False
        if self.playing and dt > 0:
            self.sim_time += min(dt, MAX_DT) * self.params.speed
            self.advanced = True

        self._sync_params_from_ui()

        for panel in self.panels:
            view_min = min(panel.canvas.get_size())
            r1 = auto_fit_r1(self.params.n, self.params.lambda_, view_min, self.params.fit_fraction)
            geom = compute_positions(self.params, self.sim_time, panel.mode, r1)

            if self.advanced:
                panel.trail.append(geom.mass.copy())
                if len(panel.trail) > TRAIL_MAX:
                    panel.trail.pop(0)
                a_mag = float(np.hypot(*geom.acceleration))
                panel.spark.push(a_mag)

            draw_panel(
                panel.canvas,
                geom,
                self.params,
                r1,
                panel.trail,
                self.font,
                self.label_font,
                panel.mode,
            )
            spark_surf = render_sparkline(panel.spark.values)
            draw_readouts(panel.readout, geom, self.params.omega, self.font, spark_surf)

    def draw(self) -> None:
        sw, sh = self.screen.get_size()
        self.screen.fill(COL_BG)

        # Header
        pygame.draw.line(self.screen, COL_PANEL_EDGE, (0, HEADER_H), (sw, HEADER_H), 1)
        title = self.heading_font.render("Nested Rotating Circles", True, COL_INK)
        sub = self.sub_font.render("shared-ω vs relative-ω · constant vs oscillating |a|", True, COL_INK_DIM)
        self.screen.blit(title, (22, 14))
        self.screen.blit(sub, (240, 18))

        # Sidebar
        sidebar = pygame.Rect(0, HEADER_H, SIDEBAR_W, sh - HEADER_H)
        pygame.draw.rect(self.screen, (15, 23, 34), sidebar)
        pygame.draw.line(self.screen, COL_PANEL_EDGE, (SIDEBAR_W, HEADER_H), (SIDEBAR_W, sh), 1)

        section = self.section_font.render("PARAMETERS", True, COL_INK_DIM)
        self.screen.blit(section, (18, HEADER_H + 18))
        for slider in self.sliders:
            slider.draw(self.screen, slider._label, self.font)  # type: ignore[attr-defined]

        if self.checkboxes:
            oy = self.checkboxes[0].rect.y
            section = self.section_font.render("OVERLAYS", True, COL_INK_DIM)
            self.screen.blit(section, (18, oy - 20))
        for cb in self.checkboxes:
            cb.draw(self.screen, self.font)

        if self.play_btn:
            section = self.section_font.render("PLAYBACK", True, COL_INK_DIM)
            self.screen.blit(section, (18, self.play_btn.y - 20))
        if self.play_btn and self.reset_btn:
            pygame.draw.rect(self.screen, COL_CYAN if self.playing else COL_PANEL_EDGE, self.play_btn, border_radius=4)
            pygame.draw.rect(self.screen, COL_PANEL_EDGE, self.reset_btn, border_radius=4)
            play_label = self.font.render("Pause" if self.playing else "Play", True, COL_BG if self.playing else COL_INK)
            reset_label = self.font.render("Reset", True, COL_INK)
            self.screen.blit(play_label, play_label.get_rect(center=self.play_btn.center))
            self.screen.blit(reset_label, reset_label.get_rect(center=self.reset_btn.center))

        t_label = self.font.render(f"t (sim time, s) {self.sim_time:.2f}", True, COL_INK)
        self.screen.blit(t_label, (18, self._time_label_y))

        note_y = sh - 120
        note_lines = [
            "Shared-ω spins as one rigid body → circle path, flat |a|.",
            "Relative-ω compounds rotations → spirograph, oscillating |a|.",
            "Space: play/pause · R: reset · Esc: quit",
        ]
        for i, line in enumerate(note_lines):
            self.screen.blit(self.sub_font.render(line, True, COL_INK_DIM), (18, note_y + i * 16))

        # Panels
        layouts = self._panel_layout()
        for panel, px, py in layouts:
            label = self.font.render(f"{panel.title}  {panel.subtitle}", True, COL_INK_DIM)
            self.screen.blit(label, (px + 12, py + 6))
            cy = py + PANEL_LABEL_H
            self.screen.blit(panel.canvas, (px, cy))
            pygame.draw.rect(self.screen, COL_PANEL_EDGE, (px, cy, panel.canvas.get_width(), panel.canvas.get_height()), 1)
            ry = cy + panel.canvas.get_height()
            self.screen.blit(panel.readout, (px, ry))
            if px > SIDEBAR_W:
                pygame.draw.line(self.screen, COL_PANEL_EDGE, (px, py), (px, sh), 1)

    def run(self) -> None:
        running = True
        while running:
            dt = self.clock.tick(60) / 1000.0
            for event in pygame.event.get():
                if not self.handle_event(event):
                    running = False
                    break
            self.update(dt)
            self.draw()
            pygame.display.flip()
        pygame.quit()


def main() -> None:
    app = SimulatorApp()
    app.run()


if __name__ == "__main__":
    main()
