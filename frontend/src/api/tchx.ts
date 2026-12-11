/** Клиент модуля «Графики резонаторов»: /api/tchx (issue #11/#12). */

import { apiGet, apiPost } from './client';

/** Резонатор в списке (строка psidata) — совместимо с ResonatorRecord по ключевым полям. */
export interface TchxResonator {
  id: number;
  measureId: number;
  source: 'Основная' | 'Временная' | 'Архивная';
  slotId: number;
  slotName: string;
  spc: string;
  msk: string;
  date: string;
  nRaw: string;
  Fr: number;
  R: number;
  Q: number;
  Mono: number;
  status: 'Годен' | 'Брак';
}

export type CurveParam = 'fPpm' | 'flPpm' | 'rOhm' | 'qK' | 'c0Pf' | 'cqFf' | 'lMh' | 'rbOhm';

export interface MonoResult {
  delta: number;
  tAtMax: number | null;
}

export interface JumpsResult {
  jumpPlus: number;
  tPlus: number | null;
  jumpMinus: number;
  tMinus: number | null;
}

export interface ExtremesResult {
  tMax: number | null;
  tMin: number | null;
}

export interface TchxAnalysis {
  id: number | null;
  nPoints: number;
  coeffs: number[];
  approx: [number, number][];
  mono: MonoResult;
  jumps: JumpsResult;
  extremes: ExtremesResult;
}

export interface AnalyzeQuery {
  /** [{id?, points?}] — точки напрямую или загрузка из БД по id резонатора. */
  curves: { id?: number | null; points?: [number, number][] }[];
  degree: number;
  a: number;
  b: number;
  excludeEdges: boolean;
  approxStep?: number;
  param?: CurveParam;
}

export const tchxApi = {
  /** Список резонаторов с фильтрами источник/спецификация/МСК. */
  resonators: (
    spc: string,
    msk: string,
    source: string
  ): Promise<{ count: number; resonators: TchxResonator[] }> => {
    const p = new URLSearchParams({ spc, msk, source });
    return apiGet(`/api/tchx/resonators?${p.toString()}`);
  },

  /** Точки ТЧХ из psidatatemp для выбранных резонаторов. */
  curves: (
    ids: number[],
    param: CurveParam
  ): Promise<{ param: string; curves: Record<string, [number, number][]> }> =>
    apiGet(`/api/tchx/curves?ids=${ids.join(',')}&param=${param}`),

  /** МНК-аппроксимация 2–5, монотонность, Jump+/Jump−, экстремумы (считает backend). */
  analyze: (q: AnalyzeQuery): Promise<{ degree: number; results: TchxAnalysis[] }> =>
    apiPost('/api/tchx/analyze', q),
};
