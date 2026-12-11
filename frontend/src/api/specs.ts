/** Клиент модуля «Спецификации»: /api/specs, /api/spec-log (issue #7/#8). */

import { Specification, SpecLogEntry } from '../types/morion';
import { apiDelete, apiGet, apiPost, apiPut } from './client';

export interface SpecListResult {
  count: number;
  specs: Specification[];
}

export interface SpecLogResult {
  count: number;
  log: SpecLogEntry[];
}

export interface SpecResult {
  ok: boolean;
  spec: Specification;
  changes?: string;
}

export const specsApi = {
  /** Список спецификаций; search с нормализацией имён (порт spec_resolver). */
  list: (search = '', trash = false): Promise<SpecListResult> =>
    apiGet(`/api/specs?search=${encodeURIComponent(search)}&trash=${trash ? 1 : 0}`),

  /** Журнал изменений (specification_log), все записи или по имени. */
  log: (spec?: string): Promise<SpecLogResult> =>
    apiGet(`/api/spec-log?limit=200${spec ? `&spec=${encodeURIComponent(spec)}` : ''}`),

  /** Создание (name уникально, проверка с нормализацией). */
  create: (spec: Specification): Promise<SpecResult> => apiPost('/api/specs', spec),

  /** Обновление по ID: diff попадает в журнал на сервере. */
  update: (spec: Specification): Promise<SpecResult> =>
    apiPut(`/api/specs/${spec.id}`, spec),

  /** Мягкое удаление: снимок в specification_trash + флаг Deleted. */
  trash: (id: number): Promise<SpecResult> => apiDelete(`/api/specs/${id}`),

  /** Восстановление из корзины. */
  restore: (id: number): Promise<SpecResult> => apiPost(`/api/specs/${id}/restore`),

  /** Серверное клонирование (полная копия строки, кроме ID/Name). */
  clone: (id: number, newName: string): Promise<SpecResult> =>
    apiPost(`/api/specs/${id}/clone`, { new_name: newName }),
};
