import React, { useEffect, useState } from 'react';
import { Terminal, Trash2, X, Server } from 'lucide-react';
import { ConsoleEntry } from '../types/morion';
import { assistantApi, OpsLogEntry } from '../api/assistant';

interface ConsoleDrawerProps {
  entries: ConsoleEntry[];
  onClear: () => void;
  onClose: () => void;
}

/** Консоль комплекса: локальные события клиента + серверный журнал операций
 *  (/api/assistant/ops-log, с логинами пользователей — issue #21). */
export const ConsoleDrawer: React.FC<ConsoleDrawerProps> = ({ entries, onClear, onClose }) => {
  const [opsLog, setOpsLog] = useState<OpsLogEntry[]>([]);

  // серверный журнал операций: загрузка при открытии + обновление раз в 15 с
  useEffect(() => {
    let cancelled = false;
    const load = () => {
      assistantApi
        .opsLog(100)
        .then((data) => {
          if (!cancelled) setOpsLog(data.log);
        })
        .catch(() => undefined);
    };
    load();
    const timer = window.setInterval(load, 15000);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, []);

  const levelColor: Record<ConsoleEntry['level'], string> = {
    info: 'text-[#87cefa]',
    warn: 'text-[#f0c05a]',
    error: 'text-[#ff7878]',
    success: 'text-[#38bd71]',
  };

  const handleClear = () => {
    onClear();
    void assistantApi.clearOpsLog().catch(() => undefined);
  };

  return (
    <div className="no-print h-44 shrink-0 bg-[#151515] border-t border-[#424242] flex flex-col">
      <div className="bg-[#252525] px-3 py-1 border-b border-[#383838] flex items-center justify-between">
        <div className="flex items-center gap-2 text-xs text-[#cfcfcf]">
          <Terminal className="w-3.5 h-3.5 text-[#7fffd4]" />
          <span>Консоль комплекса</span>
          <span className="text-[11px] font-mono-tech text-[#888]">
            (локально: {entries.length} · сервер: {opsLog.length})
          </span>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={handleClear}
            className="text-[11px] text-[#aaa] hover:text-white flex items-center gap-1 cursor-pointer"
          >
            <Trash2 className="w-3 h-3" /> Очистить
          </button>
          <button type="button" onClick={onClose} className="text-[#aaa] hover:text-white cursor-pointer">
            <X className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-2 font-mono-tech text-[11px] space-y-0.5">
        {entries.length === 0 && opsLog.length === 0 && (
          <div className="text-[#666]">Журнал пуст.</div>
        )}
        {opsLog.length > 0 && (
          <div className="text-[10px] uppercase tracking-wider text-[#7a9ab5] flex items-center gap-1 pb-0.5">
            <Server className="w-3 h-3" /> Журнал операций (сервер, с логином)
          </div>
        )}
        {opsLog.map((e) => (
          <div key={`srv-${e.id}`} className="flex gap-2 leading-snug">
            <span className="text-[#6c6c6c] shrink-0">[{e.time}]</span>
            <span className="text-[#9e9e9e] shrink-0">[{e.user}]</span>
            <span className="text-[#8a8a8a] shrink-0">[{e.module}]</span>
            <span className={levelColor[e.level]}>{e.message}</span>
          </div>
        ))}
        {entries.length > 0 && (
          <div className="text-[10px] uppercase tracking-wider text-[#7a9ab5] pt-1 pb-0.5">
            События сессии (клиент)
          </div>
        )}
        {entries.map((e) => (
          <div key={e.id} className="flex gap-2 leading-snug">
            <span className="text-[#6c6c6c] shrink-0">[{e.time}]</span>
            <span className="text-[#9e9e9e] shrink-0">[{e.module}]</span>
            <span className={levelColor[e.level]}>{e.message}</span>
          </div>
        ))}
      </div>
    </div>
  );
};
