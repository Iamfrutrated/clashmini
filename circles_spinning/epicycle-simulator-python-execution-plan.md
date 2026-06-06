# Nested Rotating Circles Simulator — Python Execution Plan

Companion to [epicycle-simulator-design.md](./epicycle-simulator-design.md). This document
translates the design spec into a phased Python build plan. The physics, parameters, and
teaching goals are unchanged; only the delivery stack and file layout differ from the HTML
artifact.

---

## 1. Delivery Target

| Item | Choice |
|---|---|
| Entry point | `circles_spinning/epicycle_simulator.py` (run with `python -m circles_spinning.epicycle_simulator` or `python circles_spinning/epicycle_simulator.py`) |
| Layout | Side-by-side panels: **shared-ω** (left) and **relative-ω** (right), one shared control set |
| Dependencies | `numpy`, `pygame`, `matplotlib` (sparklines only) — see §3 |
| Python | 3.10+ |

**Why pygame + matplotlib (not a single framework):**

- **pygame** mirrors the design doc’s `<canvas>` loop: imperative 2D drawing, ring-buffer
  trails, 60 fps, DPR handled via surface scaling.
- **matplotlib** (embedded as small `FigureCanvasAgg` surfaces blitted into pygame) gives
  crisp `|a|` sparklines without hand-rolling axis math — the key teaching contrast
  (flat vs oscillating) is easier to ship quickly.
- The **geometry core** stays framework-agnostic pure Python/NumPy so it can be unit-tested
  without a display.

---

## 2. Module Layout

```
circles_spinning/
├── epicycle-simulator-design.md
├── epicycle-simulator-python-execution-plan.md   # this file
├── epicycle-simulator.html                       # reference implementation
├── geometry.py          # computePositions, derived quantities (§2, §4)
├── params.py            # Params dataclass + defaults (§3)
├── renderer.py          # pygame draw helpers: circles, trail, vectors, grid
├── sparkline.py         # |a| time-series mini-plots → pygame Surface
├── epicycle_simulator.py  # main loop, input, layout, wiring
└── tests/
    ├── test_geometry.py
    └── test_params.py
```

**State model (mirrors design §4):**

- `Params` — frozen dataclass: `N`, `lambda_`, `omega`, `phases`, `speed`, toggles.
- `sim_time` — float, advanced each frame: `sim_time += clamp(dt, 0, 0.05) * speed`.
- `PanelState` — per-panel ring buffers (trail ~600 pts, `|a|` history ~200 pts).
- Geometry recomputed every frame via `compute_positions(params, t, mode)`.

---

## 3. Dependencies

```
# requirements.txt (repo root or circles_spinning/)
numpy>=1.24
pygame>=2.5
matplotlib>=3.8
```

Optional dev: `pytest` for geometry tests.

Install:

```bash
pip install -r requirements.txt
python circles_spinning/epicycle_simulator.py
```

---

## 4. Core API (implement first)

### `params.py`

```python
@dataclass(frozen=True)
class Params:
    n: int = 4
    lambda_: float = 0.5
    omega: float = 1.0
    speed: float = 1.0
    show_trail: bool = True
    show_accel: bool = True
    show_velocity: bool = False
    phases: tuple[float, ...] = ()  # aligned → all 0
```

Ranges and defaults match design §3.

### `geometry.py`

```python
def radii(n: int, lambda_: float, r1: float) -> np.ndarray:
    """r_i = lambda_ * r_{i-1}, i >= 1."""

def max_reach(r1: float, n: int, lambda_: float) -> float:
    """r1 * (1 - lambda_**n) / (1 - lambda_)"""

def auto_fit_r1(n, lambda_, canvas_min_dim, fill=0.45) -> float:
    """Solve r1 so max_reach fits ~45% of min(canvas dim)."""

def compute_positions(
    params: Params, t: float, mode: Literal["shared", "relative"]
) -> GeometryResult:
    """
    Returns centers[0..N], mass, R_net, v, a (analytic).
    shared:   angle_i = omega*t + phi_i
    relative: angle_i = cumulative parent-relative phase
    """
```

**Analytic acceleration (design §4):**

```
a = -omega**2 * R_net          # shared mode
```

Relative mode: sum second derivatives of each `r_i * (cos θ_i, sin θ_i)` term with
chain rule on cumulative angles — implement once, verify against finite differences in tests.

**Derived readouts (design §2):**

- `|R_net|`, `|v| = omega * |R_net|` (shared), `|a| = omega**2 * |R_net|` (shared)
- Period: `2 * pi / omega`

---

## 5. Build Phases

Each phase ends with a concrete checkpoint. Phases map 1:1 to design doc §6 / §9.

### Phase 0 — Scaffold

**Tasks**

- Add `requirements.txt`, empty module files, `Params` dataclass.
- Open pygame window: sidebar (280 px) + two equal viewports.
- Handle `resize`, quit, and a fixed target FPS (60) with `clock.tick(60)`.
- Hi-DPI: scale logical size vs `pygame.display` surface if needed on Retina.

**Checkpoint:** blank dark window, sidebar placeholder, ESC quits cleanly.

---

### Phase 1 — Geometry + static render

**Tasks**

- Implement `compute_positions` for **shared** mode only.
- Implement `auto_fit_r1` on N / λ change.
- `renderer.draw_panel(ctx, geometry, params, panel_state, mode)`:
  - faint grid, nested circles (decreasing alpha), center dots, connecting radii, mass dot.
- Freeze `t = 0`; draw left panel only.

**Checkpoint:** static frame at N=4, λ=0.5 matches expected nested layout; `|R_net|`
constant for varying `t` in a quick script assertion.

**Tests (`test_geometry.py`):**

- `|R_net|` invariant over `t` in shared mode.
- `mass` lies on circle of radius `|R_net|` about origin.
- `|a| == omega**2 * |R_net|` in shared mode.

---

### Phase 2 — Animation loop

**Tasks**

- `sim_time` accumulator; `dt = clamp(raw_dt, 0, 0.05)`.
- Play / Pause / Reset (spacebar / `R`); pause stops `sim_time` advance.
- Recompute geometry and redraw each frame.

**Checkpoint:** smooth rotation; no time jump after window focus loss (dt clamp).

---

### Phase 3 — Controls

**Tasks**

- Sidebar widgets (pygame rects + mouse drag, or `pygame_gui` if preferred):
  - N (1–8), λ (0.1–0.95), ω (0.2–3.0), speed (0.25×–4×).
- Live value labels (monospace font).
- Changing N or λ triggers `r1` refit.

**Checkpoint:** dragging any slider updates drawing immediately.

---

### Phase 4 — Trail + vectors

**Tasks**

- Per-panel trail ring buffer (~600 points); fade alpha over ~one period
  (`trail_len ≈ period / dt`).
- Acceleration arrow from mass (analytic `a`, not finite difference) — visual hero.
- Optional velocity arrow (toggle).
- Toggles: show trail, show acceleration.

**Checkpoint:** shared-mode accel arrow constant length, rotates with mass.

---

### Phase 5 — Readouts + sparklines

**Tasks**

- Per-panel monospace readout block: `|R_net|`, `|v|`, `|a|`, period `2π/ω`.
- `sparkline.py`: render `|a|` history to small Agg canvas → blit under readouts.
- Append `|a|` each frame to per-panel history ring buffer (~200 samples).

**Checkpoint:** left panel `|a|` readout constant; sparkline flatlines.

---

### Phase 6 — Side-by-side comparison (relative-ω)

**Tasks**

- Implement `compute_positions(..., mode="relative")` with cumulative parent-relative phases.
- Right panel uses same `sim_time` and `Params` but `mode="relative"`.
- Generalize renderer / trail / sparkline to take `mode` — no duplicated draw logic.
- Independent ring buffers per panel.

**Checkpoint:** both panels animate in lockstep; left path is a circle with flat `|a|`;
right path is hypotrochoid-like with oscillating `|a|` sparkline.

**Tests:**

- Relative mode: `|a|` is **not** constant (assert std dev > threshold over one period).
- Shared vs relative at `t=0`, aligned phases: same initial mass position.

---

### Phase 7 — Polish

**Tasks**

- Palette from design §5: dark slate bg `#0b1117`, cyan strokes `#38bdf8`, amber mass
  `#fbbf24`, faint grid.
- Labels C₁…C_N near circle centers.
- Header title + subtitle; responsive layout on window resize.
- Keyboard shortcuts legend in sidebar footer.

**Checkpoint:** visual parity with `epicycle-simulator.html` reference; teaching contrast
obvious at a glance.

---

## 6. Render Loop (pseudocode)

```python
while running:
    dt = clock.tick(60) / 1000.0
    handle_events()  # sliders, play/pause, quit

    if playing:
        sim_time += min(dt, 0.05) * params.speed

    for panel in (shared_panel, relative_panel):
        geom = compute_positions(params, sim_time, panel.mode)
        update_trail(panel, geom.mass)
        update_sparkline(panel, np.linalg.norm(geom.a))
        renderer.draw_panel(panel.surface, geom, params, panel.state, panel.mode)
        draw_readouts(panel, geom)

    blit_panels_to_screen()
    pygame.display.flip()
```

---

## 7. Edge Cases (from design §7)

| Case | Python handling |
|---|---|
| Auto-fit `r₁` | Recompute on N, λ, or viewport resize |
| Tab / focus dt spike | `dt = min(dt, 0.05)` |
| Trail length | `~ int(period / dt)` capped at 600 |
| λ → 1 | Clamp λ to 0.95 in UI; guard division in `max_reach` |
| N = 1 | Single circle; mass on rim; shared and relative modes coincide |
| Headless CI | Geometry tests only; skip pygame display tests |

---

## 8. Resolved Defaults (design §8)

- **Phases φ_i:** aligned-only (all zero) for v1; randomize button is stretch.
- **Split vs toggle:** ship side-by-side — no mode toggle needed.
- **Persistence:** no config file in v1; defaults in `Params`.

---

## 9. Stretch Goals (post-v1)

- Export GIF / MP4 (`imageio` or `matplotlib.animation`).
- CLI flag `--headless --frames 300 --output trail.png` for static captures.
- Per-circle phase sliders in an "Advanced" collapsible section.
- Jupyter widget (`ipywidgets` + `matplotlib`) reusing `geometry.py` only.

---

## 10. Definition of Done

- [ ] `python circles_spinning/epicycle_simulator.py` launches interactive window.
- [ ] Side-by-side shared vs relative panels, shared controls and `sim_time`.
- [ ] Analytic `|a|` readout; sparkline flat (left) vs oscillating (right).
- [ ] `pytest circles_spinning/tests/` passes for shared-mode invariants.
- [ ] README one-liner in repo root or `circles_spinning/` pointing to run command.
