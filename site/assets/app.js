import { search, sellerNote, norm } from './match.js';
const $ = s => document.querySelector(s);
const form = $('#plate'), input = $('#model'), out = $('#result');
const root = document.documentElement.dataset.root;
const OFFICIAL = 'https://www.safetykorea.kr/recall/ajax/recallBoard?recallUid=';
let data;

const el = (tag, attrs = {}, ...kids) => {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) k.startsWith('on') ? n.addEventListener(k.slice(2), v) : n.setAttribute(k, v);
  n.append(...kids.filter(k => k != null));
  return n;
};

async function load() {
  if (data) return data;
  const r = await fetch(root + 'assets/recalls.json');
  if (!r.ok) throw new Error(r.status);
  return (data = await r.json());
}

function record(r) {
  const topic = data.topics[r[7]];
  return el('li', { class: 'record' },
    el('p', { class: 'record-model' }, r[2] || '모델명 없음'),
    el('p', {}, `${r[1]}, ${r[3]}`),
    el('p', { class: 'dim' }, `${r[6]} 공표, ${r[4]}`),
    el('p', { class: 'links' },
      el('a', { href: OFFICIAL + r[0], target: '_blank', rel: 'noopener' }, '대상 제조 시기와 환불 연락처 보기'),
      topic ? el('a', { href: `${root}p/${topic[0]}/` }, `AI는 ${topic[1]} 리콜을 말해 줬을까`) : null));
}

function group(title, rows, shown) {
  if (!rows.length) return null;
  const list = el('ul', { class: 'records' }, ...rows.slice(0, shown).map(record));
  const more = rows.length > shown
    ? el('button', { type: 'button', class: 'quiet', onclick: e => { list.append(...rows.slice(shown).map(record)); e.target.remove(); } }, `나머지 ${rows.length - shown}건 보기`)
    : null;
  return el('section', {}, el('h3', {}, title), list, more);
}

function note(q, row) {
  const box = el('textarea', { rows: 7, 'aria-label': '판매자에게 보낼 말' });
  box.value = sellerNote(q, row);
  const btn = el('button', {
    type: 'button', class: 'main', onclick: async () => {
      try { await navigator.clipboard.writeText(box.value); } catch { box.select(); document.execCommand('copy'); }
      btn.textContent = '복사했어요. 채팅창에 붙여넣으세요';
    }
  }, '판매자에게 보낼 말 복사');
  return el('section', { class: 'note' }, el('h3', {}, '사기 전에 이렇게 물어보세요'), box, btn);
}

async function run(q) {
  out.hidden = false;
  if (norm(q).length < 2) { out.replaceChildren(el('p', {}, '모델명을 두 글자 이상 넣어 주세요.')); return; }
  out.replaceChildren(el('p', { role: 'status' }, '리콜 기록을 찾는 중입니다.'));
  try { await load(); } catch {
    out.replaceChildren(el('h2', {}, '리콜 기록을 불러오지 못했어요'),
      el('button', { type: 'button', class: 'main', onclick: () => run(q) }, '다시 시도'),
      el('p', {}, el('a', { href: 'https://www.safetykorea.kr/recall/recallBoard' }, '정부 리콜 검색에서 직접 찾기')));
    return;
  }
  const m = search(data.rows, q);
  const head = m.exact.length
    ? [el('p', { class: 'stamp hit' }, `리콜 기록 ${m.exact.length}건`), el('h2', {}, `${q}, 거래를 멈추고 먼저 확인하세요`),
       el('p', {}, '같은 모델이라도 제조 시기에 따라 대상이 아닐 수 있어요. 정부 원문에서 대상 시기를 보고 명판과 맞춰 보세요.')]
    : m.near.length
      ? [el('p', { class: 'stamp' }, '비슷한 모델 있음'), el('h2', {}, `${q}, 앞부분이 같은 리콜 모델이 있어요`), el('p', {}, '명판의 모델명을 끝자리까지 맞춰 보세요.')]
      : m.name.length
        ? [el('p', { class: 'stamp' }, `이름으로 ${m.name.length}건`), el('h2', {}, `"${q}"가 들어간 리콜 기록이에요`), el('p', {}, '내 물건인지 가리려면 명판의 모델명이 필요해요.')]
        : [el('p', { class: 'stamp' }, '기록 없음'), el('h2', {}, `${q}, 찾은 국내 리콜 기록이 없어요`),
           el('p', {}, '기록이 없다고 안전하다는 뜻은 아닙니다. 모델명을 끝자리까지 다시 보고, 명판 사진으로 인증번호가 있는지도 확인하세요.')];
  out.replaceChildren(...[...head,
    note(q, m.exact[0]),
    group('모델명이 같은 기록', m.exact, 5), group('모델명 앞부분이 같은 기록', m.near, 5), group('이름이 같은 기록', m.name, 5),
    el('p', { class: 'dim' }, `국가기술표준원 국내 리콜 ${data.rows.length.toLocaleString()}건, ${data.fetched} 수집`)].filter(Boolean));
  out.scrollIntoView({ block: 'start', behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' });
}

// 모델명은 주소의 # 뒤에만 둔다. 브라우저가 이 부분을 서버로 보내지 않는다.
form.addEventListener('submit', e => {
  e.preventDefault();
  const q = input.value.trim(), hash = `#q=${encodeURIComponent(q)}`;
  if (location.pathname.includes('/p/')) location.href = `${root}${hash}`;
  else if (location.hash === hash) run(q);
  else location.hash = hash;
});
const fromUrl = () => {
  const q = new URLSearchParams(location.hash.slice(1)).get('q');
  input.value = q || '';
  if (q !== null) run(q); else { out.hidden = true; out.replaceChildren(); }
};
if (out) { addEventListener('hashchange', fromUrl); fromUrl(); }
