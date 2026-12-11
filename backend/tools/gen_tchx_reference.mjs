/**
 * Генератор эталонных значений для тестов мат-движка (tests/test_math_engine.py).
 *
 * Запускает оригинальный mathEngine.ts из dasboard_ts через node (type stripping)
 * на общем наборе данных: синтетическая ТЧХ по коэффициентам строки 0
 * debug_data_before_mask.csv + реальные скаляры всех строк CSV.
 * Результат: backend/tests/data/tchx_reference.json.
 *
 * Запуск из корня репозитория:  node backend/tools/gen_tchx_reference.mjs
 */
import { readFileSync, writeFileSync, mkdirSync, cpSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = dirname(fileURLToPath(import.meta.url));
const repoRoot = join(__dirname, '..', '..');
const engineSrc = join(repoRoot, '..', 'sources', 'dasboard_ts', 'src', 'utils', 'mathEngine.ts');
const csvPath = join(repoRoot, 'frontend', 'public', 'assets', 'debug_data_before_mask.csv');
const outPath = join(repoRoot, 'backend', 'tests', 'data', 'tchx_reference.json');

// mathEngine.ts импортирует типы без расширения — превращаем в import type,
// который node при type stripping вырезает целиком.
const tmpDir = mkdtempSync(join(tmpdir(), 'tchx-ref-'));
const engineTmp = join(tmpDir, 'engine.ts');
const src = readFileSync(engineSrc, 'utf8').replace(
  "import { MatchedPair, PairPoolItem } from '../types/morion';",
  "import type { MatchedPair, PairPoolItem } from './stub.ts';"
);
writeFileSync(engineTmp, src);
writeFileSync(join(tmpDir, 'stub.ts'), 'export type MatchedPair = any;\nexport type PairPoolItem = any;\n');

const { polyFit, polyVal, polyDer, monotonicity, jumps, extremes, gaussianKde, computeSlotStats } =
  await import(engineTmp);

// --- CSV с кавычками ("ABS(Fmax, Fmin)") ---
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
const num = (cols, name, fallback = 0) => {
  const i = idx[name];
  if (i === undefined) return fallback;
  const v = parseFloat(cols[i]);
  return Number.isFinite(v) ? v : fallback;
};

const rows = [];
for (let li = 1; li < lines.length; li++) {
  const cols = splitCsvLine(lines[li]);
  if (cols.length < 10) continue;
  rows.push({
    li,
    a0: num(cols, 'A0', 12),
    a1: num(cols, 'A1', -0.4),
    a2: num(cols, 'A2', -0.0075),
    a3: num(cols, 'A3', 0.000097),
    fr: num(cols, 'F', 0),
    r: num(cols, 'R', 2.5),
    q: num(cols, 'Q', 90),
    mono: num(cols, 'Mono', 0),
  });
}

// --- Синтетическая ТЧХ строки 0: полином A0..A3 + Mono на T(Mono), как в mockDatabase.ts ---
const row0 = rows[0];
const temps = Array.from({ length: 30 }, (_, i) => -60 + i * 5);
const curve0 = temps.map((t) => {
  const dt = t - 25;
  const poly = row0.a0 + row0.a1 * dt + row0.a2 * dt * dt + row0.a3 * dt * dt * dt - row0.a0 + row0.fr;
  const fVal = t === Math.round(row0.mono ? 60 / 5 * 5 : 0) && false ? poly : poly; // без модификаций — чистый полином
  return [t, Number(fVal.toFixed(3))];
});

// --- Кривая с одиночным скачком (проверка Jump+/Jump−) ---
const curveJump = temps.map((t) => {
  const dt = t - 25;
  const poly = 0.4 - 0.42 * dt - 0.0075 * dt * dt + 0.000097 * dt * dt * dt;
  const jump = t === 10 ? 1.85 : 0;
  return [t, Number((poly + jump + 0.05 * Math.sin(t)).toFixed(6))];
});

// --- Кривая с экстремумом (параболоид кубики) ---
const curveExt = temps.map((t) => {
  const v = 0.02 * (t - 55) ** 2 - 8 + 0.00001 * (t - 55) ** 3;
  return [t, Number(v.toFixed(6))];
});

const xs0 = curve0.map((p) => p[0]);
const ys0 = curve0.map((p) => p[1]);
const xsJ = curveJump.map((p) => p[0]);
const ysJ = curveJump.map((p) => p[1]);
const xsE = curveExt.map((p) => p[0]);
const ysE = curveExt.map((p) => p[1]);

const reference = { curve0, curveJump, curveExt, cases: {} };

for (const deg of [2, 3, 4, 5]) {
  reference.cases[`polyfit_curve0_${deg}`] = polyFit(xs0, ys0, deg);
  reference.cases[`polyfit_curveJ_${deg}`] = polyFit(xsJ, ysJ, deg);
}
reference.cases.polyval_at = xs0.map((x) => polyVal(polyFit(xs0, ys0, 3), x));
reference.cases.polyder_curve0_3 = polyDer(polyFit(xs0, ys0, 3));

for (const [deg, excl] of [[2, true], [3, true], [3, false], [4, true], [5, true]]) {
  const m = monotonicity(xsJ, ysJ, -60, 85, deg, excl);
  reference.cases[`mono_jump_${deg}_${excl}`] = { delta: m.delta, tAtMax: m.tAtMax };
  const j = jumps(xsJ, ysJ, -60, 85, deg, excl);
  reference.cases[`jumps_jump_${deg}_${excl}`] = { jumpPlus: j.jumpPlus, tPlus: j.tPlus, jumpMinus: j.jumpMinus, tMinus: j.tMinus };
  const m0 = monotonicity(xs0, ys0, -60, 85, deg, excl);
  reference.cases[`mono_curve0_${deg}_${excl}`] = { delta: m0.delta, tAtMax: m0.tAtMax };
  const j0 = jumps(xs0, ys0, -60, 85, deg, excl);
  reference.cases[`jumps_curve0_${deg}_${excl}`] = { jumpPlus: j0.jumpPlus, tPlus: j0.tPlus, jumpMinus: j0.jumpMinus, tMinus: j0.tMinus };
}

const fitJ = polyFit(xsJ, ysJ, 3);
for (const step of [0.05, 0.25]) {
  reference.cases[`extremes_curve0_${step}`] = extremes(polyFit(xs0, ys0, 3), -60, 85, step);
  reference.cases[`extremes_curveExt_${step}`] = extremes(polyFit(xsE, ysE, 4), -60, 85, step);
  reference.cases[`extremes_jump_${step}`] = extremes(fitJ, -60, 85, step);
}

// --- Статистика и KDE на реальных скалярах CSV ---
const frVals = rows.map((r) => Number(r.fr.toFixed(3)));
const rVals = rows.map((r) => Number(r.r.toFixed(3)));
const qVals = rows.map((r) => Number(r.q.toFixed(3)));
reference.csv = { frVals, rVals, qVals };

const etalonNorms = { Fr: { min: -10, max: 10 }, R: { min: 0.5, max: 5 }, Q: { min: 55, max: 160 } };
for (const [param, vals] of [['Fr', frVals], ['R', rVals], ['Q', qVals]]) {
  const norm = etalonNorms[param];
  for (const clear of [true, false]) {
    const { stats, cleanedValues } = computeSlotStats(vals, norm.min, norm.max, clear);
    reference.cases[`slotstats_${param}_${clear}`] = { stats, nCleaned: cleanedValues.length };
  }
  const kde = gaussianKde(computeSlotStats(vals, norm.min, norm.max, true).cleanedValues, 160);
  reference.cases[`kde_${param}`] = {
    n: kde.xs.length,
    xs: kde.xs,
    ys: kde.ys,
  };
}

mkdirSync(dirname(outPath), { recursive: true });
writeFileSync(outPath, JSON.stringify(reference));
console.log(`OK: ${Object.keys(reference.cases).length} кейсов, строк CSV: ${rows.length} → ${outPath}`);
