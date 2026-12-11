import {
  DocArticle,
  PairPoolItem,
  ProtocolRecord,
  ResonatorRecord,
  Specification,
  SpecLogEntry,
  TempPoint,
  TempProfile,
  UserAccount,
} from '../types/morion';

export const APP_VERSION = '1.8.6';
export const UPDATE_DATE = '19.11.2026';

export const MEASURE_SLOTS = [
  { id: 1, name: 'Входной контроль' },
  { id: 2, name: 'После настройки' },
  { id: 3, name: 'После ТЦ' },
  { id: 4, name: 'Герметизация' },
  { id: 5, name: 'ПСИ' },
];

export const INITIAL_USERS: UserAccount[] = [
  {
    name: 'ivanov_av',
    password: '123',
    barCodeData: '10042',
    role: 'Инженер-технолог',
    toleranceLevel: 'Допуск А (Полный)',
    fName: 'Иванов',
    nName: 'Алексей',
    pName: 'Викторович',
  },
  {
    name: 'petrova_es',
    password: '123',
    barCodeData: '10085',
    role: 'Оператор ПСИ',
    toleranceLevel: 'Допуск Б (ПСИ)',
    fName: 'Петрова',
    nName: 'Елена',
    pName: 'Сергеевна',
  },
  {
    name: 'smirnov_dn',
    password: '123',
    barCodeData: '10112',
    role: 'Метролог ОТК',
    toleranceLevel: 'Допуск А (Полный)',
    fName: 'Смирнов',
    nName: 'Дмитрий',
    pName: 'Николаевич',
  },
];

export const TEMP_PROFILES: TempProfile[] = [
  // Имена профилей соответствуют dev-сидам backend (app/services/seeds.py)
  {
    name: 'ПСИ -60..+85 (шаг 5°C)',
    description: 'Стандартный расширенный профиль ПСИ для АТ/SC-среза',
    points: Array.from({ length: 30 }, (_, i) => -60 + i * 5),
  },
  {
    name: 'ПСИ -40..+85 (шаг 5°C)',
    description: 'Промышленный температурный диапазон',
    points: Array.from({ length: 26 }, (_, i) => -40 + i * 5),
  },
  {
    name: 'ПСИ -10..+70 (шаг 5°C)',
    description: 'Коммерческий диапазон для генераторных резонаторов',
    points: Array.from({ length: 17 }, (_, i) => -10 + i * 5),
  },
  {
    name: 'РТ +60..+90 (шаг 2°C)',
    description: 'Термостатированный профиль (поиск точки экстремума РТ)',
    points: Array.from({ length: 16 }, (_, i) => 60 + i * 2),
  },
];

export const INITIAL_SPECS: Specification[] = [
  {
    id: 1,
    name: 'Etalon',
    nameR: 'Etalon',
    spcCode: 'SPC-ET-01',
    nominal: '10.000 МГц',
    nominalHz: 10_000_000,
    profile: '-60..+85 (шаг 5°C)',
    loadType: 'Последовательный (Fs)',
    loadValuePf: 0,
    tu: 'АДЯИ.433510.001ТУ',
    corpus: 'HC-49U / БМ',
    powerUw: 100,
    garmonica: 3,
    tNastr: 25,
    tMinLimit: -60,
    tMaxLimit: 85,
    polyDegree: 3,
    norms: {
      Fr: { min: -10.0, max: 10.0, use: true, code: 'F01' },
      Fs: { min: -10.0, max: 10.0, use: true, code: 'F02' },
      FL: { min: -12.0, max: 12.0, use: false, code: 'F03' },
      R: { min: 0.5, max: 5.0, use: true, code: 'R01' },
      C0: { min: 4.5, max: 6.8, use: true, code: 'C01' },
      C1: { min: 15.0, max: 26.0, use: true, code: 'C11' },
      L1: { min: 0.8, max: 1.3, use: true, code: 'L01' },
      Q: { min: 55.0, max: 160.0, use: true, code: 'Q01' },
      Mono: { min: -1.5, max: 1.5, use: true, code: 'M01' },
      RcRb: { min: 0.0, max: 0.35, use: true, code: 'RB1' },
    },
    bdSave: true,
    printProtocol: true,
    printGraph: true,
    anomalFilter: true,
    spurUse: true,
    spurMaxDb: 3.0,
  },
  {
    id: 2,
    name: 'ГК-156-П-10М',
    nameR: 'ГК-156-П',
    spcCode: 'SPC-156-10',
    nominal: '10.000 МГц',
    nominalHz: 10_000_000,
    profile: '-60..+85 (шаг 5°C)',
    loadType: 'Нагрузочный (FL)',
    loadValuePf: 15,
    tu: 'АДЯИ.433512.156ТУ',
    corpus: 'SMD 7050',
    powerUw: 50,
    garmonica: 1,
    tNastr: 25,
    tMinLimit: -60,
    tMaxLimit: 85,
    polyDegree: 3,
    norms: {
      Fr: { min: -8.0, max: 8.0, use: true, code: 'F01' },
      Fs: { min: -8.0, max: 8.0, use: true, code: 'F02' },
      FL: { min: -10.0, max: 10.0, use: true, code: 'F03' },
      R: { min: 5.0, max: 35.0, use: true, code: 'R01' },
      C0: { min: 2.0, max: 4.5, use: true, code: 'C01' },
      C1: { min: 8.0, max: 16.0, use: true, code: 'C11' },
      L1: { min: 15.0, max: 32.0, use: true, code: 'L01' },
      Q: { min: 60.0, max: 180.0, use: true, code: 'Q01' },
      Mono: { min: -1.0, max: 1.0, use: true, code: 'M01' },
      RcRb: { min: 0.0, max: 0.4, use: false, code: 'RB1' },
    },
    bdSave: true,
    printProtocol: true,
    printGraph: true,
    anomalFilter: true,
    spurUse: true,
    spurMaxDb: 4.5,
  },
  {
    id: 3,
    name: 'РК-409-20М-А',
    nameR: 'РК-409',
    spcCode: 'SPC-409-20A',
    nominal: '20.000 МГц',
    nominalHz: 20_000_000,
    profile: '-40..+85 (шаг 5°C)',
    loadType: 'Нагрузочный (FL)',
    loadValuePf: 12,
    tu: 'АДЯИ.433510.409ТУ',
    corpus: 'HC-49SMD',
    powerUw: 100,
    garmonica: 1,
    tNastr: 25,
    tMinLimit: -40,
    tMaxLimit: 85,
    polyDegree: 3,
    norms: {
      Fr: { min: -5.0, max: 5.0, use: true, code: 'F01' },
      Fs: { min: -5.0, max: 5.0, use: true, code: 'F02' },
      FL: { min: -6.0, max: 6.0, use: true, code: 'F03' },
      R: { min: 4.0, max: 25.0, use: true, code: 'R01' },
      C0: { min: 2.5, max: 5.2, use: true, code: 'C01' },
      C1: { min: 10.0, max: 20.0, use: true, code: 'C11' },
      L1: { min: 3.0, max: 7.5, use: true, code: 'L01' },
      Q: { min: 70.0, max: 190.0, use: true, code: 'Q01' },
      Mono: { min: -0.8, max: 0.8, use: true, code: 'M01' },
      RcRb: { min: 0.0, max: 0.3, use: true, code: 'RB1' },
    },
    bdSave: true,
    printProtocol: true,
    printGraph: false,
    anomalFilter: true,
    spurUse: false,
  },
  {
    id: 4,
    name: 'РК-409-20М-Б',
    nameR: 'РК-409',
    spcCode: 'SPC-409-20B',
    nominal: '20.000 МГц',
    nominalHz: 20_000_000,
    profile: '-40..+85 (шаг 5°C)',
    loadType: 'Нагрузочный (FL)',
    loadValuePf: 12,
    tu: 'АДЯИ.433510.409ТУ',
    corpus: 'HC-49SMD',
    powerUw: 100,
    garmonica: 1,
    tNastr: 25,
    tMinLimit: -40,
    tMaxLimit: 85,
    polyDegree: 3,
    norms: {
      Fr: { min: -5.0, max: 5.0, use: true, code: 'F01' },
      Fs: { min: -5.0, max: 5.0, use: true, code: 'F02' },
      FL: { min: -6.0, max: 6.0, use: true, code: 'F03' },
      R: { min: 4.0, max: 25.0, use: true, code: 'R01' },
      C0: { min: 2.5, max: 5.2, use: true, code: 'C01' },
      C1: { min: 10.0, max: 20.0, use: true, code: 'C11' },
      L1: { min: 3.0, max: 7.5, use: true, code: 'L01' },
      Q: { min: 70.0, max: 190.0, use: true, code: 'Q01' },
      Mono: { min: -0.8, max: 0.8, use: true, code: 'M01' },
      RcRb: { min: 0.0, max: 0.3, use: true, code: 'RB1' },
    },
    bdSave: true,
    printProtocol: true,
    printGraph: false,
    anomalFilter: true,
    spurUse: false,
  },
  {
    id: 5,
    name: 'РК-320-РТ-10М',
    nameR: 'РК-320-РТ',
    spcCode: 'SPC-320-RT',
    nominal: '10.000 МГц',
    nominalHz: 10_000_000,
    profile: '+60..+90 (РТ, шаг 2°C)',
    loadType: 'Последовательный (Fs)',
    loadValuePf: 0,
    tu: 'АДЯИ.433515.320ТУ',
    corpus: 'ТО-8 / РТ',
    powerUw: 150,
    garmonica: 3,
    tNastr: 75,
    tMinLimit: 60,
    tMaxLimit: 90,
    polyDegree: 3,
    norms: {
      Fr: { min: -4.0, max: 4.0, use: true, code: 'F01' },
      Fs: { min: -4.0, max: 4.0, use: true, code: 'F02' },
      FL: { min: -5.0, max: 5.0, use: false, code: 'F03' },
      R: { min: 10.0, max: 45.0, use: true, code: 'R01' },
      C0: { min: 3.0, max: 6.0, use: true, code: 'C01' },
      C1: { min: 0.5, max: 2.5, use: true, code: 'C11' },
      L1: { min: 80.0, max: 220.0, use: true, code: 'L01' },
      Q: { min: 120.0, max: 450.0, use: true, code: 'Q01' },
      Mono: { min: -0.5, max: 0.5, use: true, code: 'M01' },
      RcRb: { min: 0.0, max: 0.25, use: true, code: 'RB1' },
    },
    bdSave: true,
    printProtocol: true,
    printGraph: true,
    anomalFilter: true,
    spurUse: true,
    spurMaxDb: 2.5,
    rtParams: {
      iMax: 420,
      iUst: 145,
      uUst1: 12.0,
      dfTime1Ppm: 0.08,
    },
  },
];

export const INITIAL_SPEC_LOGS: SpecLogEntry[] = [
  {
    id: 1,
    action: 'UPDATE',
    specName: 'Etalon',
    changes: 'DopuskR: max 4.5 -> 5.0; Spur_Use: True',
    userLogin: 'ivanov_av',
    dateTime: '18.11.2026 14:22:10',
  },
  {
    id: 2,
    action: 'CREATE',
    specName: 'РК-320-РТ-10М',
    changes: 'Создана спецификация РТ (SC-срез, профиль +60..+90)',
    userLogin: 'smirnov_dn',
    dateTime: '15.11.2026 09:40:05',
  },
];

// Deterministic PRNG for reproducible engineering datasets
function seededRandom(seed: number): () => number {
  let s = seed % 2147483647;
  if (s <= 0) s += 2147483646;
  return () => {
    s = (s * 16807) % 2147483647;
    return (s - 1) / 2147483646;
  };
}

function gaussianRandom(rand: () => number, mean: number, std: number): number {
  const u1 = Math.max(1e-7, rand());
  const u2 = rand();
  const z = Math.sqrt(-2.0 * Math.log(u1)) * Math.cos(2.0 * Math.PI * u2);
  return mean + z * std;
}

function buildTempCurve(
  a0: number,
  a1: number,
  a2: number,
  a3: number,
  rBase: number,
  qBase: number,
  c0Base: number,
  cqBase: number,
  lBase: number,
  rbBase: number,
  rand: () => number,
  hasJump: boolean
): TempPoint[] {
  const temps = Array.from({ length: 30 }, (_, i) => -60 + i * 5);
  const jumpIdx = hasJump ? 14 + Math.floor(rand() * 6) : -1;
  return temps.map((t, idx) => {
    const dt = t - 25;
    const poly = a0 + a1 * dt + a2 * dt * dt + a3 * dt * dt * dt;
    const noise = gaussianRandom(rand, 0, 0.14);
    const jump = idx === jumpIdx ? (rand() > 0.5 ? 1.85 : -1.75) : 0;
    const fPpm = poly + noise + jump;
    const rOhm = Math.max(
      0.5,
      rBase * (1 + 0.0022 * dt + 0.00004 * dt * dt) + (idx === jumpIdx ? 1.2 : 0) + gaussianRandom(rand, 0, 0.05)
    );
    return {
      temp: t,
      fPpm,
      flPpm: fPpm + 1.45 + gaussianRandom(rand, 0, 0.05),
      rOhm,
      qK: Math.max(15, qBase * (1 - 0.0008 * Math.abs(dt)) + gaussianRandom(rand, 0, 1.2)),
      c0Pf: Math.max(0.5, c0Base + 0.0015 * dt + gaussianRandom(rand, 0, 0.01)),
      cqFf: Math.max(0.5, cqBase + 0.002 * dt + gaussianRandom(rand, 0, 0.03)),
      lMh: Math.max(0.2, lBase + gaussianRandom(rand, 0, 0.002)),
      rbOhm: Math.max(2, rbBase + 0.03 * dt + gaussianRandom(rand, 0, 0.2)),
    };
  });
}

export function buildSeededMeasurements(): ResonatorRecord[] {
  const records: ResonatorRecord[] = [];
  let nextId = 1;

  const batches = [
    { spc: 'Etalon', rtype: 'Etalon', msk: '826-88*', date: '19.11.2026', measureId: 272909, count: 24, slotId: 5, source: 'Основная' as const, fMean: 0.4, fStd: 2.8, rMean: 2.4, rStd: 0.65, qMean: 94, c0Mean: 5.9, c1Mean: 21.4, lMean: 1.06, seed: 101 },
    { spc: 'Etalon', rtype: 'Etalon', msk: '826-88*', date: '18.11.2026', measureId: 272850, count: 24, slotId: 2, source: 'Основная' as const, fMean: 1.9, fStd: 3.4, rMean: 2.7, rStd: 0.75, qMean: 90, c0Mean: 5.88, c1Mean: 21.2, lMean: 1.06, seed: 102 },
    { spc: 'Etalon', rtype: 'Etalon', msk: '826-89*', date: '17.11.2026', measureId: 272811, count: 20, slotId: 5, source: 'Основная' as const, fMean: -0.6, fStd: 2.3, rMean: 2.2, rStd: 0.52, qMean: 98, c0Mean: 5.92, c1Mean: 21.5, lMean: 1.05, seed: 103 },
    { spc: 'ГК-156-П-10М', rtype: 'ГК-156-П', msk: '26-6130*', date: '19.11.2026', measureId: 273015, count: 28, slotId: 5, source: 'Основная' as const, fMean: 0.8, fStd: 2.6, rMean: 18.2, rStd: 4.1, qMean: 112, c0Mean: 3.15, c1Mean: 12.1, lMean: 22.4, seed: 201 },
    { spc: 'ГК-156-П-10М', rtype: 'ГК-156-П', msk: '26-6142*', date: '16.11.2026', measureId: 272740, count: 26, slotId: 5, source: 'Основная' as const, fMean: -1.1, fStd: 2.9, rMean: 19.6, rStd: 4.8, qMean: 108, c0Mean: 3.18, c1Mean: 12.3, lMean: 22.1, seed: 202 },
    { spc: 'ГК-156-П-10М', rtype: 'ГК-156-П', msk: '26-6142*', date: '15.11.2026', measureId: 272701, count: 26, slotId: 3, source: 'Основная' as const, fMean: -0.5, fStd: 3.2, rMean: 20.1, rStd: 5.0, qMean: 106, c0Mean: 3.18, c1Mean: 12.2, lMean: 22.1, seed: 203 },
    { spc: 'ГК-156-П-10М', rtype: 'ГК-156-П', msk: '26-6105*', date: '11.11.2026', measureId: 272510, count: 18, slotId: 1, source: 'Временная' as const, fMean: 2.4, fStd: 3.9, rMean: 22.5, rStd: 5.6, qMean: 99, c0Mean: 3.12, c1Mean: 11.9, lMean: 22.6, seed: 204 },
    { spc: 'РК-409-20М-А', rtype: 'РК-409', msk: '25-9014*', date: '18.11.2026', measureId: 272899, count: 22, slotId: 5, source: 'Основная' as const, fMean: 0.3, fStd: 1.7, rMean: 13.4, rStd: 2.9, qMean: 128, c0Mean: 3.85, c1Mean: 15.2, lMean: 4.9, seed: 301 },
    { spc: 'РК-409-20М-Б', rtype: 'РК-409', msk: '25-8840*', date: '17.11.2026', measureId: 272830, count: 22, slotId: 5, source: 'Основная' as const, fMean: 0.1, fStd: 1.8, rMean: 13.8, rStd: 3.1, qMean: 124, c0Mean: 3.82, c1Mean: 15.0, lMean: 5.0, seed: 302 },
    { spc: 'РК-320-РТ-10М', rtype: 'РК-320-РТ', msk: '26-7102*', date: '14.11.2026', measureId: 272604, count: 16, slotId: 5, source: 'Архивная' as const, fMean: 0.2, fStd: 1.2, rMean: 24.5, rStd: 4.5, qMean: 265, c0Mean: 4.4, c1Mean: 1.45, lMean: 142.0, seed: 401 },
  ];

  const slotMap = Object.fromEntries(MEASURE_SLOTS.map((s) => [s.id, s.name]));

  for (const b of batches) {
    const rand = seededRandom(b.seed);
    const spec = INITIAL_SPECS.find((s) => s.name === b.spc)!;
    for (let i = 0; i < b.count; i++) {
      const fr = gaussianRandom(rand, b.fMean, b.fStd);
      const r = Math.max(0.5, gaussianRandom(rand, b.rMean, b.rStd));
      const q = Math.max(25, gaussianRandom(rand, b.qMean, 14));
      const c0 = Math.max(1.2, gaussianRandom(rand, b.c0Mean, 0.28));
      const c1 = Math.max(0.5, gaussianRandom(rand, b.c1Mean, 1.1));
      const l1 = Math.max(0.5, gaussianRandom(rand, b.lMean, 0.05 * b.lMean));
      const rb = Math.max(3, r * (3.5 + rand() * 3.0));
      const rcRb = r / rb;
      const hasJump = rand() < 0.08;
      const a0 = fr;
      const a1 = gaussianRandom(rand, -0.4, 0.04);
      const a2 = gaussianRandom(rand, -0.0075, 0.0004);
      const a3 = gaussianRandom(rand, 0.000098, 0.000004);
      const tempCurve = buildTempCurve(a0, a1, a2, a3, r, q, c0, c1, l1, rb, rand, hasJump);

      const fVals = tempCurve.map((p) => p.fPpm);
      const fMax = Math.max(...fVals);
      const fMin = Math.min(...fVals);
      const fptp = fMax - fMin;
      const mono = hasJump ? 1.85 : Math.abs(gaussianRandom(rand, 0.32, 0.14));
      const monoT = hasJump ? 20 : 25 + Math.round((rand() - 0.5) * 40);

      let status: 'Годен' | 'Брак' = 'Годен';
      let defectCode: string | undefined;
      if (spec.norms.Fr?.use && ((spec.norms.Fr.min !== null && fr < spec.norms.Fr.min) || (spec.norms.Fr.max !== null && fr > spec.norms.Fr.max))) {
        status = 'Брак';
        defectCode = spec.norms.Fr.code;
      } else if (spec.norms.R?.use && spec.norms.R.max !== null && r > spec.norms.R.max) {
        status = 'Брак';
        defectCode = spec.norms.R.code;
      } else if (spec.norms.Mono?.use && spec.norms.Mono.max !== null && mono > spec.norms.Mono.max) {
        status = 'Брак';
        defectCode = spec.norms.Mono.code;
      }

      records.push({
        id: nextId++,
        measureId: b.measureId,
        source: b.source,
        slotId: b.slotId,
        slotName: slotMap[b.slotId] ?? 'ПСИ',
        resonatorType: b.rtype,
        spc: b.spc,
        msk: b.msk,
        date: b.date,
        nRaw: `${b.msk.replace('*', '')}-${String(i + 1).padStart(3, '0')}`,
        position: i + 1,
        Fr: Number(fr.toFixed(3)),
        Fs: Number((fr - 0.18).toFixed(3)),
        FL: Number((fr + 1.45).toFixed(3)),
        R: Number(r.toFixed(3)),
        C0: Number(c0.toFixed(3)),
        C1: Number(c1.toFixed(3)),
        L1: Number(l1.toFixed(4)),
        Q: Number(q.toFixed(1)),
        Fmax: Number(fMax.toFixed(3)),
        Fmin: Number(fMin.toFixed(3)),
        Fptp: Number(fptp.toFixed(3)),
        Mono: Number(mono.toFixed(3)),
        MonoT: monoT,
        Slope: Number(a1.toFixed(4)),
        TurnOver: Number((25.4 + gaussianRandom(rand, 0, 0.8)).toFixed(2)),
        Rb: Number(rb.toFixed(2)),
        RcRb: Number(rcRb.toFixed(4)),
        Spur: Number((rand() < 0.15 ? 2.1 + rand() * 2.5 : 0).toFixed(2)),
        status,
        defectCode,
        tempCurve,
      });
    }
  }

  return records;
}

/**
 * Parse the real /assets/debug_data_before_mask.csv shipped in the repository
 * into ResonatorRecord[] so users can analyze the authentic 50 Etalon resonators!
 */
export async function loadDebugCsvResonators(): Promise<ResonatorRecord[]> {
  try {
    const resp = await fetch('/assets/debug_data_before_mask.csv');
    if (!resp.ok) return [];
    const text = await resp.text();
    const lines = text.trim().split(/\r?\n/);
    if (lines.length < 2) return [];

    // Parse CSV respecting quoted headers like "ABS(Fmax, Fmin)"
    const splitCsvLine = (line: string): string[] => {
      const out: string[] = [];
      let cur = '';
      let inQ = false;
      for (let i = 0; i < line.length; i++) {
        const ch = line[i];
        if (ch === '"') {
          inQ = !inQ;
        } else if (ch === ',' && !inQ) {
          out.push(cur);
          cur = '';
        } else {
          cur += ch;
        }
      }
      out.push(cur);
      return out;
    };

    const headers = splitCsvLine(lines[0]);
    const idxMap: Record<string, number> = {};
    headers.forEach((h, i) => {
      idxMap[h.trim()] = i;
    });

    const num = (cols: string[], name: string, fallback = 0): number => {
      const idx = idxMap[name];
      if (idx === undefined) return fallback;
      const v = parseFloat(cols[idx]);
      return Number.isFinite(v) ? v : fallback;
    };

    const temps = Array.from({ length: 30 }, (_, i) => -60 + i * 5);
    const out: ResonatorRecord[] = [];
    const rand = seededRandom(777);

    for (let li = 1; li < lines.length; li++) {
      const cols = splitCsvLine(lines[li]);
      if (cols.length < 10) continue;
      const pos = li;
      const a0 = num(cols, 'A0', 12);
      const a1 = num(cols, 'A1', -0.4);
      const a2 = num(cols, 'A2', -0.0075);
      const a3 = num(cols, 'A3', 0.000097);
      const fr = num(cols, 'F', 0);
      const r = num(cols, 'R', 2.5);
      const c0 = num(cols, 'C0', 5.9);
      const c1 = num(cols, 'C1', 21.0);
      const l1 = num(cols, 'L', 1.05);
      const q = num(cols, 'Q', 90);
      const fMax = num(cols, 'Fmax', 18);
      const fMin = num(cols, 'Fmin', -18);
      const fptp = num(cols, 'Fptp', fMax - fMin);
      const mono = num(cols, 'Mono', 0.3);
      const monoT = num(cols, 'MonoT', 25);
      const slope = num(cols, 'Slope', -0.58);
      const turnOver = num(cols, 'TurnOver_1', 25.4);
      const rb = num(cols, 'Rb', 15);
      const rcRb = num(cols, 'Rc_Rb', 0.16);
      const spur = num(cols, 'Spur', 0);

      const tempCurve: TempPoint[] = temps.map((t) => {
        const dt = t - 25;
        const poly = a0 + a1 * dt + a2 * dt * dt + a3 * dt * dt * dt - a0 + fr;
        const jitter = gaussianRandom(rand, 0, 0.08);
        const fVal = t === Math.round(monoT / 5) * 5 ? poly + mono : poly + jitter;
        return {
          temp: t,
          fPpm: Number(fVal.toFixed(3)),
          flPpm: Number((fVal + 1.4).toFixed(3)),
          rOhm: Number((r * (1 + 0.002 * dt + 0.00003 * dt * dt)).toFixed(3)),
          qK: Number((q * (1 - 0.0006 * Math.abs(dt))).toFixed(1)),
          c0Pf: Number((c0 + 0.0012 * dt).toFixed(3)),
          cqFf: Number((c1 + 0.002 * dt).toFixed(3)),
          lMh: Number(l1.toFixed(4)),
          rbOhm: Number((rb + 0.02 * dt).toFixed(2)),
        };
      });

      const bad = Math.abs(fr) > 10 || r > 5 || Math.abs(mono) > 1.5;
      out.push({
        id: 10000 + li,
        measureId: 272999,
        source: 'Основная',
        slotId: 5,
        slotName: 'ПСИ',
        resonatorType: 'Etalon',
        spc: 'Etalon',
        msk: 'CSV-debug-mask',
        date: '19.11.2026',
        nRaw: `ET-${String(pos).padStart(3, '0')}`,
        position: pos,
        Fr: Number(fr.toFixed(3)),
        Fs: Number(num(cols, 'Fs_ppm', fr).toFixed(3)),
        FL: Number((fr + 1.45).toFixed(3)),
        R: Number(r.toFixed(3)),
        C0: Number(c0.toFixed(3)),
        C1: Number(c1.toFixed(3)),
        L1: Number(l1.toFixed(4)),
        Q: Number(q.toFixed(1)),
        Fmax: Number(fMax.toFixed(3)),
        Fmin: Number(fMin.toFixed(3)),
        Fptp: Number(fptp.toFixed(3)),
        Mono: Number(mono.toFixed(3)),
        MonoT: monoT,
        Slope: Number(slope.toFixed(4)),
        TurnOver: Number(turnOver.toFixed(2)),
        Rb: Number(rb.toFixed(2)),
        RcRb: Number(rcRb.toFixed(4)),
        Spur: Number(spur.toFixed(2)),
        status: bad ? 'Брак' : 'Годен',
        defectCode: bad ? (Math.abs(fr) > 10 ? 'F01' : r > 5 ? 'R01' : 'M01') : undefined,
        tempCurve,
      });
    }
    return out;
  } catch {
    return [];
  }
}

export function buildPairPoolFromRecords(records: ResonatorRecord[]): PairPoolItem[] {
  return records
    .filter((r) => r.status === 'Годен' && r.slotId === 5)
    .map((r) => ({
      id: r.id,
      measureId: r.measureId,
      nNormalized: r.nRaw,
      spc: r.spc,
      msk: r.msk,
      fValue: r.Fr,
      rValue: r.R,
      status: 'free' as const,
    }));
}

export const INITIAL_PROTOCOLS: ProtocolRecord[] = [
  {
    id: 101,
    title: 'Протокол ПСИ № 2026-826/88',
    spc: 'Etalon',
    msk: '826-88*',
    date: '19.11.2026',
    customer: 'АО «Морион» (ОТК)',
    tu: 'АДЯИ.433510.001ТУ',
    batch: 'Партия 826-88',
    operator: 'Петрова Е.С.',
    totalCount: 24,
    passCount: 21,
    failCount: 3,
    resonatorIds: Array.from({ length: 24 }, (_, i) => i + 1),
    notes: 'Измерение проведено на установке KH7700 в диапазоне -60..+85 °C.',
  },
  {
    id: 102,
    title: 'Протокол ПСИ № 2026-6130',
    spc: 'ГК-156-П-10М',
    msk: '26-6130*',
    date: '19.11.2026',
    customer: 'Внешний заказчик',
    tu: 'АДЯИ.433512.156ТУ',
    batch: 'Партия 26-6130',
    operator: 'Иванов А.В.',
    totalCount: 28,
    passCount: 26,
    failCount: 2,
    resonatorIds: Array.from({ length: 28 }, (_, i) => i + 69),
    notes: 'Выборка прошла термоциклирование и контроль нежелательных резонансов.',
  },
];

export const DOC_ARTICLES: DocArticle[] = [
  {
    slug: 'dashboard/overview',
    section: 'Статистика (DashBoard)',
    title: 'Обзор и работа со статистикой',
    content: `Модуль DashBoard предназначен для статистического анализа партий (МСК) по слотам измерений (Входной контроль, После настройки, После ТЦ, Герметизация, ПСИ).

Порядок работы:
1. В левой панели «Выбор номенклатуры» выберите тип резонатора, номинал или конкретную спецификацию.
2. В панели «Выбор МСК» отметьте одну или несколько партий (можно использовать «Последние N»).
3. В центральной панели «Фильтр» выберите параметр (Fr, Fs, FL, R, C0, C1, L1, Q) и сверьтесь с таблицей норм спецификации.
4. В правой панели строится график плотности вероятности (KDE по правилу Сильвермана) с границами допуска.
5. Включите «Удалить аномальные» для отсечения выбросов по правилу 1.5×IQR.`,
  },
  {
    slug: 'graph/overview',
    section: 'Графики резонаторов',
    title: 'Анализ ТЧХ и расчёт монотонности',
    content: `Модуль «Графики резонаторов» строит температурные характеристики F(T), FL(T), R(T), Q(T), C0(T), Rb(T) и вычисляет МНК-аппроксимацию полиномом 2–5 степени.

Основные метрики:
- Монотонность (Mono): максимальное отклонение измеренных узлов от полинома внутри интервала [A, B] (по умолчанию граничные точки исключаются).
- Скачки (Jump+ / Jump−): перпендикулярное расстояние от точек до кривой P(T): d = (y − P(x)) / √(1 + P'(x)²).
- Экстремумы (Tmax, Tmin): локальные максимумы и минимумы полинома на [A, B].

Доступна загрузка эталонной выборки из debug_data_before_mask.csv (50 резонаторов).`,
  },
  {
    slug: 'spec_editor/overview',
    section: 'Редактор спецификаций',
    title: 'Просмотр и редактирование спецификаций',
    content: `Редактор спецификаций позволяет управлять таблицей норм и параметров резонаторов.

Возможности:
- Поиск по названию, коду и типу резонатора.
- Просмотр и редактирование по вкладкам: Основное, Параметры НУ, Параметры ТЧХ, Допуска, Нежелательные резонансы, Опции вывода.
- Создание новой спецификации или клонирование существующей.
- Мягкое удаление в корзину и восстановление.
- Ведение журнала изменений с фиксацией пользователя и времени.`,
  },
  {
    slug: 'pairs/overview',
    section: 'Формирование пар',
    title: 'Алгоритм подбора пар резонаторов',
    content: `Модуль подбора пар сопоставляет свободные резонаторы из пула между двумя спецификациями (Spec 1 и Spec 2).

Логика фильтрации:
- По частоте: signed_delta = F1 − F2; deviation = signed_delta − target_delta_f. Пара проходит, если |deviation| ≤ dFmax.
- По сопротивлению: |R1 − R2| ≤ dRmax.
- Режимы отбора: «min_diff» (минимальное суммарное отклонение по матрице оценок) или «max_count» (максимальное количество пар).`,
  },
  {
    slug: 'freq/overview',
    section: 'Установки (Ч3-85/6 и РТ)',
    title: 'Измерение частоты Ч3-85/6 и стенд РТ',
    content: `Расчётный движок Ч3-85/6 вычисляет отклонение частоты в ppm от номинала (to_ppm), локальные невязки относительно полинома (calc_residuals_ppm), монотонность и выбросы выше порога.

В веб-версии аппаратные драйверы (PyVISA, COM-порты, VNA Обзор-304, релейные модули, локальная MySQL/MSSQL БД) работают в режиме интерактивной симуляции с сохранением всех математических алгоритмов обработки.`,
  },
];
