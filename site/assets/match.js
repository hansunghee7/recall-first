// 모델명·바코드·제품 이름을 리콜 기록과 맞춘다. 화면과 시험이 같은 코드를 쓴다.
export const norm = s => (s || '').toUpperCase().replace(/[^0-9A-Z가-힣]/g, '');
const F = { uid: 0, product: 1, model: 2, company: 3, kind: 4, barcode: 5, date: 6, topic: 7 };

export function tokens(model) {
  const parts = [model, ...model.split(/[,/;()\n]|\s:\s/), ...model.split(/[\s,/;():]+/)];
  return new Set(parts.map(norm).filter(t => t.length >= 2));
}

export function search(rows, query) {
  const q = norm(query);
  const out = { exact: [], near: [], name: [] };
  if (q.length < 2) return out;
  const code = /[0-9]/.test(q) || /^[A-Z]+$/.test(q);
  for (const r of rows) {
    const t = tokens(r[F.model]);
    if (t.has(q) || (q.length >= 8 && norm(r[F.barcode]) === q)) out.exact.push(r);
    else if (code && q.length >= 4 && [...t].some(x => x.length >= 4 && (x.startsWith(q) || q.startsWith(x)))) out.near.push(r);
    else if (norm(r[F.product]).includes(q) || norm(r[F.company]).includes(q)) out.name.push(r);
  }
  return out;
}

export function sellerNote(query, row) {
  const ask = '제품 뒷면이나 바닥에 붙은 표(모델명, 제조 시기, 인증번호)가 보이게 사진 한 장 부탁드려요.';
  if (!row) return `안녕하세요, 사기 전에 여쭤볼 게 있어요. ${query ? query + ' 제품이 ' : ''}리콜된 적이 있는지 확인하고 싶어요. ${ask}`;
  const model = row[F.model].length > 24 ? query.toUpperCase() : row[F.model];
  return `안녕하세요, 사기 전에 여쭤볼 게 있어요. ${model} 모델이 ${row[F.date].replaceAll('-', '.')}에 리콜된 기록이 있어요. ${ask} 리콜로 교환이나 수리, 환불을 받으셨는지도 알려 주세요.`;
}
