/**
 * Генератор эталонных значений для тестов движка Ч3-85/6 (tests/test_measure.py).
 *
 * Запускает оригинальный mathEngine.ts из dasboard_ts через node (type stripping)
 * на фиксированных наборах отсчётов частоты: кривая выбега прототипа
 * MeasurementsView (drift −45 ppm + синусоида + глитч), чистая синусоида,
 * короткая серия, кривая с реальными скалярами CSV (F → Гц).
 * Результат: backend/tests/data/measure_reference.json.
 *
 * Запуск из корня репозитория:
 *   node backend/tools/gen_measure_reference.mjs
 * Путь к dasboard_ts задаётся переменной окружения DASHBOARD_TS_DIR
 * (по умолчанию ../sources/dasboard_ts, как у gen_tchx_reference.mjs).
 */
import { readFileSync, writeFileSync, mkdirSync, cpSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const repoRoot = join(__dirname, '..', '..');
const outPath = join(repoRoot, 'backend', 'tests', 'data', 'measure_reference.json');

// mathEngine.ts лежит в репозитории-источнике dasboard_ts
const candidates = [
  process.env.DASHBOARD_TS_DIR,
  join(repoRoot, '..', 'sources', 'dasboard_ts'),
].filter(Boolean);
let engineSrc = null;
for (const dir of candidates) {
  const p = join(dir, 'src', 'utils', 'mathEngine.ts');
  try {
    readFileSync(p);
    engineSrc = p;
    break;
  } catch {
    // пробуем следующий путь
  }
}
if (!engineSrc) {
  console.error('mathEngine.ts не найден. Задайте DASHBOARD_TS_DIR=/путь/к/dasboard_ts');
  process.exit(1);
}

// mathEngine.ts импортирует типы без расширения — превращаем в import type,
// который node при type stripping вырезает целиком.
const tmpDir = mkdtempSync(join(tmpdir(), 'measure-ref-'));
const engineTmp = join(tmpDir, 'engine.ts');
const src = readFileSync(engineSrc, 'utf8').replace(
  "import { MatchedPair, PairPoolItem } from '../types/morion';",
  "import type { MatchedPair, PairPoolItem } from './stub.ts';"
);
writeFileSync(engineTmp, src);
writeFileSync(join(tmpDir, 'stub.ts'), 'export type MatchedPair = any;\nexport type PairPoolItem = any;\n');

const { toPpm, calcResidualsPpm, calcMonotonicityPpm, calcOutliers } = await import(engineTmp);

// --- Фиксированные серии отсчётов (Гц) ---
const NOMINAL = 10_000_000;

// 1) кривая выбега прототипа MeasurementsView: drift −45·e^(−i/14) + sin(i/4)·0.6 + глитч
const driftCurve = Array.from({ length: 40 }, (_, i) => {
  const drift = -45 * Math.exp(-i / 14) + Math.sin(i / 4) * 0.6;
  const glitch = i === 23 ? 1.8 : 0;
  return NOMINAL + ((drift + glitch) * NOMINAL) / 1e6;
});

// 2) чистая синусоида ±2 ppm
const sineCurve = Array.from({ length: 30 }, (_, i) => NOMINAL + Math.sin(i / 3) * 2 * (NOMINAL / 1e6));

// 3) короткая серия (5 точек — порог len < 5)
const shortCurve = [NOMINAL, NOMINAL + 1, NOMINAL + 2, NOMINAL + 1.5, NOMINAL + 0.5];

// 4) линейный тренд с шумом из реальных Fr CSV (F → Гц от Etalon)
const csvPath = join(repoRoot, 'frontend', 'public', 'assets', 'debug_data_before_mask.csv');
function splitCsvLine(line) {
  const out = [];
  let cur = '';
  let inQ = false;
  for (const ch of line) {
    if (ch === '"') inQ = !inQ;
    else if (ch === ',' && !inQ) { out.push(cur); cur = ''; }
    else cur += ch;
  }
  out.push(cur);
  return out;
}
const lines = readFileSync(csvPath, 'utf8').trim().split(/\r?\n/);
const headers = splitCsvLine(lines[0]).map((h) => h.trim());
const idx = Object.fromEntries(headers.map((h, i) => [h, i]));
const csvFrHz = lines.slice(1).map((line) => {
  const cols = splitCsvLine(line);
  return NOMINAL + parseFloat(cols[idx.F]) * (NOMINAL / 1e6);
});

const reference = { nominal: NOMINAL, series: { drift: driftCurve, sine: sineCurve, short: shortCurve, csv: csvFrHz }, cases: {} };

// --- toPpm ---
for (const [i, f] of driftCurve.entries()) {
  reference.cases[`toPpm_drift_${i}`] = toPpm(f, NOMINAL);
}
for (const f of [0, 10_000_000, 10_000_045.3, 9_999_980.5, 20_000_000]) {
  reference.cases[`toPpm_${f}`] = toPpm(f, NOMINAL);
}

// --- невязки / монотонность / выбросы на сериях ---
for (const [name, freqs] of [
  ['drift', driftCurve],
  ['sine', sineCurve],
  ['short', shortCurve],
  ['csv', csvFrHz],
]) {
  for (const window of [15, 21]) {
    for (const polyDeg of [2, 3]) {
      reference.cases[`residuals_${name}_w${window}_d${polyDeg}`] =
        calcResidualsPpm(freqs, NOMINAL, window, polyDeg);
      reference.cases[`mono_${name}_w${window}_d${polyDeg}`] =
        calcMonotonicityPpm(freqs, NOMINAL, window, polyDeg);
    }
  }
  for (const threshold of [1.0, 20.0]) {
    reference.cases[`outliers_${name}_t${threshold}`] =
      calcOutliers(freqs, NOMINAL, threshold, 15, 2);
  }
}

// частота с нулевым номиналом — все нули (порт to_ppm)
reference.cases.residuals_zero_nominal = calcResidualsPpm(driftCurve, 0, 15, 2);

mkdirSync(dirname(outPath), { recursive: true });
writeFileSync(outPath, JSON.stringify(reference));
console.log(`OK: ${Object.keys(reference.cases).length} кейсов, серия CSV: ${csvFrHz.length} строк → ${outPath}`);
