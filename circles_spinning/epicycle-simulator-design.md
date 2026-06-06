# Nested Rotating Circles Simulator — Technical Design

## 1. Purpose

An interactive visualization of the physics problem: *N* circles, each of radius
`r_i = λ·r_{i-1}` (0 < λ < 1), all rotating at the **same** angular frequency ω
relative to the inertial frame. The center of `C_1` is fixed; each subsequent
center is pinned to the previous circle. A mass rides on the outermost circle `C_N`.

The simulator should make the central insight **visually obvious**: because every
circle shares one ω in the inertial frame, the displacement vectors stay rigidly
locked relative to each other, the whole assembly spins as one rigid body, and the
mass traces a **simple circle** — so its speed and acceleration magnitude are
**constant**.

## 2. The Physics (model spec)

Position of the mass relative to the center of `C_1`:

```
R(t) = Σ_{i=1..N}  r_i · [ cos(ωt + φ_i),  sin(ωt + φ_i) ]
```

Key modeling choice — **shared inertial ω**:
- Every term advances by the *same* phase `ωt`, so the phase offsets `φ_i` between
  segments never change.
- The summed vector `R_net` therefore has **constant magnitude** and rotates at ω.
- Velocity:      `|v| = ω·|R_net|`     → constant
- Acceleration:  `|a| = ω²·|R_net|`    → constant (answer **E**)

**Contrast mode (educational toggle):** allow an alternative "relative ω" model
where each circle rotates at ω *relative to its parent* (compound epicycles). This
produces the classic spirograph/hypotrochoid path with **oscillating** acceleration,
so users can see *why* the distinction in the problem statement matters.

### Derived quantities to display live
- `|R_net|`, `|v|`, `|a|` as numeric readouts + small time-series sparklines.
- Period of the full path: `2π/ω` in shared mode.

## 3. Parameters / Controls

| Control | Range | Default | Notes |
|---|---|---|---|
| N (number of circles) | 1–8 | 4 | matches the problem (N=4) |
| λ (radius ratio) | 0.1–0.95 | 0.5 | r_i = λ·r_{i-1} |
| ω (frequency) | 0.2–3.0 rad/s | 1.0 | drives animation speed |
| r₁ (base radius) | fixed/auto | auto-fit | scales to canvas |
| Initial phases φ_i | per-circle / aligned | aligned | optional advanced panel |
| Mode | shared-ω / relative-ω | shared | the core comparison |
| Play / Pause / Reset | — | — | — |
| Speed multiplier | 0.25×–4× | 1× | sim-time scaling |
| Show trail | on/off | on | fades over one period |
| Show acceleration vector | on/off | on | arrow from mass |

## 4. Architecture

Single-file React artifact (self-contained, no external storage).

```
<Simulator>
 ├─ <Canvas>            // requestAnimationFrame render loop, 2D context
 │    ├─ draw circles (nested)
 │    ├─ draw center markers + connecting radii
 │    ├─ draw mass on C_N
 │    ├─ draw trail (ring buffer of recent points)
 │    └─ draw velocity/acceleration vectors
 ├─ <ControlPanel>      // sliders, toggles, mode switch
 ├─ <Readouts>          // |R_net|, |v|, |a| + sparklines
 └─ useAnimationLoop()  // hook: t, dt, play state
```

### State
- `params` (N, λ, ω, mode, …) in `useState`.
- `simTime` advanced in the RAF loop via accumulated `dt × speed`.
- Geometry recomputed each frame from `simTime` (pure function `computePositions(params, t)`).
- Trail stored as a fixed-length ring buffer (e.g. 600 points) to bound memory.

### Render math per frame
```
centers[0] = (0,0)
for i in 1..N:
    angle_i = mode === 'shared' ? (ω·t + φ_i)
                                : (ω·t + cumulativePhase_i)   // relative mode
    point_i = centers[i-1] + r_i·(cosθ, sinθ)
    centers[i] = point_i
mass = point_N
```

Acceleration computed analytically (not finite-difference) for accuracy:
```
a = -ω² · Σ r_i · (cos, sin)   // shared mode → just -ω²·R_net
```

## 5. Visual / UX Direction

- **Aesthetic:** clean technical/blueprint — dark slate canvas, thin cyan circle
  strokes, warm-amber mass dot, faint grid. Monospace for numeric readouts,
  a refined display font for headings.
- Circles drawn with decreasing opacity so the nesting reads clearly.
- The acceleration vector is the visual hero: in shared mode it stays a constant
  length and simply rotates; this is the "aha."
- A live `|a|` sparkline that flatlines in shared mode vs. oscillates in relative
  mode is the strongest teaching device.

## 6. Build Phases

1. **Geometry + static render** — draw N nested circles for a frozen t.
2. **Animation loop** — RAF, play/pause/reset, time scaling.
3. **Controls** — N, λ, ω sliders wired to live geometry.
4. **Trail + vectors** — ring-buffer path, velocity/acceleration arrows.
5. **Readouts + sparklines** — numeric panel, flat-vs-oscillating |a|.
6. **Mode toggle** — shared-ω vs relative-ω comparison.
7. **Polish** — styling, labels (C₁…C_N), responsive layout.

## 7. Technical Notes / Edge Cases

- No `localStorage`/`sessionStorage` (unsupported in artifacts) — keep all state in React.
- Auto-fit `r₁` so the full assembly fits the canvas as N and λ change
  (max reach = Σ r_i = r₁·(1−λ^N)/(1−λ)).
- Use device-pixel-ratio scaling for crisp lines on high-DPI screens.
- Clamp animation `dt` (e.g. ≤ 50 ms) to avoid jumps after tab refocus.
- Trail length should cover ~one full period for a clean closed loop.

## 8. Open Questions

- Should phases φ_i be user-editable per circle, or only aligned/random presets?
- Default to 2D `<canvas>` (proposed) vs SVG — canvas wins for the trail + 60fps.
- Include a side-by-side shared/relative split view, or a single toggle?

## 9. Execution Plan

**Delivery target:** standalone single-file `tmptodo/simulator/epicycle-simulator.html`
(inline `<style>` + `<script>`), opens in any browser, no build step.

**Stack decision — vanilla JS + `<canvas>` (not React-via-CDN):** for a single self-contained
file with a 60fps canvas loop, vanilla avoids the Babel-in-browser transform cost; the canvas
drawing is imperative anyway, and the only "components" are sliders/toggles that map cleanly to
plain DOM + event listeners. The math/render core is identical if React is layered on later — the
only change would be wrapping the control panel in React via CDN.

### Phase 0 — Scaffold (single file)
- Create the `.html` with a **two-canvas split layout** (left/right), a shared control sidebar, a per-panel readouts area, inline `<script>`. (Phases 1–5 build against the left canvas first; Phase 6 lights up the right.)
- DPR-aware canvas sizing (`canvas.width = cssW * devicePixelRatio`, `ctx.scale(dpr,dpr)`) + `resize` handler (§7).
- Establish a `params` object as the single source of truth (N, λ, ω, mode, speed, toggles).

### Phase 1 — Geometry + static render (Build Phase 1)
- Pure function `computePositions(params, t)` → `centers[0..N]`, `mass`, `R_net` (§4).
- Auto-fit `r₁`: `maxReach = r₁·(1−λ^N)/(1−λ)`; solve `r₁` so it fits ~45% of min(canvas dim); recompute on N/λ change (§7).
- Draw nested circles (decreasing opacity), center markers, connecting radii, mass dot for a frozen `t`.
- **Checkpoint:** static frame correct at N=4, λ=0.5.

### Phase 2 — Animation loop (Build Phase 2)
- `requestAnimationFrame` loop; advance `simTime += clamp(dt,0,50ms) * speed` (dt clamp, §7).
- Play / Pause / Reset wired to `simTime` and loop state.
- **Checkpoint:** smooth rotation, no jump on tab refocus.

### Phase 3 — Controls (Build Phase 3)
- Sliders: N (1–8), λ (0.1–0.95), ω (0.2–3.0), speed (0.25×–4×), each with live value label, wired to `params` + geometry recompute.
- **Checkpoint:** dragging any slider updates the drawing instantly.

### Phase 4 — Trail + vectors (Build Phase 4)
- Ring buffer (~600 pts) of recent `mass` positions; fading polyline over ~one period (§7).
- Acceleration vector (visual hero): arrow from mass, `a = -ω²·R_net` analytically, not finite-difference (§4). Velocity arrow optional/toggle.
- Toggles: show trail, show acceleration vector (§3).
- **Checkpoint:** in shared mode the accel arrow stays constant length and just rotates.

### Phase 5 — Readouts + sparklines (Build Phase 5)
- Numeric panel (monospace): `|R_net|`, `|v|=ω·|R_net|`, `|a|=ω²·|R_net|`, period `2π/ω` (§2).
- Small `|a|` sparkline (own tiny canvas, ring buffer) — the key teaching device; flatlines in shared mode.
- **Checkpoint:** `|a|` readout + sparkline flat in shared mode.

### Phase 6 — Side-by-side split view (Build Phase 6, the core comparison)
- Render **two canvases simultaneously** — left `shared-ω`, right `relative-ω` — sharing one set of controls (N, λ, ω, speed) and one `simTime`. Only `angle_i` differs: shared `ωt + φ_i`; relative cumulative phase per nesting level (§2, §4).
- Generalize Phase 1–5 draw routines to take a `(ctx, mode)` target so both panels reuse the same `computePositions` / trail / vector / sparkline code.
- Each panel gets its own ring buffer, readouts, and `|a|` sparkline so the flat (left) vs oscillating (right) contrast is visible at a glance without toggling.
- **Checkpoint:** both panels animate in lockstep; left path is a circle with a flat `|a|`, right is a hypotrochoid with an oscillating `|a|`.

### Phase 7 — Polish (Build Phase 7)
- Dark slate canvas, thin cyan strokes, warm-amber mass, faint grid, monospace readouts, display font for headings (§5).
- Labels C₁…C_N, responsive sidebar/canvas layout, all state in JS (no localStorage) (§7).

### Resolved defaults for the open questions (§8)
- **Phases φ_i:** ship aligned-only for v1; per-circle editing is a stretch goal.
- **Split vs toggle:** ship a **side-by-side split view** — shared-ω and relative-ω rendered simultaneously, sharing one set of controls (N, λ, ω, speed) and one `simTime`, so the flat-vs-oscillating contrast is visible at a glance without toggling.
