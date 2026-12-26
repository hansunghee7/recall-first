import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { search, sellerNote, isCar, topicOf } from '../site/assets/match.js';
const row = (uid, product, model, company = '시험상사', barcode = '') => [uid, product, model, company, '리콜명령', barcode, '2026-01-02', 0];
const rows = [row('1', '전기매트', 'AB-1200, AB-1300'), row('2', '전기매트', 'AB-1200W'), row('3', '유모차', '가상모델', '하늘유모차', '8801234567890'), row('4', '충전기', '')];
const ids = (q, k) => search(rows, q)[k].map(r => r[0]);

test('띄어쓰기와 하이픈이 달라도 같은 모델이다', () => { for (const q of ['AB-1200', 'ab 1200', 'AB1200']) assert.deepEqual(ids(q, 'exact'), ['1']); });
test('쉼표로 묶인 두 번째 모델도 찾는다', () => assert.deepEqual(ids('AB-1300', 'exact'), ['1']));
test('끝자리가 다르면 같은 모델이라 하지 않는다', () => assert.deepEqual(ids('AB-1200', 'near'), ['2']));
test('바코드로 찾는다', () => assert.deepEqual(ids('8801234567890', 'exact'), ['3']));
test('이름으로 찾은 것은 따로 둔다', () => { assert.deepEqual(ids('유모차', 'name'), ['3']); assert.deepEqual(ids('유모차', 'exact'), []); });
test('없는 모델과 한 글자는 빈 결과다', () => { for (const q of ['ZZ-9999', 'A', '', '--']) assert.deepEqual(search(rows, q), { exact: [], near: [], name: [] }); });
test('판매자에게 보낼 말은 기록이 있을 때만 리콜을 말한다', () => { assert.match(sellerNote('AB-1200', rows[0]), /2026\.01\.02에 리콜된 기록/); assert.doesNotMatch(sellerNote('ZZ', undefined), /리콜된 기록/); });

test('자동차 이름은 자료에 없는 물건으로 알아본다', () => { for (const q of ['GV80', 'gv 80', '아반떼', '테슬라 모델3']) assert.ok(isCar(q), q); for (const q of ['ZP4620', 'GV800A1'.slice(4), '유모차', 'K-DB1100', '레고']) assert.ok(!isCar(q), q); });
test('품목 이름을 넣으면 품목으로 잇는다', () => { const t = [['toy', '장난감'], ['charger', '충전기·어댑터']]; assert.equal(topicOf(t, '충전기'), 1); assert.equal(topicOf(t, '완구'), 0); assert.equal(topicOf(t, 'ZP4620'), -1); });
test('눌러 보는 모델은 실제 리콜 기록에 있다', () => {
  const items = JSON.parse(readFileSync(new URL('../data/recalls.json', import.meta.url))).items;
  const all = items.map(r => [r.uid, r.product, r.model, r.company, r.kind, r.barcode, r.date, 0]);
  const py = readFileSync(new URL('../scripts/build.py', import.meta.url), 'utf8').match(/^TRY = (.*)$/m)[1];
  const qs = [...py.matchAll(/\("([^"]+)"/g)].map(m => m[1]);
  assert.equal(qs.length, 3); for (const q of qs) assert.ok(search(all, q).exact.length, q);
});
