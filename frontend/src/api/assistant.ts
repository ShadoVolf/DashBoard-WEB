/** Клиент ассистента: REST-дубль диалога + WebSocket-канал (issue #21). */

import { apiDelete, apiGet, apiPost } from './client';
import { ModuleId } from '../types/morion';

/** Ответ ассистента: текст + опциональное действие навигации. */
export interface AssistantReply {
  reply: string;
  intent: string | null;
  source: 'navigation' | 'parser' | 'llm' | 'unknown' | 'empty' | string;
  navigate?: ModuleId;
  protocolPdfUrl?: string;
  curves?: { id: number; n: string; points: [number, number][] }[];
}

/** Запись журнала операций сессии (серверный, с логинами пользователей). */
export interface OpsLogEntry {
  id: number;
  time: string;
  user: string;
  module: string;
  level: 'info' | 'warn' | 'error' | 'success';
  message: string;
}

export const assistantApi = {
  /** REST-дубль диалога (используется как фолбэк при недоступном WS). */
  ask: (text: string): Promise<AssistantReply> => apiPost('/api/assistant/ask', { text }),

  /** Серверный журнал операций сессии (читает ConsoleDrawer). */
  opsLog: (limit = 200): Promise<{ count: number; log: OpsLogEntry[] }> =>
    apiGet(`/api/assistant/ops-log?limit=${limit}`),

  /** Очистить серверный журнал. */
  clearOpsLog: (): Promise<{ ok: boolean; cleared: number }> => apiDelete('/api/assistant/ops-log'),
};

/** URL WebSocket-канала диалога (учёт https/wss и vite-прокси в dev). */
export function assistantWsUrl(): string {
  const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
  return `${proto}://${window.location.host}/api/assistant/ws`;
}
