import { Hono } from 'hono'
import { serveStatic } from 'hono/cloudflare-workers'

const app = new Hono()

// Serve static assets (game JS, CSS, images)
app.use('/static/*', serveStatic({ root: './public' }))

app.get('/', (c) => {
  return c.html(`<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no" />
  <title>Clash Mini — Royale Clone</title>
  <meta name="description" content="A single-player Clash Royale style tower-battle game playable in the browser." />
  <link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'><text y='.9em' font-size='90'>⚔️</text></svg>" />
  <link href="/static/style.css" rel="stylesheet" />
</head>
<body>
  <div id="game-root">
    <!-- Start / Menu screen -->
    <section id="menu-screen" class="overlay-screen">
      <div class="menu-card">
        <h1 class="game-title">⚔️ CLASH MINI</h1>
        <p class="game-subtitle">A Royale-style tower battle</p>
        <button id="btn-start" class="btn btn-primary">▶ Battle!</button>
        <button id="btn-howto" class="btn btn-ghost">How to play</button>
        <div id="howto-box" class="howto hidden">
          <ul>
            <li>💧 <b>Elixir</b> fills over time (max 10). Cards cost elixir.</li>
            <li>👆 Tap a card, then tap <b>your half</b> of the arena to deploy.</li>
            <li>🏰 Destroy enemy <b>towers</b>. Take the <b>King Tower</b> for instant win!</li>
            <li>⏱️ Most towers when time runs out wins. Tie → Sudden Death.</li>
          </ul>
        </div>
      </div>
    </section>

    <!-- Battle HUD + canvas -->
    <main id="battle-screen" class="hidden">
      <header id="hud-top">
        <div class="hud-side enemy">
          <span class="crown-label">👑 <span id="enemy-crowns">0</span></span>
        </div>
        <div id="timer" class="timer">3:00</div>
        <div class="hud-side player">
          <span class="crown-label">👑 <span id="player-crowns">0</span></span>
        </div>
      </header>

      <div id="arena-wrap">
        <canvas id="arena" width="360" height="600"></canvas>
        <div id="result-overlay" class="overlay-screen hidden">
          <div class="menu-card">
            <h2 id="result-title">Victory!</h2>
            <p id="result-sub"></p>
            <button id="btn-rematch" class="btn btn-primary">Rematch</button>
            <button id="btn-menu" class="btn btn-ghost">Main Menu</button>
          </div>
        </div>
      </div>

      <footer id="hud-bottom">
        <div id="elixir-bar">
          <div id="elixir-fill"></div>
          <span id="elixir-text">0/10</span>
        </div>
        <div id="card-hand"></div>
      </footer>
    </main>
  </div>

  <script src="/static/game.js"></script>
</body>
</html>`)
})

// Simple health endpoint
app.get('/api/health', (c) => c.json({ ok: true, game: 'clash-mini' }))

export default app
