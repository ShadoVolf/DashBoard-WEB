/**
 * Pure TypeScript ports of:
 * - ResonatorGraph/polynomial.py (OLS polynomial fit, monotonicity, perpendicular jumps, extremes, Silverman KDE)
 * - Statistik/Operations.py (IQR 1.5x anomaly cleaning, slot statistics)
 * - Resonator_Pairs/Pairs_Algorithm.py (bipartite pair matching)
 * - FrequencyMeasure/calculations.py (ppm residuals, monotonicity, outliers)
 */

import { MatchedPair, PairPoolItem } from '../types/morion';

/**
 * Least-squares polynomial fit via normal equations + Gaussian elimination with partial pivoting.
 * Returns coefficients from highest degree to constant term [a_d, ..., a_1, a_0] (matches numpy.polyfit).
 */
export function polyFit(x: number[], y: number[], degree: number): number[] {
  const n = Math.min(x.length, y.length);
  if (n === 0) return new Array(degree + 1).fill(0);
  const deg = Math.max(0, Math.min(degree, n - 1));
  const m = deg + 1;

  // Center x around mean for numerical stability
  const xMean = x.reduce((s, v) => s + v, 0) / n;
  const xs = x.map((v) => v - xMean);

  // Build normal matrix A (m x m) and rhs b (m)
  const A: number[][] = Array.from({ length: m }, () => new Array(m).fill(0));
  const b: number[] = new Array(m).fill(0);

  const powSums = new Array(2 * m).fill(0);
  for (let i = 0; i < n; i++) {
    let p = 1;
    for (let k = 0; k < 2 * m; k++) {
      powSums[k] += p;
      p *= xs[i];
    }
    let py = y[i];
    for (let row = 0; row < m; row++) {
      b[row] += py;
      py *= xs[i];
    }
  }

  for (let r = 0; r < m; r++) {
    for (let c = 0; c < m; c++) {
      A[r][c] = powSums[r + c];
    }
  }

  // Gaussian elimination with partial pivoting
  for (let col = 0; col < m; col++) {
    let maxRow = col;
    let maxVal = Math.abs(A[col][col]);
    for (let r = col + 1; r < m; r++) {
      if (Math.abs(A[r][col]) > maxVal) {
        maxVal = Math.abs(A[r][col]);
        maxRow = r;
      }
    }
    if (maxRow !== col) {
      [A[col], A[maxRow]] = [A[maxRow], A[col]];
      [b[col], b[maxRow]] = [b[maxRow], b[col]];
    }
    const pivot = Math.abs(A[col][col]) < 1e-14 ? 1e-14 : A[col][col];
    for (let r = col + 1; r < m; r++) {
      const factor = A[r][col] / pivot;
      for (let c = col; c < m; c++) {
        A[r][c] -= factor * A[col][c];
      }
      b[r] -= factor * b[col];
    }
  }

  const cAsc = new Array(m).fill(0);
  for (let r = m - 1; r >= 0; r--) {
    let sum = b[r];
    for (let c = r + 1; c < m; c++) {
      sum -= A[r][c] * cAsc[c];
    }
    const diag = Math.abs(A[r][r]) < 1e-14 ? 1e-14 : A[r][r];
    cAsc[r] = sum / diag;
  }

  // Shift polynomial from (x - xMean) back to x using binomial expansion
  const unshifted = new Array(m).fill(0);
  for (let k = 0; k < m; k++) {
    const ck = cAsc[k];
    // (x - xMean)^k = sum_{j=0..k} C(k,j) * (-xMean)^(k-j) * x^j
    let binom = 1;
    for (let j = 0; j <= k; j++) {
      unshifted[j] += ck * binom * Math.pow(-xMean, k - j);
      binom = (binom * (k - j)) / (j + 1);
    }
  }

  // Return highest degree first (like numpy.polyfit)
  return unshifted.reverse();
}

export function polyVal(coeffsDesc: number[], x: number): number {
  let acc = 0;
  for (let i = 0; i < coeffsDesc.length; i++) {
    acc = acc * x + coeffsDesc[i];
  }
  return acc;
}

export function polyDer(coeffsDesc: number[]): number[] {
  const n = coeffsDesc.length;
  if (n <= 1) return [0];
  const res: number[] = [];
  for (let i = 0; i < n - 1; i++) {
    res.push(coeffsDesc[i] * (n - 1 - i));
  }
  return res;
}

export function monotonicity(
  x: number[],
  y: number[],
  A: number,
  B: number,
  degree: number,
  excludeEdges = true
): { delta: number; tAtMax: number | null; coeffs: number[] } {
  const pairs: { x: number; y: number }[] = [];
  for (let i = 0; i < Math.min(x.length, y.length); i++) {
    if (x[i] >= A && x[i] <= B && Number.isFinite(x[i]) && Number.isFinite(y[i])) {
      pairs.push({ x: x[i], y: y[i] });
    }
  }
  if (pairs.length < degree + 1) {
    return { delta: 0, tAtMax: null, coeffs: [0] };
  }
  const xIn = pairs.map((p) => p.x);
  const yIn = pairs.map((p) => p.y);
  const coeffs = polyFit(xIn, yIn, degree);
  const deltas = xIn.map((xv, i) => polyVal(coeffs, xv) - yIn[i]);

  let evalIndices = xIn.map((_, i) => i);
  if (excludeEdges && deltas.length > 2) {
    const sorted = [...evalIndices].sort((a, b) => xIn[a] - xIn[b]);
    const dropFirst = sorted[0];
    const dropLast = sorted[sorted.length - 1];
    evalIndices = evalIndices.filter((idx) => idx !== dropFirst && idx !== dropLast);
  }
  if (evalIndices.length === 0) return { delta: 0, tAtMax: null, coeffs };

  let bestIdx = evalIndices[0];
  let bestAbs = Math.abs(deltas[bestIdx]);
  for (const idx of evalIndices) {
    if (Math.abs(deltas[idx]) > bestAbs) {
      bestAbs = Math.abs(deltas[idx]);
      bestIdx = idx;
    }
  }
  return { delta: deltas[bestIdx], tAtMax: xIn[bestIdx], coeffs };
}

export function jumps(
  x: number[],
  y: number[],
  A: number,
  B: number,
  degree: number,
  excludeEdges = false
): {
  jumpPlus: number;
  tPlus: number | null;
  jumpMinus: number;
  tMinus: number | null;
} {
  const pairs: { x: number; y: number }[] = [];
  for (let i = 0; i < Math.min(x.length, y.length); i++) {
    if (x[i] >= A && x[i] <= B && Number.isFinite(x[i]) && Number.isFinite(y[i])) {
      pairs.push({ x: x[i], y: y[i] });
    }
  }
  if (pairs.length < degree + 1) {
    return { jumpPlus: 0, tPlus: null, jumpMinus: 0, tMinus: null };
  }
  const xIn = pairs.map((p) => p.x);
  const yIn = pairs.map((p) => p.y);
  const coeffs = polyFit(xIn, yIn, degree);
  const dCoeffs = polyDer(coeffs);
  const perp = xIn.map((xv, i) => {
    const yApprox = polyVal(coeffs, xv);
    const dy = polyVal(dCoeffs, xv);
    return (yIn[i] - yApprox) / Math.sqrt(1 + dy * dy);
  });

  let evalIndices = xIn.map((_, i) => i);
  if (excludeEdges && perp.length > 2) {
    const sorted = [...evalIndices].sort((a, b) => xIn[a] - xIn[b]);
    evalIndices = evalIndices.filter((idx) => idx !== sorted[0] && idx !== sorted[sorted.length - 1]);
  }
  if (evalIndices.length === 0) {
    return { jumpPlus: 0, tPlus: null, jumpMinus: 0, tMinus: null };
  }

  let iMax = evalIndices[0];
  let iMin = evalIndices[0];
  for (const idx of evalIndices) {
    if (perp[idx] > perp[iMax]) iMax = idx;
    if (perp[idx] < perp[iMin]) iMin = idx;
  }

  return {
    jumpPlus: perp[iMax] > 0 ? perp[iMax] : 0,
    tPlus: perp[iMax] > 0 ? xIn[iMax] : null,
    jumpMinus: perp[iMin] < 0 ? perp[iMin] : 0,
    tMinus: perp[iMin] < 0 ? xIn[iMin] : null,
  };
}

export function extremes(
  coeffs: number[],
  A: number,
  B: number,
  step = 0.05
): { tMax: number | null; tMin: number | null } {
  const xs: number[] = [];
  for (let v = A; v <= B + step / 2; v += step) xs.push(v);
  if (xs.length < 3) return { tMax: null, tMin: null };
  const ys = xs.map((xv) => polyVal(coeffs, xv));
  let tMax: number | null = null;
  let tMin: number | null = null;
  for (let i = 0; i < ys.length - 2; i++) {
    const d1 = ys[i + 1] - ys[i];
    const d2 = ys[i + 2] - ys[i + 1];
    if (d1 > 0 && d2 <= 0) tMax = xs[i + 1];
    else if (d1 < 0 && d2 >= 0) tMin = xs[i + 1];
  }
  return { tMax, tMin };
}

function quantileSorted(sorted: number[], q: number): number {
  if (sorted.length === 0) return 0;
  const pos = (sorted.length - 1) * q;
  const base = Math.floor(pos);
  const rest = pos - base;
  if (sorted[base + 1] !== undefined) {
    return sorted[base] + rest * (sorted[base + 1] - sorted[base]);
  }
  return sorted[base];
}

export function gaussianKde(
  values: number[],
  nPoints = 180
): { xs: number[]; ys: number[] } {
  const x = values.filter((v) => Number.isFinite(v));
  const n = x.length;
  if (n === 0) return { xs: [], ys: [] };
  if (n === 1) return { xs: [x[0]], ys: [1] };

  const sorted = [...x].sort((a, b) => a - b);
  if (sorted[0] === sorted[n - 1]) {
    return { xs: [], ys: [] };
  }
  const mean = x.reduce((s, v) => s + v, 0) / n;
  const variance = x.reduce((s, v) => s + (v - mean) ** 2, 0) / Math.max(1, n - 1);
  const std = Math.sqrt(variance);
  const iqr = quantileSorted(sorted, 0.75) - quantileSorted(sorted, 0.25);
  let a = std > 0 && iqr > 0 ? Math.min(std, iqr / 1.34) : std || iqr || 1;
  if (a <= 0) a = 1;
  let bw = 0.9 * a * Math.pow(n, -0.2);
  if (bw <= 0) bw = 1;

  const lo = sorted[0] - 3 * bw;
  const hi = sorted[n - 1] + 3 * bw;
  const xs: number[] = [];
  const ys: number[] = [];
  const norm = 1 / (n * bw * Math.sqrt(2 * Math.PI));

  for (let i = 0; i < nPoints; i++) {
    const xv = lo + ((hi - lo) * i) / (nPoints - 1);
    let sum = 0;
    for (let j = 0; j < n; j++) {
      const z = (xv - x[j]) / bw;
      sum += Math.exp(-0.5 * z * z);
    }
    xs.push(xv);
    ys.push(sum * norm);
  }
  return { xs, ys };
}

export interface SlotStat {
  max: number;
  min: number;
  mean: number;
  median: number;
  std: number;
  lowerBound: number | null;
  upperBound: number | null;
  anomalCount: number;
  badCount: number;
  total: number;
  yieldPct: number;
}

export function computeSlotStats(
  rawValues: number[],
  lowerBound: number | null,
  upperBound: number | null,
  clearAnomalies: boolean
): { stats: SlotStat; cleanedValues: number[] } {
  const valid = rawValues.filter((v) => Number.isFinite(v) && Math.abs(v) < 1e12);
  if (valid.length === 0) {
    return {
      stats: {
        max: 0,
        min: 0,
        mean: 0,
        median: 0,
        std: 0,
        lowerBound,
        upperBound,
        anomalCount: 0,
        badCount: 0,
        total: 0,
        yieldPct: 0,
      },
      cleanedValues: [],
    };
  }

  const sortedAll = [...valid].sort((a, b) => a - b);
  const q1 = quantileSorted(sortedAll, 0.25);
  const q3 = quantileSorted(sortedAll, 0.75);
  const iqr = q3 - q1;
  const loFence = q1 - 1.5 * iqr;
  const hiFence = q3 + 1.5 * iqr;

  const anomalies = valid.filter((v) => v < loFence || v > hiFence);
  const working = clearAnomalies
    ? valid.filter((v) => v >= loFence && v <= hiFence)
    : valid;

  const active = working.length > 0 ? working : valid;
  const sorted = [...active].sort((a, b) => a - b);
  const mean = active.reduce((s, v) => s + v, 0) / active.length;
  const median = quantileSorted(sorted, 0.5);
  const std =
    active.length > 1
      ? Math.sqrt(active.reduce((s, v) => s + (v - mean) ** 2, 0) / (active.length - 1))
      : 0;

  let badCount = 0;
  for (const v of active) {
    const tooLow = lowerBound !== null && v < lowerBound;
    const tooHigh = upperBound !== null && v > upperBound;
    if (tooLow || tooHigh) badCount++;
  }

  const total = active.length;
  const yieldPct = total > 0 ? ((total - badCount) / total) * 100 : 0;

  return {
    stats: {
      max: sorted[sorted.length - 1],
      min: sorted[0],
      mean,
      median,
      std,
      lowerBound,
      upperBound,
      anomalCount: anomalies.length,
      badCount,
      total,
      yieldPct,
    },
    cleanedValues: active,
  };
}

export interface PairMatchOptions {
  spec1: string;
  spec2: string;
  useF: boolean;
  useR: boolean;
  maxPpm: number;
  maxOhm: number;
  maxPairs: number;
  targetDeltaF: number;
  algorithm: 'min_diff' | 'max_count';
}

export interface PairMatchStats {
  poolTotal: number;
  poolFree: number;
  spec1Count: number;
  spec2Count: number;
  rejectedFNan: number;
  rejectedFPpm: number;
  rejectedRNan: number;
  rejectedROhm: number;
  candidates: number;
  selected: number;
  error: string | null;
}

export function formPairs(
  pool: PairPoolItem[],
  opts: PairMatchOptions
): { pairs: MatchedPair[]; stats: PairMatchStats } {
  const stats: PairMatchStats = {
    poolTotal: pool.length,
    poolFree: 0,
    spec1Count: 0,
    spec2Count: 0,
    rejectedFNan: 0,
    rejectedFPpm: 0,
    rejectedRNan: 0,
    rejectedROhm: 0,
    candidates: 0,
    selected: 0,
    error: null,
  };

  const freePool = pool.filter((p) => p.status === 'free');
  stats.poolFree = freePool.length;
  if (freePool.length === 0) {
    stats.error = 'Нет свободных резонаторов в пуле';
    return { pairs: [], stats };
  }

  const s1 = freePool.filter((p) => p.spc === opts.spec1);
  const s2 = freePool.filter((p) => p.spc === opts.spec2);
  stats.spec1Count = s1.length;
  stats.spec2Count = s2.length;

  if (s1.length === 0) {
    stats.error = `В пуле нет свободных резонаторов spec1="${opts.spec1}"`;
    return { pairs: [], stats };
  }
  if (s2.length === 0) {
    stats.error = `В пуле нет свободных резонаторов spec2="${opts.spec2}"`;
    return { pairs: [], stats };
  }

  interface Candidate {
    i: number;
    j: number;
    score: number;
    signedDiff: number;
    dev: number;
    dr: number;
  }

  const candidates: Candidate[] = [];
  for (let i = 0; i < s1.length; i++) {
    for (let j = 0; j < s2.length; j++) {
      // Prevent self-pairing if spec1 === spec2
      if (s1[i].id === s2[j].id) continue;
      const f1 = s1[i].fValue;
      const f2 = s2[j].fValue;
      const r1 = s1[i].rValue;
      const r2 = s2[j].rValue;

      const signedDiff = f1 - f2;
      const dev = signedDiff - opts.targetDeltaF;
      const absDev = Math.abs(dev);
      const dr = Math.abs(r1 - r2);

      let valid = true;
      if (opts.useF) {
        if (!Number.isFinite(absDev)) {
          stats.rejectedFNan++;
          valid = false;
        } else if (absDev > opts.maxPpm) {
          stats.rejectedFPpm++;
          valid = false;
        }
      }
      if (valid && opts.useR) {
        if (!Number.isFinite(dr)) {
          stats.rejectedRNan++;
          valid = false;
        } else if (dr > opts.maxOhm) {
          stats.rejectedROhm++;
          valid = false;
        }
      }
      if (!valid) continue;

      let score = 0;
      let nMetrics = 0;
      if (opts.useF && opts.maxPpm > 0) {
        score += absDev / opts.maxPpm;
        nMetrics++;
      }
      if (opts.useR && opts.maxOhm > 0) {
        score += dr / opts.maxOhm;
        nMetrics++;
      }
      if (nMetrics > 0) score /= nMetrics;

      candidates.push({ i, j, score, signedDiff, dev, dr });
    }
  }

  stats.candidates = candidates.length;
  if (candidates.length === 0) {
    stats.error = `Ни одна пара не прошла фильтр (F-откл.>${opts.maxPpm}=${stats.rejectedFPpm}, R>${opts.maxOhm}=${stats.rejectedROhm})`;
    return { pairs: [], stats };
  }

  if (opts.algorithm === 'min_diff') {
    candidates.sort((a, b) => a.score - b.score);
  } else {
    candidates.sort((a, b) => (a.i !== b.i ? a.i - b.i : a.j - b.j));
  }

  const usedI = new Set<number>();
  const usedJ = new Set<number>();
  const usedIds = new Set<number>();
  const pairs: MatchedPair[] = [];

  for (const c of candidates) {
    if (usedI.has(c.i) || usedJ.has(c.j)) continue;
    const row1 = s1[c.i];
    const row2 = s2[c.j];
    if (usedIds.has(row1.id) || usedIds.has(row2.id)) continue;

    usedI.add(c.i);
    usedJ.add(c.j);
    usedIds.add(row1.id);
    usedIds.add(row2.id);

    pairs.push({
      poolId1: row1.id,
      poolId2: row2.id,
      measureId1: row1.measureId,
      measureId2: row2.measureId,
      n1: row1.nNormalized,
      n2: row2.nNormalized,
      spc1: row1.spc,
      spc2: row2.spc,
      msk1: row1.msk,
      msk2: row2.msk,
      f1: row1.fValue,
      f2: row2.rValue !== undefined ? row2.fValue : 0,
      r1: row1.rValue,
      r2: row2.rValue,
      signedDeltaF: c.signedDiff,
      deltaF: Math.abs(c.signedDiff),
      devFromTarget: c.dev,
      deltaR: c.dr,
    });

    if (pairs.length >= opts.maxPairs) break;
  }

  stats.selected = pairs.length;
  return { pairs, stats };
}

/**
 * FrequencyMeasure/calculations.py ports
 */
export function toPpm(freqHz: number, nominalHz: number): number {
  if (!nominalHz || nominalHz <= 0) return 0;
  return ((freqHz - nominalHz) / nominalHz) * 1e6;
}

export function calcResidualsPpm(
  freqs: number[],
  nominalHz: number,
  window = 15,
  polyDeg = 2
): number[] {
  if (freqs.length < 5 || !nominalHz) return new Array(freqs.length).fill(0);
  const n = freqs.length;
  const half = Math.max(2, Math.floor(window / 2));
  const res = new Array(n).fill(0);

  for (let i = 0; i < n; i++) {
    const lo = Math.max(0, i - half);
    const hi = Math.min(n, i + half + 1);
    const xs: number[] = [];
    const ys: number[] = [];
    for (let k = lo; k < hi; k++) {
      xs.push(k);
      ys.push(freqs[k]);
    }
    if (xs.length <= polyDeg) {
      res[i] = 0;
      continue;
    }
    const coeffs = polyFit(xs, ys, polyDeg);
    const yFit = polyVal(coeffs, i);
    res[i] = ((freqs[i] - yFit) / nominalHz) * 1e6;
  }
  return res;
}

export function calcMonotonicityPpm(
  freqs: number[],
  nominalHz: number,
  window = 15,
  polyDeg = 2
): number {
  const res = calcResidualsPpm(freqs, nominalHz, window, polyDeg);
  if (res.length === 0) return 0;
  return Math.max(...res.map((v) => Math.abs(v)));
}

export function calcOutliers(
  freqs: number[],
  nominalHz: number,
  thresholdPpm = 1.0,
  window = 15,
  polyDeg = 2
): number {
  const res = calcResidualsPpm(freqs, nominalHz, window, polyDeg);
  const hits = res.map((v) => Math.abs(v)).filter((v) => v > thresholdPpm);
  return hits.length > 0 ? Math.max(...hits) : 0;
}
