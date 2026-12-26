// 모델명 찾기와 결과 화면. 모든 화면이 같은 찾기 칸과 같은 결과 화면을 쓴다.
import { search, sellerNote, norm, isCar, topicOf } from './match.js';
const $ = s => document.querySelector(s);
const page = $('#page'), out = $('#result'), form = $('#plate');
const root = document.documentElement.dataset.root;
const flat = /index\.html$/.test($('.logo').getAttribute('href')) ? 'index.html' : '';
const APP = $('.logo').textContent.trim();
const OFFICIAL = 'https://www.safetykorea.kr/recall/ajax/recallBoard?recallUid=';
const KIND = { '명령에따른리콜': '정부가 명령한 리콜', '권고에따른리콜': '정부가 권고한 리콜', '자발적리콜': '업체가 스스로 한 리콜' };
const day = d => d.replaceAll('-', '.');
const homeTab = $('.tabs [aria-current]');
let data, pageTitle = document.title;

const el = (tag, attrs = {}, ...kids) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) k.startsWith('on') ? n.addEventListener(k.slice(2), v) : n.setAttribute(k, v);
  n.append(...kids.filter(k => k != null));
  return n;
};
const card = (cls, ...kids) => el('section', { class: 'card ' + cls }, ...kids);
const away = (href, text, cls = 'text') => el('a', { href, target: '_blank', rel: 'noopener', class: cls }, text + ' ', el('span', { 'aria-hidden': 'true' }, '↗'), el('span', { class: 'sr' }, '(새 창)'));

async function load() {
  if (data) return data;
  const r = await fetch(root + 'assets/recalls.json');
  if (!r.ok) throw new Error(r.status);
  return (data = await r.json());
}

/* 마지막에 찾은 모델명은 이 창에만 남긴다 */
const last = {
  get() { try { return sessionStorage.getItem('last'); } catch { return last.v ?? null; } },
  set(q) { last.v = q; try { sessionStorage.setItem('last', q); } catch { /* 저장을 못 해도 찾기는 된다 */ } },
};

const record = r => el('li', {},
  el('p', { class: 'nm' }, r[2] || '모델명이 적혀 있지 않아요'),
  el('p', {}, `${r[1]}, ${r[3]}`),
  el('p', { class: 'dim' }, `${day(r[6])} 발표, ${KIND[r[4]] || r[4]}`),
  away(OFFICIAL + r[0], '대상 제조 시기와 조치 보기'));

function group(title, rows) {
  if (!rows.length) return null;
  const list = el('ul', { class: 'list' }, ...rows.slice(0, 5).map(record));
  const rest = rows.slice(5);
  const more = rest.length ? el('button', { type: 'button', class: 'text', onclick: e => { list.append(...rest.map(record)); e.target.remove(); list.children[5].querySelector('a').focus(); } }, `리콜 기록 ${rest.length}건 더 보기`) : null;
  return card('', el('h2', {}, title), list, more);
}

/* 모델명이 똑같은 기록 한 건을 크게 보여 준다 */
function found(q, rows) {
  const r = rows[0];
  const line = (k, v, red) => [el('dt', {}, k), el('dd', red ? { class: 'red' } : {}, v)];
  return card('bad', el('div', { class: 'head' }, el('span', { class: 'mark' }, `리콜 기록 ${rows.length}건`), el('span', { class: 'dim' }, `${day(r[6])} 발표`)),
    el('h1', {}, r[1]),
    el('dl', {}, ...line('모델명', r[2].length > 40 ? `${q.toUpperCase()} 외 여러 모델` : r[2] || q), ...line('제조·수입', r[3]), ...line('조치 유형', KIND[r[4]] || r[4], true), ...line('출처', '국가기술표준원')),
    away(OFFICIAL + r[0], '대상 제조 시기와 조치 보기'));
}

const steps = (title, ...items) => card('dots', el('h2', {}, title), el('ol', { class: 'steps' }, ...items.map(t => el('li', {}, t))));

const COPY = '판매자에게 보낼 말 복사하기';
function note(q, row) {
  const box = el('textarea', { rows: 6, 'aria-label': '판매자에게 보낼 말' });
  box.value = sellerNote(q, row);
  const btn = el('button', {
    type: 'button', class: 'btn', onclick: async () => {
      try { await navigator.clipboard.writeText(box.value); } catch { box.select(); document.execCommand('copy'); }
      btn.textContent = '복사했어요. 채팅창에 붙여 넣으세요'; btn.classList.add('ok');
      setTimeout(() => { btn.textContent = COPY; btn.classList.remove('ok'); }, 4000);
    }
  }, COPY);
  return card('', el('h2', {}, '판매자에게 이렇게 물어보세요'), el('p', { class: 'dim' }, '보내기 전에 고쳐 쓸 수 있어요.'), box, btn);
}

/* 같은 품목에서 AI가 리콜을 말했는지 이어서 보여 준다 */
function aiNext(rows) {
  const t = rows.length && data.topics[rows[0][7]];
  if (!t || !t[2]) return null;
  return card('', el('h2', {}, `AI는 ${t[1]} 리콜을 말해 줬을까요?`),
    el('p', {}, t[3] ? `추천 답변 ${t[2]}개 중 ${t[3]}개${t[3] * 2 < t[2] ? '만' : '가'} 리콜을 말했어요.` : `추천 답변 ${t[2]}개 중 리콜을 말한 답변은 없었어요.`),
    el('a', { class: 'text', href: `${root}p/${t[0]}/${flat}` }, `AI가 추천한 ${t[1]} 보기`));
}

function byTopic() {
  const count = {}; data.rows.forEach(r => { count[r[7]] = (count[r[7]] || 0) + 1; });
  const pick = ['stroller', 'toy', 'lamp', 'charger'].map(k => data.topics.findIndex(t => t[0] === k));
  return card('', el('h2', {}, '모델명 대신 품목으로 먼저 보기'), el('p', { class: 'dim' }, `국내 리콜 기록 ${data.rows.length.toLocaleString()}건을 품목별로 모았어요.`),
    el('div', { class: 'four' }, ...pick.map(i => el('a', { href: `${root}p/${data.topics[i][0]}/${flat}` }, el('b', {}, data.topics[i][1]), `${(count[i] || 0).toLocaleString()}건`))),
    el('a', { class: 'text', href: `${root}p/${flat}` }, '품목 모두 보기'));
}

/* 처음 써 보는 사람이 바로 결과를 볼 수 있게 기록이 있는 모델을 보여 준다 */
const tries = () => card('', el('h2', {}, '기록이 있는 모델로 먼저 해 보세요'), el('p', { class: 'dim' }, '누르면 실제 리콜 기록이 나와요.'),
  el('div', { class: 'tries' }, ...[...document.querySelectorAll('#tries button')].map(b => el('button', { type: 'button', onclick: () => go(b.dataset.q) }, ...[...b.childNodes].map(n => n.cloneNode(true))))));

function again(q, main) {
  const input = el('input', { id: 'again', value: q, placeholder: '예: ZP4620', autocomplete: 'off', autocapitalize: 'characters', spellcheck: 'false', enterkeyhint: 'search', 'aria-label': '모델명', 'aria-describedby': 'err2' });
  const err = el('p', { class: 'err', id: 'err2', role: 'alert' });
  const f = el('form', { class: 'again', role: 'search' }, input, el('button', { class: main ? 'btn' : 'btn line' }, main ? '찾아보기' : '다시 찾기'), err);
  wire(f, input, err);
  return f;
}

function tab(name) {
  document.querySelectorAll('.tabs a').forEach(a => (name ? a.dataset.tab === name : a === homeTab) ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
}

function open(title, top, left = [], right = []) {
  document.title = `${title} | ${APP}`;
  page.hidden = true; out.hidden = false; tab('result');
  out.replaceChildren(...top, el('div', { class: 'cols' }, el('div', {}, ...left.filter(Boolean)), el('div', {}, ...right.filter(Boolean))));
  scrollTo(0, 0); out.focus({ preventScroll: true });
}

const HOWTO = ['모델명을 모르겠다면 이렇게 해 보세요', '판매자에게 뒷면이나 바닥 스티커 사진을 부탁해요', '상자 옆면이나 구매 영수증의 영문과 숫자를 봐요', '앞 네 글자만 넣어 한 번 더 찾아봐요'];

async function run(q) {
  if (q === '#none') return open('찾은 결과', [], [card('dots', el('h1', {}, '아직 찾아본 모델이 없어요'), el('p', { class: 'dim' }, '제품 뒷면이나 바닥 스티커에 적힌 모델명을 넣어 주세요.'), again('', true))], [steps(...HOWTO)]);
  if (q === '') return open('모델명 물어보기', [], [card('dots', el('h1', {}, '판매자에게 모델명부터 물어보세요'), el('p', {}, '모델명을 알면 리콜 기록을 정확하게 찾을 수 있어요. 아래 글을 채팅으로 보내고, 답을 받으면 다시 찾아보세요.')), note('')], [steps(...HOWTO), again('')]);
  last.set(q);
  if (!data) {
    open(`${q} 리콜 확인`, [again(q)], [card('wait', el('p', { role: 'status' }, `${q} 리콜 기록을 찾고 있어요.`), el('i'), el('i'), el('i'))]);
    try { await load(); } catch {
      return open(`${q} 리콜 확인`, [again(q)], [card('dots', el('h1', {}, '리콜 기록을 불러오지 못했어요'), el('p', {}, '인터넷 연결을 확인하고 다시 찾아보세요. 넣으신 모델명은 그대로 있어요.'),
        el('button', { type: 'button', class: 'btn', onclick: () => run(q) }, '리콜 기록 다시 찾기'), away('https://www.safetykorea.kr/recall/recallBoard', '정부 사이트에서 직접 찾기'))]);
    }
  }
  const m = search(data.rows, q), hit = m.exact[0];
  const from = el('p', { class: 'dim' }, `국내 리콜 기록 ${data.rows.length.toLocaleString()}건에서 찾았어요. ${day(data.fetched)}에 읽어 온 기록이에요.`);
  const top = [again(q)], title = `${q} 리콜 확인`;
  const lead = (mark, h, ...p) => card('dots', el('span', { class: 'mark plain' }, mark), el('h1', {}, h), ...p.map(t => el('p', {}, t)));
  const scope = '리콜있나에는 전기용품, 생활용품, 어린이용품의 리콜 기록만 있어요.';
  const ti = topicOf(data.topics, q);
  if (ti >= 0) {
    const [key, name] = data.topics[ti], n = data.rows.filter(r => r[7] === ti).length;
    return open(title, top, [card('dots', el('span', { class: 'mark plain' }, '품목 이름으로 찾음'), el('h1', {}, `${name} 리콜 기록은 ${n.toLocaleString()}건이에요`), el('p', {}, 'AI가 추천한 이름과 최근 리콜된 모델을 한 화면에 모아 두었어요.'), el('a', { class: 'btn gap', href: `${root}p/${key}/${flat}` }, `${name} 추천과 리콜 보기`)), steps('살 물건이 정해졌다면 모델명으로 찾아보세요', ...HOWTO.slice(1))], [tries(), from]);
  }
  if (!hit && isCar(q)) return open(title, top, [card('dots', el('span', { class: 'mark plain' }, '자동차 리콜은 여기에 없음'), el('h1', {}, '자동차 리콜은 자동차리콜센터에서 찾아요'), el('p', {}, scope), away('https://www.car.go.kr/', '자동차리콜센터 열기')), group('이름이 같은 다른 제품의 기록', m.name)], [tries(), byTopic(), from]);
  if (hit) return open(title, top, [found(q, m.exact), el('p', { class: 'tip' }, '특정 모델과 제조 시기의 기록이고, 브랜드 전체를 평가한 것이 아니에요.'), group('모델명이 같은 다른 기록', m.exact.slice(1))],
    [steps('거래 전에 이렇게 확인해 보세요', `스티커의 모델명이 끝자리까지 ${q.toUpperCase()}인지 봐요`, '제조 시기가 보이게 사진을 받아요', '리콜 조치를 받았는지 판매자에게 물어봐요'), note(q, hit), group('앞부분이 같은 모델의 기록', m.near), aiNext(m.exact), from]);
  if (m.near.length) return open(title, top, [lead('비슷한 모델의 기록 있음', '끝자리까지 같은지 확인하세요', `넣으신 '${q}' 모델과 앞부분이 같은 리콜 기록을 ${m.near.length}건 찾았어요. 스티커의 모델명과 끝자리까지 맞춰 보세요.`), group('앞부분이 같은 모델의 기록', m.near)], [note(q), aiNext(m.near), from]);
  if (m.name.length) return open(title, top, [lead(`이름이 같은 기록 ${m.name.length}건`, '살 물건의 모델명도 확인하세요', `'${q}' 이름이 적힌 리콜 기록이에요. 살 물건도 대상인지 알려면 모델명이 필요해요.`), group('이름이 같은 기록', m.name)], [note(q), aiNext(m.name), from]);
  return open(title, top, [lead('일치하는 기록 없음', '기록이 없다고 안전하다는 뜻은 아니에요', `'${q}' 모델의 리콜 기록을 찾지 못했어요. 글자나 숫자가 하나라도 다르면 못 찾을 수 있어요.`, scope), tries()], [note(q), steps(...HOWTO), byTopic(), from]);
}

function show(q) {
  if (q != null) return run(q);
  out.hidden = true; out.replaceChildren(); page.hidden = false; document.title = pageTitle; tab();
}

/* 품목을 고르면 그 품목만 보인다 */
$('#chips')?.addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  $('#chips').querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b));
  document.querySelectorAll('.panel').forEach((p, i) => { p.hidden = i !== +b.dataset.i; });
});
const now = $('.chips [aria-current]');
if (now) now.parentNode.scrollLeft = now.offsetLeft - now.parentNode.offsetLeft - 20;

// 모델명은 주소의 # 뒤에만 둔다. 브라우저가 이 부분을 서버로 보내지 않는다.
let from = 0;
function go(q) {
  if (!page.hidden) from = scrollY;
  try { history[page.hidden ? 'replaceState' : 'pushState']({ q }, '', q ? `#q=${encodeURIComponent(q)}` : '#ask'); } catch { /* 주소를 못 바꾸는 곳에서도 결과는 보인다 */ }
  show(q);
}
function wire(f, input, err) {
  f.addEventListener('submit', e => {
    e.preventDefault();
    const q = input.value.trim();
    if (norm(q).length < 2) { err.textContent = '모델명이 너무 짧아요. ZP4620처럼 두 글자 이상 넣어 주세요.'; input.setAttribute('aria-invalid', 'true'); input.focus(); return; }
    go(q);
  });
  input.addEventListener('input', () => { err.textContent = ''; input.removeAttribute('aria-invalid'); });
}
if (form) { document.querySelectorAll('#tries button').forEach(b => b.addEventListener('click', () => go(b.dataset.q))); wire(form, $('#model'), $('#err')); $('#ask').addEventListener('click', () => go('')); }
const fromUrl = () => { const h = location.hash; return h === '#ask' ? '' : h === '#last' ? last.get() || '#none' : h.startsWith('#q=') ? new URLSearchParams(h.slice(1)).get('q') : null; };
function sync() {
  const q = fromUrl(), was = page.hidden;
  if (q != null || was) show(q);
  if (location.hash === '#find' && form) { form.scrollIntoView({ block: 'center' }); $('#model').focus({ preventScroll: true }); } else if (q == null && was) scrollTo(0, from);
}
addEventListener('popstate', sync);
/* 결과를 보는 중에 홈이나 찾은 결과를 다시 누르면 새로 읽지 않고 바꾼다 */
document.querySelectorAll('.tabs [data-tab=home], .tabs [data-tab=result], .logo').forEach(a => a.addEventListener('click', e => {
  if (!form || e.metaKey || e.ctrlKey) return;
  e.preventDefault();
  const home = a.dataset.tab !== 'result';
  try { history.pushState({}, '', home ? location.pathname : '#last'); } catch { /* 위와 같다 */ }
  show(home ? null : last.get() || '#none'); scrollTo(0, 0);
}));
if (location.hash) sync();
