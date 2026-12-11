/**
 * Генератор эталонных значений для тестов подбора пар (tests/test_pairs.py).
 *
 * Запускает оригинальный mathEngine.ts этого репозитория (порт mathEngine.ts
 * dasboard_ts) через node (type stripping) на фиксированном пуле резонаторов.
 * Результат: backend/tests/data/pairs_reference.json.
 *
 * Запуск из корня репозитория:  node backend/tools/gen_pairs_reference.mjs
 */
import { readFileSync, writeFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const repoRoot = join(__dirname, '..', '..');
const engineSrc = join(repoRoot, 'frontend', 'src', 'utils', 'mathEngine.ts');
const outPath = join(repoRoot, 'backend', 'tests', 'data', 'pairs_reference.json');

// mathEngine.ts импортирует типы без расширения — превращаем в import type,
// который node при type stripping вырезает целиком.
const tmpDir = mkdtempSync(join(tmpdir(), 'pairs-ref-'));
const engineTmp = join(tmpDir, 'engine.ts');
const src = readFileSync(engineSrc, 'utf8').replace(
  "import { MatchedPair, PairPoolItem } from '../types/morion';",
  "import type { MatchedPair, PairPoolItem } from './stub.ts';"
);
writeFileSync(engineTmp, src);
writeFileSync(join(tmpDir, 'stub.ts'), 'export type MatchedPair = any;\nexport type PairPoolItem = any;\n');

const { formPairs } = await import(engineTmp);

// --- Фиксированный пул: 2 спецификации, значения детерминированы ---
// У spc 'S1' частоты около 0, у 'S2' — смещены на +0.3; rValue — Омы.
const mk = (id, spc, msk, f, r) => ({
  id,
  measureId: 1000 + Math.floor(id / 100),
  nNormalized: `${spc}-${String(id).padStart(3, '0')}`,
  spc,
  msk,
  fValue: f,
  rValue: r,
  status: 'free',
});

const S1 = [
  [0.42, 2.1], [-1.35, 2.7], [2.18, 1.9], [0.05, 3.3], [-0.88, 2.4],
  [1.61, 2.05], [3.4, 1.6], [-2.02, 2.9],
];
const S2 = [
  [0.55, 2.35], [1.02, 2.8], [-0.31, 1.75], [2.44, 2.2], [1.87, 2.6],
  [-1.4, 3.05], [0.11, 2.15],
];
let nextId = 1;
const pool = [];
for (const [f, r] of S1) pool.push(mk(nextId++, 'S1', 'MSK-A', f, r));
for (const [f, r] of S2) pool.push(mk(nextId++, 'S2', 'MSK-B', f, r));
// Один резонатор уже used — не участвует в подборе
pool.push({ ...mk(nextId++, 'S1', 'MSK-A', 0.9, 2.0), status: 'used' });
// Записи без rValue (undefined → NaN в критерии R) и без fValue — проверка счётчиков NaN
pool.push(mk(nextId++, 'S1', 'MSK-A', 0.31, undefined));
pool.push({ id: nextId++, measureId: 1003, nNormalized: 'S2-800', spc: 'S2', msk: 'MSK-B', fValue: undefined, rValue: 2.0, status: 'free' });
// Чужая спецификация (не участвует)
pool.push(mk(nextId++, 'S9', 'MSK-C', 5.0, 9.0));

const reference = { pool, cases: {} };
const addCase = (name, opts) => {
  const res = formPairs(pool, opts);
  reference.cases[name] = { opts, pairs: res.pairs, stats: res.stats };
};

addCase('min_diff_f', { spec1: 'S1', spec2: 'S2', useF: true, useR: false, maxPpm: 1.0, maxOhm: 4.0, maxPairs: 100, targetDeltaF: 0, algorithm: 'min_diff' });
addCase('min_diff_fr', { spec1: 'S1', spec2: 'S2', useF: true, useR: true, maxPpm: 1.0, maxOhm: 0.7, maxPairs: 100, targetDeltaF: 0, algorithm: 'min_diff' });
addCase('max_count_fr', { spec1: 'S1', spec2: 'S2', useF: true, useR: true, maxPpm: 3.5, maxOhm: 2.0, maxPairs: 100, targetDeltaF: 0, algorithm: 'max_count' });
addCase('min_diff_target', { spec1: 'S1', spec2: 'S2', useF: true, useR: false, maxPpm: 2.0, maxOhm: 5.0, maxPairs: 100, targetDeltaF: -0.5, algorithm: 'min_diff' });
addCase('max_count_limit', { spec1: 'S1', spec2: 'S2', useF: true, useR: true, maxPpm: 5.0, maxOhm: 5.0, maxPairs: 4, targetDeltaF: 0, algorithm: 'max_count' });
addCase('r_only', { spec1: 'S1', spec2: 'S2', useF: false, useR: true, maxPpm: 1.0, maxOhm: 0.6, maxPairs: 100, targetDeltaF: 0, algorithm: 'min_diff' });
addCase('no_candidates', { spec1: 'S1', spec2: 'S2', useF: true, useR: true, maxPpm: 0.001, maxOhm: 0.001, maxPairs: 100, targetDeltaF: 0, algorithm: 'min_diff' });
addCase('empty_spec2', { spec1: 'S1', spec2: 'NOPE', useF: true, useR: false, maxPpm: 1.0, maxOhm: 5.0, maxPairs: 100, targetDeltaF: 0, algorithm: 'min_diff' });

writeFileSync(outPath, JSON.stringify(reference));
console.log(`OK: ${Object.keys(reference.cases).length} кейсов, пул ${pool.length} → ${outPath}`);
