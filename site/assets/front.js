// 첫 화면: AI 추천 답변을 하나씩, 또는 모두 뒤집어 리콜을 말한 답변을 찾는다.
const $ = s => document.querySelector(s), mk = (t, c, x) => { const n = document.createElement(t); if (c) n.className = c; if (x != null) n.textContent = x; return n; };
const D = JSON.parse($('#d').textContent);
const KO = { 'Claude Haiku 5.5': 'Claude', 'Gemini 3.5 Flash-Lite': 'Gemini', 'GPT-6 Luna': 'GPT', 'Google AI Overviews': '구글 AI 개요', 'Naver AI Tab': '네이버 AI 탭', 'Naver AI Briefing': '네이버 AI 브리핑' };
const still = matchMedia('(prefers-reduced-motion: reduce)').matches, hero = $('#hero'), wall = $('#wall'), cv = $('#fx'), g = cv.getContext('2d');
const COLS = 11, FLIP = 240, HANG = 760; // HANG: 물결이 다 지나간 뒤 떨어지기 시작하는 때(ms)
const N = D.answers.length, SAID = D.answers.filter(a => a[3]).length;
// 색은 style.css와 같다. 덮인 답변은 초록, 펼친 답변은 흰색, 리콜을 말한 답변은 빨강
const C = { shut: ['#478570', '#0f6e56'], open: ['#ffffff', '#99b5a6'], red: ['#b3261e', '#7f1812'], wire: '#99b5a6', ink: '#478570' };

const cells = D.models.map(m => { const c = mk('div', 'ai'); c.append(mk('p', '', KO[m] || m), mk('div')); wall.append(c); return c; });
const T = [], cnt = D.models.map(() => 0);
D.answers.forEach(a => { const k = cnt[a[1]]++; T.push({ a, r: Math.floor(k / COLS), c: k % COLS, open: 0, flip: -1, tilt: ((k * 7919 + a[1] * 31) % 100 - 50) / 600 }); });
const rows = Math.ceil(Math.max(...cnt) / COLS), red = T.find(t => t.a[3]); // 여러 개면 첫 답변을 크게 보인다
let W, H, tw, th, spr = {}, done = 0, t0 = 0, raf = 0, until = 0, cur = null, wires = [], goal;

/* 답변 그림 세 장을 미리 그려 두고 찍기만 한다. 휴대폰에서도 가볍다 */
function sprite(w, h, [fill, edge], back) {
  const s = 3, c = mk('canvas'); c.width = w * s; c.height = h * s;
  const x = c.getContext('2d'), k = w * .27; x.scale(s, s);
  x.beginPath(); x.moveTo(k, 0); x.lineTo(w - k, 0); x.lineTo(w, k); x.lineTo(w, h); x.lineTo(0, h); x.lineTo(0, k); x.closePath();
  x.fillStyle = fill; x.fill(); if (back) { x.strokeStyle = edge; x.lineWidth = 1.4; x.stroke(); }
  x.fillStyle = edge; x.fillRect(0, h - 1, w, 1); if (back) for (let i = 0; i < 2; i++) x.fillRect(w * .22, h * (.52 + i * .18), w * (i ? .36 : .56), Math.max(1, h * .05));
  x.globalCompositeOperation = 'destination-out'; x.beginPath(); x.arc(w / 2, h * .17, w * .12, 0, 7); x.fill(); return c;
}
function layout() {
  const R = hero.getBoundingClientRect(), d = Math.min(devicePixelRatio || 1, 2); if (!R.width) return;
  W = R.width; H = R.height; cv.width = W * d; cv.height = H * d; cv.style.width = W + 'px'; cv.style.height = H + 'px'; g.setTransform(d, 0, 0, d, 0, 0);
  wires = [];
  const box = cells.map(c => { const b = c.getBoundingClientRect(), y = c.firstChild.getBoundingClientRect().bottom; return { x: b.left - R.left, y: y - R.top + 3, w: b.width, h: b.bottom - y - 3 }; });
  const cw = box[0].w / COLS, ch = box[0].h / rows; th = Math.min(ch * .9, cw * 1.5); tw = Math.min(cw * .84, th / 1.42); goal = box[0];
  T.forEach(t => { const b = box[t.a[1]]; t.x = b.x + cw * (t.c + .5); t.y = b.y + ch * t.r; });
  box.forEach(b => { for (let r = 0; r < rows; r++) wires.push([b.x, b.y + ch * r + th * .17, b.w]); });
  spr = { f: sprite(tw, th, C.shut), o: sprite(tw, th, C.open, 1), r: sprite(tw, th, C.red) }; draw(performance.now());
}
function put(s, x, y, sx, ang, k = 1) { g.save(); g.translate(x, y); if (ang) g.rotate(ang); g.scale(sx * k, k); g.drawImage(s, -tw / 2, 0, tw, th); g.restore(); }
const ease = p => 1 - Math.pow(1 - p, 3), cl = v => v < 0 ? 0 : v > 1 ? 1 : v;
function draw(now) {
  if (!W) return; g.clearRect(0, 0, W, H);
  const e = done ? (still ? 1e6 : now - t0) : -1, fade = done ? 1 - cl((e - HANG) / 300) : 1;
  if (fade > 0) { g.globalAlpha = fade; g.strokeStyle = C.wire; g.lineWidth = 1; g.beginPath(); wires.forEach(([x, y, w]) => { g.moveTo(x, y); g.lineTo(x + w, y); }); g.stroke(); g.globalAlpha = 1; }
  for (const t of T) {
    if (t === red && (done || t.open)) continue;
    let x = t.x, y = t.y, ang = t.tilt, p = t.open || (t.flip >= 0 && now >= t.flip) ? 1 : 0;
    if (t.flip >= 0 && now - t.flip < FLIP && !still) p = cl((now - t.flip) / FLIP);
    if (done) { const f = (e - HANG - t.d) / 1000; if (f > 0) { y += 1500 * f * f - t.v * f; x += t.vx * f; ang += t.w * f; if (y > H) continue; } }
    put(p < .5 ? spr.f : t.a[3] ? spr.r : spr.o, x, y, Math.max(.06, Math.abs(1 - 2 * p)), ang);
  }
  if (red && (done || red.open)) {
    const s = done ? ease(cl((e - HANG - 60) / 420)) : 0, sm = done ? Math.max(0, 1 - (e - HANG) / 1700) : Math.max(0, 1 - (now - red.flip) / 1200);
    const big = Math.min(goal.h * .84 / th, goal.w * .34 / tw), k = 1.25 + (big - 1.25) * s, p = cl((now - red.flip) / FLIP), X = goal.x + goal.w * .2, Y = goal.y + goal.h * .06;
    const ang = still ? 0 : Math.sin((now - red.flip) / 95) * .3 * sm;
    if (s > 0) { g.strokeStyle = C.ink; g.lineWidth = 1.5; g.globalAlpha = s; g.beginPath(); g.moveTo(X - 6, Y - 8); g.lineTo(X, Y + th * .17 * k); g.stroke(); g.globalAlpha = 1; }
    put(p < .5 && !still ? spr.f : spr.r, red.x + (X - red.x) * s, red.y + (Y - red.y) * s, still ? 1 : Math.max(.06, Math.abs(1 - 2 * p)), ang, k);
  }
}
function loop(now) { draw(now); if (now < until) raf = requestAnimationFrame(loop); else { raf = 0; draw(now + 1e5); } }
function run(ms) { until = Math.max(until, performance.now() + ms); if (!raf) raf = requestAnimationFrame(loop); }

const tag = $('#tag'), [who, q, pick] = tag.children, say = tag.querySelector('span'); let last = 0;
function show(t, quiet) {
  cur = t; const a = t.a, now = performance.now();
  who.textContent = `${D.models[a[1]]}의 답변`; q.textContent = `"${D.questions[a[0]]}"`; pick.textContent = a[2].length ? '추천: ' + a[2].join(', ') : '이름을 꼽아 추천하지는 않았어요';
  say.textContent = a[3] ? `"${a[3]}…"` : '리콜 이야기는 없어요';
  tag.className = 'tag' + (a[3] ? ' red' : ''); if (!quiet && (a[3] || now - last > 160)) { last = now; void tag.offsetWidth; tag.classList.add(a[3] ? 'swing' : 'flip'); }
}
function open(t) {
  if (done) return; if (!t.open) { t.open = 1; t.flip = performance.now(); run(t === red ? 1300 : FLIP + 40); }
  if (t !== cur) show(t); if (t.a[3]) $('#sub').textContent = '찾았어요! 리콜을 말한 답변이에요. 더 있는지 모두 뒤집어 보세요.';
}
/* 누르기와 쓸기: 손가락에서 가장 가까운 답변 */
function near(e) { const R = hero.getBoundingClientRect(), x = e.clientX - R.left, y = e.clientY - R.top; let m = 1e9, b = null; for (const t of T) { const v = (t.x - x) ** 2 + (t.y + th / 2 - y) ** 2; if (v < m) { m = v; b = t; } } return m < th * th * 1.2 ? b : null; }
let down = 0; wall.onpointerdown = () => { down = 1; }; addEventListener('pointerup', () => down = 0); addEventListener('pointercancel', () => down = 0);
wall.onclick = e => { const t = near(e); if (t) open(t); };
wall.onpointermove = e => { if (!down) return; const all = e.getCoalescedEvents?.() || []; (all.length ? all : [e]).forEach(v => { const t = near(v); if (t && !t.open) open(t); }); };

const H1 = $('#h').textContent, SUB = $('#sub').textContent, ALL = $('#all').textContent, NEXT = $('#next').textContent;
const names = cells.map(c => c.firstChild.textContent), big = cells.map(c => c.lastChild);
function reset() {
  done = 0; until = 0; T.forEach(t => { t.open = 0; t.flip = -1; }); hero.classList.remove('done'); cells[0].classList.remove('hit');
  cells.forEach((c, i) => { c.firstChild.textContent = names[i]; }); $('#h').textContent = H1; $('#sub').textContent = SUB; $('#all').textContent = ALL; $('#next').textContent = NEXT; first(); draw(performance.now());
}
const smooth = id => $(id).scrollIntoView({ behavior: still ? 'auto' : 'smooth' });
document.addEventListener('click', e => { const a = e.target.closest('a[href="#rank"],a[href="#check"]'); if (a) { e.preventDefault(); smooth(a.getAttribute('href')); } });
$('#next').onclick = () => { if (done) return reset(); const rest = T.filter(t => !t.open); if (rest.length) open(rest[Math.floor(Math.random() * rest.length)]); };
$('#all').onclick = () => {
  if (done) { smooth('#check'); $('#model').focus({ preventScroll: true }); return; }
  t0 = performance.now(); const far = Math.hypot(W, wall.offsetHeight);
  T.forEach((t, i) => { if (!t.open) t.flip = t0 + (HANG - FLIP - 40) * Math.hypot(t.x, t.y - T[0].y) / far; t.d = (i * 37 % 100) * 2.6; t.v = 120 + i * 53 % 160; t.vx = (i * 71 % 100 - 50) * 1.6; t.w = (i * 29 % 100 - 50) / 14; });
  if (red) red.flip = red.open ? t0 - 1e4 : t0 + HANG - FLIP;
  done = 1; run(2600);
  const end = () => {
    if (!done) return; T.forEach(t => t.open = 1); hero.classList.add('done'); if (red) { cells[0].classList.add('hit'); show(red); }
    cells[0].firstChild.textContent = '리콜을 말한 답변'; big[0].textContent = SAID + '개'; cells[1].firstChild.textContent = '말하지 않은 답변'; big[1].textContent = N - SAID + '개';
    $('#h').textContent = hero.dataset.won; $('#sub').textContent = '추천만 듣고 사면 리콜을 놓칠 수 있어요. 살 물건은 직접 확인해 보세요.'; $('#all').textContent = '살 물건의 리콜 기록 찾기'; $('#next').textContent = '처음부터 다시 보기';
  };
  if (still) { end(); draw(t0); } else setTimeout(end, HANG + 240);
};
function first() { const t = T.find(t => !t.a[3] && t.a[1] === Math.min(2, D.models.length - 1) && t.a[2].length > 2) || T[0]; t.open = 1; t.flip = -1; show(t, 1); }
first(); layout();
new ResizeObserver(() => { if (hero.offsetWidth && (Math.abs(hero.offsetWidth - W) > .5 || Math.abs(hero.offsetHeight - H) > .5)) layout(); }).observe(hero);
document.fonts.ready.then(layout);
