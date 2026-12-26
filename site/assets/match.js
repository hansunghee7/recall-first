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
  const ask = '제품 뒷면이나 바닥 스티커(모델명, 제조 시기, 인증번호)가 보이게 사진 한 장 부탁드려요.';
  if (!row) return `안녕하세요, 사기 전에 여쭤볼 게 있어요. ${query ? query + ' 제품이 ' : ''}리콜된 적이 있는지 확인하고 싶어요. ${ask}`;
  const model = row[F.model].length > 24 ? query.toUpperCase() : row[F.model];
  return `안녕하세요, 사기 전에 여쭤볼 게 있어요. ${model} 모델이 ${row[F.date].replaceAll('-', '.')}에 리콜된 기록이 있어요. ${ask} 리콜로 교환이나 수리, 환불을 받으셨는지도 알려 주세요.`;
}

/* 리콜 자료에 없는 자동차 이름. 고장으로 보이지 않게 어디서 찾는지 알려 준다 */
const CAR = /^(제네시스|GENESIS|GV[678]0|G[789]0|아반떼|쏘나타|소나타|그랜저|투싼|싼타페|산타페|팰리세이드|코나|캐스퍼|스타리아|아이오닉[0-9]*|넥쏘|K[3589]|모닝|레이|셀토스|스포티지|쏘렌토|카니발|니로|EV[3-9]|봉고|티볼리|토레스|렉스턴|코란도|[QS]M[3-6]|XM3|말리부|트랙스|스파크|현대차|현대자동차|기아|기아차|테슬라|TESLA|모델[SXY3]|벤츠|BMW|아우디|폭스바겐|볼보|렉서스|토요타|도요타|혼다|포르쉐|미니쿠퍼|지프|자동차|승용차|중고차|전기차)/;
export const isCar = q => CAR.test(norm(q));

/* 모델명 대신 품목 이름을 넣은 경우 그 품목의 자리를 돌려준다 */
const SAME = { 전기장판: 'electric-blanket', 전기매트: 'electric-blanket', 전기담요: 'electric-blanket', 완구: 'toy', 배터리: 'power-bank', 안마기: 'massager', 마사지건: 'massager', 전기포트: 'kitchen', 램프: 'lamp', 온풍기: 'heater' };
export const topicOf = (topics, q) => {
  const w = norm(q);
  return topics.findIndex(([key, name]) => SAME[w] === key || name.split('·').some(x => norm(x) === w));
};
