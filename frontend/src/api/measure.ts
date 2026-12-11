/** Клиент модуля «Измерения»: /api/measure/* (issue #19/#20). */

import { apiGet, apiPost } from './client';
import { TchxResonator } from './tchx';

/** Условия приёмки результата Ч3-85/6 (FrequencyMeasure/config.py). */
export interface FreqAcceptance {
  maxPpm: number;
  minPpm: number;
  maxMonotonicityPpm: number;
  outlierThresholdPpm: number;
  latestPpm: number;
  inPpmRange: boolean;
  monotonicityOk: boolean;
  outliersOk: boolean;
  passed: boolean;
}

export interface FreqConfig {
  device: { resource: string; baudrate: number; gateTime: number; timeoutMs: number; pollInterval: number };
  measurement: { epsilon: number; epsilonWindow: number; minDuration: number; maxDuration: number; minFrequency: number; signalStableTime: number };
  acceptance: Omit<FreqAcceptance, 'latestPpm' | 'inPpmRange' | 'monotonicityOk' | 'outliersOk' | 'passed'>;
}

export interface FreqTableRow {
  index: number;
  freqHz: number;
  ppm: number;
  residualPpm: number;
  outlier: boolean;
}

export interface FreqAnalyzeResult {
  count: number;
  nominalHz: number;
  window: number;
  polyDeg: number;
  thresholdPpm: number;
  ppm: number[];
  residualsPpm: number[];
  monotonicityPpm: number;
  outlierPpm: number;
  outlierCount: number;
  latestPpm: number;
  latestHz: number;
  acceptance: FreqAcceptance;
  table: FreqTableRow[];
}

export interface RtParams {
  iMax: number;
  iUst: number;
  uUst1: number;
  dfTime1Ppm: number;
}

export interface RtParamsResult {
  spec: string;
  params: RtParams;
  hasRt: boolean;
}

export interface RtPoint {
  t: number;
  dfPpm: number;
  iMa: number;
  uV: number;
}

export interface RtRunResult {
  spec: string;
  params: RtParams;
  durationMin: number;
  stepMin: number;
  points: RtPoint[];
  stableMin: number | null;
  uom: { df: string; i: string; u: string; t: string };
}

export interface VirtualSettings {
  variance: {
    maxDeltaPercent: number;
    maxDeltaAbsolute: number;
    useAbsolute: boolean;
    preserveStatus: boolean;
    maxAttempts: number;
  };
  lastUsed: {
    spc: string;
    msk: string;
    onlyGood: boolean;
    machineType: string;
    machineSn: string;
  };
}

export interface VirtualCreateResult {
  ok: boolean;
  msk: string;
  measureId: number;
  spec: string;
  count: number;
  stats: { total: number; pass: number; fail: number };
  resonators: { id: number; n: string; Fr: number; R: number; status: string }[];
}

export interface TempProfileDto {
  id: number;
  name: string;
  description: string;
  points: number[];
}

export interface TempCorrectResult {
  measureId: number;
  n: string;
  param: string;
  temps: number[];
  values: number[];
  corrected: number[];
  outliers: number[];
  median: number;
  sigma: number;
  threshold: number | null;
  degree: number;
  smooth: boolean;
}

export interface ElecSession {
  measureId: number;
  spc: string;
  msk: string;
  date: string;
  slotName: string;
  machine: string;
  total: number;
  pass: number;
}

export const measureApi = {
  /** Параметры приёмки и опроса Ч3-85/6. */
  freqConfig: (): Promise<FreqConfig> => apiGet('/api/measure/freq/config'),

  /** Симуляция кривой выбега частоты (режим без прибора). */
  freqSimulate: (body: {
    nominalHz: number;
    count?: number;
    driftPpm?: number;
    noisePpm?: number;
    glitch?: boolean;
    seed?: number | null;
  }): Promise<{ nominalHz: number; count: number; samples: number[] }> =>
    apiPost('/api/measure/freq/simulate', body),

  /** Невязки, монотонность, выбросы, приёмка (расчёт на backend). */
  freqAnalyze: (body: {
    samples: number[];
    nominalHz: number;
    window?: number;
    polyDeg?: number;
    thresholdPpm?: number;
  }): Promise<FreqAnalyzeResult> => apiPost('/api/measure/freq/analyze', body),

  /** Параметры стенда РТ из спецификации (Imax/Iust/Uust_1/DF_Time_1). */
  rtParams: (spec: string): Promise<RtParamsResult> =>
    apiGet(`/api/measure/rt/params?spec=${encodeURIComponent(spec)}`),

  /** Прогон на стенде РТ: переходные кривые ΔF(t), I(t), U(t). */
  rtRun: (body: { spec: string; durationMin?: number; stepMin?: number }): Promise<RtRunResult> =>
    apiPost('/api/measure/rt/run', body),

  /** Настройки генерации по умолчанию (virtual_settings.json). */
  virtualSettings: (): Promise<VirtualSettings> => apiGet('/api/measure/virtual/settings'),

  /** Сформировать виртуальный замер и записать в psidata (Virtual_Data=1). */
  virtualCreate: (body: {
    spc: string;
    msk: string;
    count: number;
    maxDeltaPercent?: number;
    maxDeltaAbsolute?: number;
    useAbsolute?: boolean;
    preserveStatus?: boolean;
    maxAttempts?: number;
  }): Promise<VirtualCreateResult> => apiPost('/api/measure/virtual/create', body),

  /** Температурные профили ПСИ (temperatureprofile + profiledata). */
  tempProfiles: (): Promise<{ count: number; profiles: TempProfileDto[] }> =>
    apiGet('/api/measure/temp/profiles'),

  /** MAD-детекция выбросов и полиномиальное заполнение кривой ТЧХ. */
  tempCorrect: (body: {
    measureId: number;
    n: string;
    param?: string;
    degree?: number | null;
    smooth?: boolean;
  }): Promise<TempCorrectResult> => apiPost('/api/measure/temp/correct', body),

  /** Сессии замеров электрических параметров (KH7700/TCH2200/Saunders). */
  elecSessions: (): Promise<{ count: number; sessions: ElecSession[] }> =>
    apiGet('/api/measure/elec/sessions'),

  /** Резонаторы с кривыми ТЧХ (для панели коррекции выбросов). */
  resonators: (spc = '', msk = '', source = ''): Promise<{ count: number; resonators: TchxResonator[] }> => {
    const p = new URLSearchParams({ spc, msk, source });
    return apiGet(`/api/tchx/resonators?${p.toString()}`);
  },
};
