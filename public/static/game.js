/* ============================================================
   CLASH MINI - a single-player Clash Royale style game
   Pure vanilla JS + HTML5 Canvas. No dependencies.
   ============================================================ */
(() => {
  'use strict';

  // ---------- Arena dimensions (logical coordinates) ----------
  const W = 360;          // arena width
  const H = 600;          // arena height
  const RIVER_Y = H / 2;  // river splits the field
  const BRIDGE_X = [W * 0.27, W * 0.73]; // two bridges
  const LANE_X = { left: W * 0.27, right: W * 0.73 };

  // ---------- Card / Troop definitions ----------
  // hp, dmg, range(px), speed(px/s), attackSpeed(s), aoe, targetsAir, flying, count
  const TROOPS = {
    knight:   { name: 'Knight',   emoji: '🛡️', cost: 3, hp: 700,  dmg: 90,  range: 22, speed: 50, atk: 1.1, count: 1, r: 12, color: '#c9a063' },
    archer:   { name: 'Archers',  emoji: '🏹', cost: 3, hp: 130,  dmg: 45,  range: 90, speed: 55, atk: 1.0, count: 2, r: 9,  color: '#7bd17b', ranged: true },
    giant:    { name: 'Giant',    emoji: '👹', cost: 5, hp: 1800, dmg: 140, range: 22, speed: 38, atk: 1.5, count: 1, r: 16, color: '#d68a5d', buildingsOnly: true },
    goblins:  { name: 'Goblins',  emoji: '👺', cost: 2, hp: 90,   dmg: 55,  range: 18, speed: 80, atk: 0.7, count: 3, r: 8,  color: '#8cd14d' },
    wizard:   { name: 'Wizard',   emoji: '🧙', cost: 5, hp: 340,  dmg: 130, range: 95, speed: 50, atk: 1.4, count: 1, r: 11, color: '#9b6bff', ranged: true, aoe: 26 },
    minions:  { name: 'Minions',  emoji: '🦇', cost: 3, hp: 100,  dmg: 42,  range: 50, speed: 75, atk: 1.0, count: 3, r: 8,  color: '#6b9bff', ranged: true, flying: true },
    musket:   { name: 'Musketeer',emoji: '🔫', cost: 4, hp: 280,  dmg: 100, range: 110,speed: 50, atk: 1.0, count: 1, r: 10, color: '#e0a0d0', ranged: true },
    barbs:    { name: 'Barbarians',emoji:'⚔️', cost: 5, hp: 360,  dmg: 75,  range: 20, speed: 55, atk: 1.0, count: 4, r: 9,  color: '#e0b050' }
  };

  const CARD_KEYS = Object.keys(TROOPS);

  // ---------- Game state ----------
  let canvas, ctx, dpr = 1;
  let state = null;
  let lastTs = 0;
  let rafId = null;

  function makeTower(team, kind, x, y) {
    const hp = kind === 'king' ? 2600 : 1400;
    return {
      type: 'tower', kind, team, x, y,
      hp, maxHp: hp,
      r: kind === 'king' ? 26 : 20,
      range: kind === 'king' ? 100 : 110,
      dmg: kind === 'king' ? 90 : 80,
      atk: 0.9, cd: 0,
      active: kind !== 'king', // king tower activates when hit or a princess falls
      dead: false
    };
  }

  function initState() {
    const towers = [
      // Enemy (team 0, top)
      makeTower(0, 'princess', LANE_X.left,  H * 0.18),
      makeTower(0, 'princess', LANE_X.right, H * 0.18),
      makeTower(0, 'king',     W / 2,        H * 0.08),
      // Player (team 1, bottom)
      makeTower(1, 'princess', LANE_X.left,  H * 0.82),
      makeTower(1, 'princess', LANE_X.right, H * 0.82),
      makeTower(1, 'king',     W / 2,        H * 0.92),
    ];

    return {
      units: [],
      projectiles: [],
      effects: [],
      towers,
      player: { elixir: 5, hand: drawHand(), nextQueue: shuffle(CARD_KEYS.slice()), selected: -1 },
      enemy:  { elixir: 5, hand: drawHand(), nextQueue: shuffle(CARD_KEYS.slice()), aiCd: 2 },
      crowns: { 0: 0, 1: 0 }, // enemy crowns / player crowns destroyed against opponent
      time: 180,             // 3 minutes
      overtime: false,
      over: false,
      result: null
    };
  }

  function shuffle(a) { for (let i = a.length - 1; i > 0; i--) { const j = (Math.random() * (i + 1)) | 0; [a[i], a[j]] = [a[j], a[i]]; } return a; }
  function drawHand() { const pool = shuffle(CARD_KEYS.slice()); return pool.slice(0, 4); }

  // ---------- Deployment ----------
  function deploy(team, cardKey, x, y) {
    const def = TROOPS[cardKey];
    const formationOffsets = [];
    const n = def.count;
    for (let i = 0; i < n; i++) {
      const angle = (i / n) * Math.PI * 2;
      const rad = n > 1 ? 14 : 0;
      formationOffsets.push([Math.cos(angle) * rad, Math.sin(angle) * rad]);
    }
    for (let i = 0; i < n; i++) {
      state.units.push({
        type: 'unit', team, key: cardKey, def,
        x: x + formationOffsets[i][0],
        y: y + formationOffsets[i][1],
        hp: def.hp, maxHp: def.hp,
        cd: 0, target: null,
        spawnT: 0.35 // small spawn delay (cannot act immediately)
      });
    }
    spawnEffect(x, y, '#ffffff');
  }

  function spawnEffect(x, y, color) {
    state.effects.push({ x, y, r: 4, max: 28, color, t: 0 });
  }

  // ---------- Targeting ----------
  function enemiesOf(team) {
    const list = [];
    for (const u of state.units) if (u.team !== team && u.hp > 0) list.push(u);
    for (const t of state.towers) if (t.team !== team && !t.dead) list.push(t);
    return list;
  }

  function findTarget(unit) {
    const def = unit.def;
    const candidates = enemiesOf(unit.team).filter(e => {
      if (def.buildingsOnly && e.type !== 'tower') return false;
      if (e.type === 'unit' && e.def.flying && !def.ranged && !def.flying) return false; // ground melee can't hit air
      return true;
    });
    let best = null, bestD = Infinity;
    for (const e of candidates) {
      const d = dist2(unit, e);
      if (d < bestD) { bestD = d; best = e; }
    }
    return best;
  }

  function dist(a, b) { return Math.hypot(a.x - b.x, a.y - b.y); }
  function dist2(a, b) { const dx = a.x - b.x, dy = a.y - b.y; return dx * dx + dy * dy; }

  // ---------- Update loop ----------
  function update(dt) {
    if (state.over) return;

    // timer
    state.time -= dt;
    if (state.time <= 0) {
      if (!state.overtime) { enterOvertime(); }
    }

    // elixir regen (1 per ~2.8s, double in overtime)
    const rate = state.overtime ? 1 / 1.4 : 1 / 2.8;
    state.player.elixir = Math.min(10, state.player.elixir + rate * dt);
    state.enemy.elixir = Math.min(10, state.enemy.elixir + rate * dt);

    // AI
    updateAI(dt);

    // units
    for (const u of state.units) {
      if (u.hp <= 0) continue;
      if (u.spawnT > 0) { u.spawnT -= dt; continue; }
      stepUnit(u, dt);
    }

    // towers shoot
    for (const t of state.towers) {
      if (t.dead || !t.active) continue;
      t.cd -= dt;
      const tgt = findTowerTarget(t);
      if (tgt && t.cd <= 0) {
        fireProjectile(t, tgt, t.dmg, '#ffd766');
        t.cd = t.atk;
      }
    }

    // projectiles
    for (const p of state.projectiles) stepProjectile(p, dt);

    // effects
    for (const e of state.effects) { e.t += dt; e.r = 4 + (e.max - 4) * (e.t / 0.3); }

    // cleanup dead units / towers / spent stuff
    cleanup();

    // check win conditions
    checkWin();
  }

  function findTowerTarget(t) {
    let best = null, bestD = Infinity;
    for (const u of state.units) {
      if (u.team === t.team || u.hp <= 0 || u.spawnT > 0) continue;
      const d = dist(t, u);
      if (d <= t.range && d < bestD) { bestD = d; best = u; }
    }
    return best;
  }

  function stepUnit(u, dt) {
    const def = u.def;
    // validate target
    if (!u.target || u.target.hp <= 0 || u.target.dead) u.target = findTarget(u);
    const tgt = u.target;
    if (!tgt) return;

    const d = dist(u, tgt);
    const reach = def.range + (tgt.r || 0);
    if (d > reach) {
      // move toward target, but route via bridges if crossing the river
      moveToward(u, tgt, dt);
    } else {
      // attack
      u.cd -= dt;
      if (u.cd <= 0) {
        if (def.ranged) {
          fireProjectile(u, tgt, def.dmg, def.color, def.aoe || 0);
        } else {
          dealDamage(tgt, def.dmg);
          if (def.aoe) splashDamage(tgt, def.dmg, def.aoe, u.team);
        }
        u.cd = def.atk;
      }
    }
  }

  function moveToward(u, tgt, dt) {
    let tx = tgt.x, ty = tgt.y;
    // If crossing the river and not flying, route to nearest bridge
    const crossing = (u.y < RIVER_Y) !== (tgt.y < RIVER_Y);
    if (crossing && !u.def.flying) {
      const nearestBridge = Math.abs(u.x - BRIDGE_X[0]) < Math.abs(u.x - BRIDGE_X[1]) ? BRIDGE_X[0] : BRIDGE_X[1];
      if (Math.abs(u.y - RIVER_Y) > 12) { tx = nearestBridge; ty = RIVER_Y; }
    }
    const dx = tx - u.x, dy = ty - u.y;
    const len = Math.hypot(dx, dy) || 1;
    const step = u.def.speed * dt;
    u.x += (dx / len) * step;
    u.y += (dy / len) * step;
    // keep inside arena
    u.x = Math.max(u.def.r, Math.min(W - u.def.r, u.x));
  }

  function fireProjectile(from, tgt, dmg, color, aoe = 0) {
    state.projectiles.push({
      x: from.x, y: from.y, tgt, dmg, color, aoe,
      team: from.team, speed: 300, dead: false
    });
  }

  function stepProjectile(p, dt) {
    if (!p.tgt || p.tgt.hp <= 0 || p.tgt.dead) { p.dead = true; return; }
    const dx = p.tgt.x - p.x, dy = p.tgt.y - p.y;
    const len = Math.hypot(dx, dy) || 1;
    const step = p.speed * dt;
    if (len <= step) {
      dealDamage(p.tgt, p.dmg);
      if (p.aoe) splashDamage(p.tgt, p.dmg, p.aoe, p.team);
      spawnEffect(p.tgt.x, p.tgt.y, p.color);
      p.dead = true;
    } else {
      p.x += (dx / len) * step;
      p.y += (dy / len) * step;
    }
  }

  function splashDamage(center, dmg, radius, team) {
    for (const u of state.units) {
      if (u.team === team || u.hp <= 0) continue;
      if (dist(center, u) <= radius) dealDamage(u, dmg * 0.6);
    }
  }

  function dealDamage(target, dmg) {
    target.hp -= dmg;
    if (target.type === 'tower') {
      // activate king tower when a princess of that team dies OR king hit
      if (target.kind === 'king') target.active = true;
    }
  }

  function cleanup() {
    // dead units
    for (const u of state.units) {
      if (u.hp <= 0 && !u._dead) { u._dead = true; spawnEffect(u.x, u.y, u.def.color); }
    }
    state.units = state.units.filter(u => u.hp > 0);

    // towers
    for (const t of state.towers) {
      if (t.hp <= 0 && !t.dead) {
        t.dead = true;
        spawnEffect(t.x, t.y, '#ffd766');
        // award crown
        if (t.team === 0) state.crowns[1]++; else state.crowns[0]++;
        // if a princess dies, activate own king
        if (t.kind === 'princess') {
          const king = state.towers.find(k => k.kind === 'king' && k.team === t.team);
          if (king) king.active = true;
        }
      }
    }

    state.projectiles = state.projectiles.filter(p => !p.dead);
    state.effects = state.effects.filter(e => e.t < 0.3);
  }

  // ---------- Win / Lose ----------
  function enterOvertime() {
    state.overtime = true;
    state.time = 60; // 1 minute sudden death
    // In sudden death first crown wins; if still tied at end, compare crowns
  }

  function checkWin() {
    const enemyKing = state.towers.find(t => t.kind === 'king' && t.team === 0);
    const playerKing = state.towers.find(t => t.kind === 'king' && t.team === 1);

    if (enemyKing.dead) return endGame('win', 'You destroyed the enemy King Tower!');
    if (playerKing.dead) return endGame('lose', 'Your King Tower was destroyed!');

    if (state.overtime) {
      // sudden death: first crown decides
      if (state.crowns[1] > state.crowns[0]) return endGame('win', 'Sudden Death crown — you win!');
      if (state.crowns[0] > state.crowns[1]) return endGame('lose', 'Sudden Death crown — you lose!');
      if (state.time <= 0) return endGame('draw', 'Draw — no crowns in Sudden Death.');
    } else if (state.time <= 0) {
      // handled by overtime entry; safety net
    }
  }

  function endGame(result, sub) {
    if (state.over) return;
    state.over = true;
    state.result = result;
    const title = result === 'win' ? '🏆 Victory!' : result === 'lose' ? '💀 Defeat' : '🤝 Draw';
    document.getElementById('result-title').textContent = title;
    document.getElementById('result-sub').textContent = sub;
    document.getElementById('result-overlay').classList.remove('hidden');
  }

  // ---------- AI opponent ----------
  function updateAI(dt) {
    const ai = state.enemy;
    ai.aiCd -= dt;
    if (ai.aiCd > 0) return;

    // Find an affordable card
    const affordable = ai.hand.filter(k => TROOPS[k].cost <= ai.elixir);
    if (affordable.length === 0) { ai.aiCd = 0.6; return; }

    // Strategy: react to threats; otherwise build a push when elixir is high
    const myThreats = state.units.filter(u => u.team === 1 && u.y < RIVER_Y + 80); // player units near/over river
    let key, x, y;

    if (myThreats.length > 0 && Math.random() < 0.8) {
      // defend: drop near the most advanced threat, on enemy side
      const threat = myThreats.reduce((a, b) => (b.y < a.y ? b : a));
      key = pickDefensive(affordable);
      x = clampX(threat.x);
      y = RIVER_Y * 0.55; // enemy side
    } else if (ai.elixir >= 7 || Math.random() < 0.35) {
      // attack: push a lane
      key = affordable[(Math.random() * affordable.length) | 0];
      const lane = Math.random() < 0.5 ? LANE_X.left : LANE_X.right;
      x = clampX(lane + (Math.random() * 30 - 15));
      y = RIVER_Y * 0.6;
    } else {
      ai.aiCd = 0.5;
      return;
    }

    ai.elixir -= TROOPS[key].cost;
    deploy(0, key, x, y);
    cycleCard(ai, key);
    ai.aiCd = 0.8 + Math.random() * 1.6; // think time
  }

  function pickDefensive(affordable) {
    // prefer high-dps / swarm cards for defense
    const pref = ['wizard', 'musket', 'archer', 'minions', 'goblins', 'barbs', 'knight', 'giant'];
    for (const p of pref) if (affordable.includes(p)) return p;
    return affordable[0];
  }

  function clampX(x) { return Math.max(20, Math.min(W - 20, x)); }

  // ---------- Card cycling ----------
  function cycleCard(side, usedKey) {
    const idx = side.hand.indexOf(usedKey);
    if (idx === -1) return;
    if (!side.nextQueue || side.nextQueue.length === 0) side.nextQueue = shuffle(CARD_KEYS.slice());
    // pull next that's not already in hand
    let next = side.nextQueue.shift();
    let guard = 0;
    while (side.hand.includes(next) && guard < 20) { side.nextQueue.push(next); next = side.nextQueue.shift(); guard++; }
    side.hand[idx] = next;
  }

  // ---------- Rendering ----------
  function render() {
    ctx.clearRect(0, 0, W, H);

    // Field background
    drawField();

    // Towers
    for (const t of state.towers) drawTower(t);

    // Units
    for (const u of state.units) drawUnit(u);

    // Projectiles
    for (const p of state.projectiles) {
      ctx.fillStyle = p.color;
      ctx.beginPath(); ctx.arc(p.x, p.y, 3.5, 0, Math.PI * 2); ctx.fill();
    }

    // Effects
    for (const e of state.effects) {
      ctx.globalAlpha = Math.max(0, 1 - e.t / 0.3);
      ctx.strokeStyle = e.color; ctx.lineWidth = 2;
      ctx.beginPath(); ctx.arc(e.x, e.y, e.r, 0, Math.PI * 2); ctx.stroke();
      ctx.globalAlpha = 1;
    }

    // Deploy hint (player half highlight when card selected)
    if (state.player.selected >= 0) {
      ctx.fillStyle = 'rgba(77,155,255,0.10)';
      ctx.fillRect(0, RIVER_Y, W, H - RIVER_Y);
    }
  }

  function drawField() {
    // top (enemy) and bottom (player) halves
    ctx.fillStyle = '#2e7d4f';
    ctx.fillRect(0, 0, W, RIVER_Y);
    ctx.fillStyle = '#2a6e47';
    ctx.fillRect(0, RIVER_Y, W, H - RIVER_Y);

    // tile stripes
    ctx.fillStyle = 'rgba(255,255,255,0.03)';
    for (let y = 0; y < H; y += 40) ctx.fillRect(0, y, W, 20);

    // river
    ctx.fillStyle = '#3aa0d6';
    ctx.fillRect(0, RIVER_Y - 14, W, 28);
    ctx.fillStyle = 'rgba(255,255,255,0.15)';
    for (let x = 0; x < W; x += 24) ctx.fillRect(x, RIVER_Y - 4, 10, 3);

    // bridges
    ctx.fillStyle = '#9c6b3f';
    for (const bx of BRIDGE_X) ctx.fillRect(bx - 16, RIVER_Y - 16, 32, 32);
  }

  function drawTower(t) {
    if (t.dead) {
      // rubble
      ctx.fillStyle = '#555';
      ctx.fillRect(t.x - t.r * 0.7, t.y - t.r * 0.5, t.r * 1.4, t.r);
      return;
    }
    const base = t.team === 0 ? '#b0413e' : '#3d6bb0';
    const top = t.team === 0 ? '#d6605d' : '#5d8fd6';
    ctx.fillStyle = base;
    ctx.fillRect(t.x - t.r, t.y - t.r, t.r * 2, t.r * 2);
    ctx.fillStyle = top;
    ctx.fillRect(t.x - t.r, t.y - t.r, t.r * 2, t.r * 0.5);
    // crenellations
    ctx.fillStyle = base;
    for (let i = -1; i <= 1; i++) ctx.fillRect(t.x + i * t.r * 0.7 - 3, t.y - t.r - 4, 6, 5);
    // king marker
    if (t.kind === 'king') {
      ctx.font = '14px serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
      ctx.fillText('👑', t.x, t.y);
    }
    drawHpBar(t.x, t.y - t.r - 9, t.r * 2, t.hp / t.maxHp, t.team);
  }

  function drawUnit(u) {
    const def = u.def;
    // spawn fade
    if (u.spawnT > 0) ctx.globalAlpha = 0.5;
    // body
    ctx.fillStyle = u.team === 0 ? shade(def.color, -25) : def.color;
    ctx.beginPath(); ctx.arc(u.x, u.y, def.r, 0, Math.PI * 2); ctx.fill();
    // team ring
    ctx.strokeStyle = u.team === 0 ? '#ff7b7b' : '#7bb3ff';
    ctx.lineWidth = 2; ctx.stroke();
    // emoji
    ctx.font = (def.r * 1.4 | 0) + 'px serif';
    ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
    ctx.fillText(def.emoji, u.x, u.y + 1);
    ctx.globalAlpha = 1;
    // hp
    drawHpBar(u.x, u.y - def.r - 6, def.r * 2.2, u.hp / u.maxHp, u.team);
  }

  function drawHpBar(cx, cy, w, frac, team) {
    frac = Math.max(0, Math.min(1, frac));
    const h = 3.5;
    ctx.fillStyle = 'rgba(0,0,0,0.5)';
    ctx.fillRect(cx - w / 2, cy, w, h);
    ctx.fillStyle = team === 0 ? '#ff5d5d' : '#4dff7b';
    ctx.fillRect(cx - w / 2, cy, w * frac, h);
  }

  function shade(hex, amt) {
    const n = parseInt(hex.slice(1), 16);
    let r = (n >> 16) + amt, g = ((n >> 8) & 255) + amt, b = (n & 255) + amt;
    r = Math.max(0, Math.min(255, r)); g = Math.max(0, Math.min(255, g)); b = Math.max(0, Math.min(255, b));
    return `rgb(${r},${g},${b})`;
  }

  // ---------- HUD updates ----------
  function updateHUD() {
    const e = Math.floor(state.player.elixir);
    document.getElementById('elixir-fill').style.width = (state.player.elixir / 10 * 100) + '%';
    document.getElementById('elixir-text').textContent = e + '/10';
    document.getElementById('player-crowns').textContent = state.crowns[1];
    document.getElementById('enemy-crowns').textContent = state.crowns[0];

    const tEl = document.getElementById('timer');
    const t = Math.max(0, Math.ceil(state.time));
    const m = Math.floor(t / 60), s = t % 60;
    tEl.textContent = (state.overtime ? 'OT ' : '') + m + ':' + (s < 10 ? '0' : '') + s;
    tEl.classList.toggle('urgent', state.overtime || t <= 30);

    renderHand();
  }

  let handBuilt = false;
  function renderHand() {
    const cont = document.getElementById('card-hand');
    if (!handBuilt) cont.innerHTML = '';
    state.player.hand.forEach((key, i) => {
      const def = TROOPS[key];
      let el = cont.children[i];
      if (!el) {
        el = document.createElement('div');
        el.className = 'card';
        el.innerHTML = `<span class="emoji"></span><span class="name"></span><span class="cost"></span>`;
        el.addEventListener('click', () => selectCard(i));
        cont.appendChild(el);
      }
      el.dataset.key = key;
      el.querySelector('.emoji').textContent = def.emoji;
      el.querySelector('.name').textContent = def.name;
      el.querySelector('.cost').textContent = def.cost;
      el.classList.toggle('selected', state.player.selected === i);
      el.classList.toggle('disabled', state.player.elixir < def.cost);
    });
    handBuilt = true;
  }

  function selectCard(i) {
    const key = state.player.hand[i];
    if (state.player.elixir < TROOPS[key].cost) return;
    state.player.selected = state.player.selected === i ? -1 : i;
    renderHand();
  }

  // ---------- Input: deploy on canvas tap ----------
  function onArenaTap(clientX, clientY) {
    if (state.over) return;
    const sel = state.player.selected;
    if (sel < 0) return;
    const rect = canvas.getBoundingClientRect();
    const x = (clientX - rect.left) / rect.width * W;
    const y = (clientY - rect.top) / rect.height * H;
    // player can only deploy on their half (below river)
    if (y < RIVER_Y + 6) {
      flashInvalid();
      return;
    }
    const key = state.player.hand[sel];
    const def = TROOPS[key];
    if (state.player.elixir < def.cost) return;
    state.player.elixir -= def.cost;
    deploy(1, key, clampX(x), Math.min(H - 30, y));
    cycleCard(state.player, key);
    state.player.selected = -1;
    renderHand();
  }

  function flashInvalid() {
    const wrap = document.getElementById('arena-wrap');
    wrap.style.outline = '3px solid #ff5d5d';
    setTimeout(() => (wrap.style.outline = ''), 150);
  }

  // ---------- Main loop ----------
  function loop(ts) {
    if (!lastTs) lastTs = ts;
    let dt = (ts - lastTs) / 1000;
    lastTs = ts;
    dt = Math.min(dt, 0.05); // cap delta to avoid big jumps

    update(dt);
    render();
    updateHUD();

    rafId = requestAnimationFrame(loop);
  }

  // ---------- Start / control ----------
  function startBattle() {
    state = initState();
    handBuilt = false;
    document.getElementById('card-hand').innerHTML = '';
    document.getElementById('menu-screen').classList.add('hidden');
    document.getElementById('battle-screen').classList.remove('hidden');
    document.getElementById('result-overlay').classList.add('hidden');
    setupCanvas();
    lastTs = 0;
    if (rafId) cancelAnimationFrame(rafId);
    rafId = requestAnimationFrame(loop);
  }

  function toMenu() {
    if (rafId) cancelAnimationFrame(rafId);
    rafId = null;
    document.getElementById('battle-screen').classList.add('hidden');
    document.getElementById('result-overlay').classList.add('hidden');
    document.getElementById('menu-screen').classList.remove('hidden');
  }

  function setupCanvas() {
    canvas = document.getElementById('arena');
    ctx = canvas.getContext('2d');
    // crisp scaling: keep internal logical size W x H, CSS handles display size
    const cssW = canvas.clientWidth || W;
    const cssH = canvas.clientHeight || H;
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = W * dpr;
    canvas.height = H * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  // ---------- Wire up UI ----------
  function init() {
    document.getElementById('btn-start').addEventListener('click', startBattle);
    document.getElementById('btn-rematch').addEventListener('click', startBattle);
    document.getElementById('btn-menu').addEventListener('click', toMenu);
    document.getElementById('btn-howto').addEventListener('click', () => {
      document.getElementById('howto-box').classList.toggle('hidden');
    });

    const arena = document.getElementById('arena');
    arena.addEventListener('click', (e) => onArenaTap(e.clientX, e.clientY));
    arena.addEventListener('touchstart', (e) => {
      e.preventDefault();
      const t = e.changedTouches[0];
      onArenaTap(t.clientX, t.clientY);
    }, { passive: false });

    window.addEventListener('resize', () => { if (state && !state.over) setupCanvas(); });
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
