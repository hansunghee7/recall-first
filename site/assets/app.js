// 모델명 찾기와 결과 화면. 모든 화면이 같은 입력칸과 같은 결과 화면을 쓴다.
import { search, sellerNote, norm } from './match.js';
const $ = s => document.querySelector(s);
const page = $('#page'), out = $('#result'), form = $('#plate');
const root = document.documentElement.dataset.root;
const OFFICIAL = 'https://www.safetykorea.kr/recall/ajax/recallBoard?recallUid=';
const KIND = { '명령에따른리콜': '정부가 명령한 리콜', '권고에따른리콜': '정부가 권고한 리콜', '자발적리콜': '업체가 스스로 한 리콜' };
const day = d => d.replaceAll('-', '.');
let data, pageTitle = document.title;

const el = (tag, attrs = {}, ...kids) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) k.startsWith('on') ? n.addEventListener(k.slice(2), v) : n.setAttribute(k, v);
  n.append(...kids.filter(k => k != null));
  return n;
};
const away = (href, text, cls = '') => el('a', { href, target: '_blank', rel: 'noopener', class: cls }, text + ' ', el('span', { 'aria-hidden': 'true' }, '↗'), el('span', { class: 'sr' }, '(새 창)'));

async function load() {
  if (data) return data;
  const r = await fetch(root + 'assets/recalls.json');
  if (!r.ok) throw new Error(r.status);
  return (data = await r.json());
}

const record = r => el('li', {},
  el('p', { class: 'nm' }, r[2] || '모델명이 적혀 있지 않아요'),
  el('p', {}, `${r[1]}, ${r[3]}`),
  el('p', { class: 'dim' }, `${day(r[6])} 발표, ${KIND[r[4]] || r[4]}`),
  away(OFFICIAL + r[0], '대상 제조 시기와 환불 방법 보기', 'text'));

function group(title, rows) {
  if (!rows.length) return null;
  const list = el('ul', { class: 'list' }, ...rows.slice(0, 5).map(record));
  const rest = rows.slice(5);
  const more = rest.length ? el('button', { type: 'button', class: 'text', onclick: e => { list.append(...rest.map(record)); e.target.remove(); list.children[5].querySelector('a').focus(); } }, `리콜 기록 ${rest.length}건 더 보기`) : null;
  return el('section', {}, el('h2', {}, title), list, more);
}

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
  return el('section', { class: 'box' }, el('h2', {}, '판매자에게 이렇게 물어보세요'), el('p', { class: 'dim' }, '보내기 전에 고쳐 쓸 수 있어요.'), box, btn);
}
const COPY = '판매자에게 보낼 말 복사하기';

/* 같은 품목에서 AI가 리콜을 말했는지 이어서 보여 준다 */
function aiNext(rows) {
  const t = rows.length && data.topics[rows[0][7]];
  if (!t || !t[2]) return null;
  const flat = form?.dataset.flat || (/index\.html$/.test($('.logo').getAttribute('href')) ? 'index.html' : '');
  return el('section', {}, el('h2', {}, `AI는 ${t[1]} 리콜을 말해 줬을까요?`),
    el('p', {}, t[3] ? `추천 답변 ${t[2]}개 중 ${t[3]}개만 리콜을 말했어요.` : `추천 답변 ${t[2]}개 중 리콜을 말한 답변은 없었어요.`),
    el('a', { class: 'text', href: `${root}p/${t[0]}/${flat}` }, `AI가 추천한 ${t[1]} 보기`));
}

function again(q) {
  const input = el('input', { id: 'again', value: q, autocomplete: 'off', autocapitalize: 'characters', spellcheck: 'false', enterkeyhint: 'search', 'aria-describedby': 'err2' });
  const err = el('p', { class: 'err', id: 'err2', role: 'alert' });
  const f = el('form', { class: 'again', role: 'search' }, el('label', { for: 'again' }, '다른 모델명으로 찾기'), input, el('button', { class: 'btn line' }, '찾기'), err);
  wire(f, input, err);
  return f;
}

const back = () => el('button', { type: 'button', class: 'text', onclick: () => history.state?.q != null ? history.back() : show(null) }, '이전 화면으로 돌아가기');

function verdict(q, m) {
  if (m.exact.length) return ['bad', `리콜 기록 ${m.exact.length}건`, `${q}, 제조 시기부터 확인하세요`, '리콜된 적이 있는 모델이에요. 만든 시기에 따라 대상이 아닐 수 있으니, 아래 기록에서 대상 시기를 보고 명판과 맞춰 보세요.'];
  if (m.near.length) return ['', '비슷한 모델의 기록 있음', `${q}, 끝자리까지 같은지 확인하세요`, '모델명 앞부분이 같은 리콜 기록을 찾았어요. 명판의 모델명과 끝자리까지 맞춰 보세요.'];
  if (m.name.length) return ['', `이름이 같은 기록 ${m.name.length}건`, `"${q}" 기록이 여러 모델에 있어요`.replace('여러 모델에 ', m.name.length > 1 ? '여러 모델에 ' : ''), '살 물건도 대상인지 알려면 모델명이 필요해요. 판매자에게 명판 사진을 부탁해 보세요.'];
  return ['', '찾은 기록 없음', `${q}, 국내 리콜 기록을 찾지 못했어요`, '기록이 없다고 안전하다는 뜻은 아니에요. 모델명을 끝자리까지 맞게 넣었는지 보고, 판매자에게 명판 사진을 받아 확인하세요.'];
}

function open(...kids) {
  page.hidden = true; out.hidden = false;
  out.replaceChildren(...kids.filter(Boolean));
  scrollTo(0, 0); out.focus({ preventScroll: true });
}

async function run(q) {
  if (q === '') { // 모델명을 모를 때
    document.title = '모델명 물어보기 | 명판 먼저';
    return open(back(), el('h1', {}, '판매자에게 모델명부터 물어보세요'), el('p', { class: 'sub' }, '모델명을 알면 리콜 기록을 정확하게 찾을 수 있어요. 아래 글을 채팅으로 보내고, 답을 받으면 다시 찾아보세요.'),
      el('div', { class: 'cols' }, el('div', {}, note('')), el('div', {}, again(''))));
  }
  document.title = `${q} 리콜 확인 | 명판 먼저`;
  if (!data) {
    open(back(), el('div', { class: 'wait', role: 'status' }, el('p', {}, `${q} 리콜 기록을 찾고 있어요.`), el('i'), el('i'), el('i')));
    try { await load(); } catch {
      return open(back(), el('h1', {}, '리콜 기록을 불러오지 못했어요'), el('p', { class: 'sub' }, `인터넷 연결을 확인하고 다시 찾아보세요. 넣으신 모델명(${q})은 그대로 있어요.`),
        el('div', { class: 'cols' }, el('div', {}, el('button', { type: 'button', class: 'btn', onclick: () => run(q) }, '리콜 기록 다시 찾기'), away('https://www.safetykorea.kr/recall/recallBoard', '정부 사이트에서 직접 찾기', 'text'))));
    }
  }
  const m = search(data.rows, q), [bad, stamp, title, body] = verdict(q, m);
  const all = [...m.exact, ...m.near, ...m.name];
  open(back(), el('p', {}, el('span', { class: 'verdict ' + bad }, stamp)), el('h1', {}, title), el('p', { class: 'sub' }, body),
    el('div', { class: 'cols' },
      el('div', {}, note(q, m.exact[0]), again(q)),
      el('div', {}, ...[group('모델명이 같은 리콜 기록', m.exact), group('앞부분이 같은 모델의 기록', m.near), group('이름이 같은 기록', m.name), aiNext(all),
        el('p', { class: 'dim' }, `국가기술표준원의 국내 리콜 기록 ${data.rows.length.toLocaleString()}건에서 찾았어요. ${day(data.fetched)}에 읽어 온 기록이에요.`)].filter(Boolean))));
}

function show(q) {
  if (q != null) return run(q);
  out.hidden = true; out.replaceChildren(); page.hidden = false; document.title = pageTitle;
  dispatchEvent(new Event('resize'));
}

/* 품목을 고르면 그 순위만 보인다 */
$('#chips')?.addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  $('#chips').querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b));
  document.querySelectorAll('.panel').forEach((p, i) => { p.hidden = i !== +b.dataset.i; });
});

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
if (form) { wire(form, $('#model'), $('#err')); $('#ask').addEventListener('click', () => go('')); }
const fromUrl = () => { const h = location.hash; return h === '#ask' ? '' : h.startsWith('#q=') ? new URLSearchParams(h.slice(1)).get('q') : null; };
addEventListener('popstate', () => { const q = fromUrl(), was = page.hidden; if (q != null || was) show(q); if (q == null && was) scrollTo(0, from); });
if (fromUrl() != null) show(fromUrl());
