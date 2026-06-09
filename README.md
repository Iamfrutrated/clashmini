# Clash Mini ⚔️ — A Clash Royale-style Web Game

## Project Overview
- **Name**: Clash Mini
- **Goal**: A single-player, browser-based tower-battle game inspired by Clash Royale. Deploy troops, manage elixir, destroy enemy towers, and beat an AI opponent.
- **Type**: Pure client-side HTML5 Canvas game served by a lightweight Hono backend on Cloudflare Pages.

## ✅ Currently Completed Features
- **Full game loop** at 60fps using `requestAnimationFrame` with delta-time physics.
- **Elixir system** — regenerates over time (max 10), faster in overtime. Cards cost elixir.
- **8 troop cards** with distinct stats (HP / damage / range / speed / count / behaviors):
  - 🛡️ Knight, 🏹 Archers, 👹 Giant (buildings-only), 👺 Goblins, 🧙 Wizard (splash),
    🦇 Minions (flying), 🔫 Musketeer (long range), ⚔️ Barbarians (swarm).
- **Card hand & cycling** — 4-card hand, draw the next card after deploying.
- **Tower system** — 2 Princess Towers + 1 King Tower per side. King activates when a princess falls or it gets hit.
- **Combat AI for units** — targeting, melee vs. ranged attacks, projectiles, splash/AoE damage, flying vs. ground rules, bridge pathing across the river.
- **AI opponent** — reacts to player threats (defends) and builds lane pushes when elixir is high.
- **Win/lose conditions**:
  - Instant win/loss when a King Tower is destroyed.
  - 3-minute match; **Sudden Death overtime** (first crown wins) if tied.
- **HUD** — crown counters, match timer (with urgent pulse), elixir bar, interactive card deck.
- **Victory / Defeat / Draw screen** with Rematch and Main Menu.
- **Mobile-friendly** — touch + click input, responsive 360×600 arena.

## 🎮 User Guide
1. Open the app and click **▶ Battle!**
2. 💧 Watch your **elixir bar** fill at the bottom.
3. 👆 **Tap a card** to select it (must be affordable), then **tap your half** of the arena (below the river) to deploy.
4. 🏰 Send troops across the bridges to destroy enemy **Princess Towers**, then the **King Tower** for an instant win.
5. ⏱️ If neither King falls in 3 minutes, the game goes to **Sudden Death** — the first crown wins.

## 🌐 Live URL
- **Production (Cloudflare)**: https://88ed5f64-7a47-4c08-a066-b3c74307544a.vip.gensparksite.com

## 🔌 Functional Entry URIs
- `GET /` — The game (HTML page, loads the canvas + UI).
- `GET /static/game.js` — Game engine (all logic, AI, rendering).
- `GET /static/style.css` — Styles / layout.
- `GET /api/health` — Health check, returns `{ "ok": true, "game": "clash-mini" }`.

## 🗄️ Data Architecture
- **Data Models**: All game state (units, towers, projectiles, elixir, hands, timer) lives in-memory in the browser during a match — no persistence required for core gameplay.
- **Storage Services**: None currently. (A trophy/high-score leaderboard could be added via **Cloudflare D1**.)
- **Data Flow**: Client-only game loop → state update → canvas render. The Hono backend only serves the static page and assets.

## 🚧 Features Not Yet Implemented
- Persistent leaderboard / trophy progression (would use Cloudflare D1).
- Deck builder / card selection screen (deck is currently randomized each match).
- Spell cards (Fireball, Arrows, Zap) and buildings (Cannon, Tesla).
- Difficulty levels for the AI.
- Sound effects and music.
- Multiplayer (not supported on Cloudflare Pages — would require a separate real-time server).

## 👉 Recommended Next Steps
1. Add a **deck-builder** screen so players pick their 8 cards.
2. Introduce **spell cards** and **defensive buildings** for deeper strategy.
3. Add **Cloudflare D1** to store a high-score / win-streak leaderboard.
4. Add **sound** and basic particle juice for hits and deaths.
5. Tune balance (troop stats, AI think time, elixir rate) based on playtesting.

## 🚀 Deployment
- **Platform**: Cloudflare (Workers for Platform), Genspark-managed hosting.
- **Status**: ✅ Live in production at the URL above.
- **Tech Stack**: Hono + TypeScript + Vite + HTML5 Canvas + vanilla JS.
- **Local dev**:
  ```bash
  npm install
  npm run build
  pm2 start ecosystem.config.cjs   # serves on http://localhost:3000
  ```
- **Production deploy**:
  ```bash
  npm run build
  npx wrangler pages deploy dist --project-name webapp
  ```
- **Last Updated**: 2026-06-09
