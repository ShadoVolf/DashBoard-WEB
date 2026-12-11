import React, { useState } from 'react';
import { Bot, Send, X } from 'lucide-react';
import { ModuleId, ResonatorRecord, Specification } from '../types/morion';

interface AssistantDrawerProps {
  onClose: () => void;
  onNavigate: (m: ModuleId) => void;
  records: ResonatorRecord[];
  specs: Specification[];
}

interface ChatMsg {
  id: number;
  sender: 'user' | 'bot';
  text: string;
}

export const AssistantDrawer: React.FC<AssistantDrawerProps> = ({
  onClose,
  onNavigate,
  records,
  specs,
}) => {
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState<ChatMsg[]>([
    {
      id: 1,
      sender: 'bot',
      text: 'Командный ассистент MORION готов. Доступны команды: «открой статистику», «открой графики», «открой архив», «протоколы», «спецификации», «пары», «ч3-85/6», «справка», «сводка по базе».',
    },
  ]);

  const handleSend = (e: React.FormEvent) => {
    e.preventDefault();
    const raw = input.trim();
    if (!raw) return;
    const q = raw.toLowerCase();

    let reply = '';
    if (q.includes('стат') || q.includes('dashboard') || q.includes('дашборд')) {
      onNavigate('dashboard');
      reply = 'Открываю модуль «Статистика — DashBoard».';
    } else if (q.includes('график') || q.includes('тчх') || q.includes('монотонно')) {
      onNavigate('graph');
      reply = 'Открываю модуль «Графики резонаторов» (ТЧХ, полином и монотонность).';
    } else if (q.includes('архив')) {
      onNavigate('archive');
      reply = 'Открываю модуль «Архив БД» с каскадным фильтром.';
    } else if (q.includes('протокол')) {
      onNavigate('protocols');
      reply = 'Открываю модуль «Протоколы».';
    } else if (q.includes('спец')) {
      onNavigate('spec_editor');
      reply = `Открываю «Редактор спецификаций». Активных спецификаций: ${specs.filter((s) => !s.deleted).length}.`;
    } else if (q.includes('пар')) {
      onNavigate('pairs');
      reply = 'Открываю утилиту «Формирование пар резонаторов».';
    } else if (q.includes('ч3') || q.includes('частот')) {
      onNavigate('freq_measure');
      reply = 'Открываю установку «Измерение частоты Ч3-85/6».';
    } else if (q.includes('рт')) {
      onNavigate('rt_stand');
      reply = 'Открываю «Стенд измерения параметров РТ».';
    } else if (q.includes('виртуал')) {
      onNavigate('virtual_measure');
      reply = 'Открываю «Виртуальный замер».';
    } else if (q.includes('справ') || q.includes('документ')) {
      onNavigate('documentation');
      reply = 'Открываю встроенную «Документацию».';
    } else if (q.includes('сводк') || q.includes('баз') || q.includes('годн')) {
      const total = records.length;
      const pass = records.filter((r) => r.status === 'Годен').length;
      const pct = total > 0 ? ((pass / total) * 100).toFixed(1) : '0.0';
      const mskCount = new Set(records.map((r) => r.msk)).size;
      reply = `Сводка по текущей БД: записей ${total}, МСК ${mskCount}, спецификаций ${specs.length}. Годных: ${pass} (${pct}%).`;
    } else {
      reply =
        'Команда не распознана. Попробуйте: «открой графики», «открой архив», «спецификации», «подбор пар», «сводка по базе».';
    }

    setMessages((prev) => [
      ...prev,
      { id: Date.now(), sender: 'user', text: raw },
      { id: Date.now() + 1, sender: 'bot', text: reply },
    ]);
    setInput('');
  };

  return (
    <aside className="no-print w-80 shrink-0 bg-[#212121] border-r border-[#3d3d3d] flex flex-col h-full">
      <div className="bg-[#2c2538] px-3 py-2 border-b border-[#3e3450] flex items-center justify-between">
        <div className="flex items-center gap-2 text-xs font-semibold text-[#e6ccff]">
          <Bot className="w-4 h-4 text-[#cc99ff]" />
          <span>Ассистент комплекса</span>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="text-[#b8a5cc] hover:text-white cursor-pointer"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-3 space-y-2.5 text-xs">
        {messages.map((m) => (
          <div
            key={m.id}
            className={`p-2.5 rounded border ${
              m.sender === 'user'
                ? 'bg-[#2a3848] border-[#3f556e] text-[#e5f1fc] ml-4'
                : 'bg-[#262626] border-[#383838] text-[#cfcfcf] mr-2'
            }`}
          >
            <div className="text-[10px] uppercase tracking-wider opacity-60 mb-0.5">
              {m.sender === 'user' ? 'Оператор' : 'Ассистент'}
            </div>
            <div className="leading-relaxed whitespace-pre-wrap">{m.text}</div>
          </div>
        ))}
      </div>

      <div className="p-2 border-t border-[#363636] space-y-2">
        <div className="flex flex-wrap gap-1">
          {['Сводка по базе', 'Графики', 'Пары', 'Спецификации'].map((cmd) => (
            <button
              key={cmd}
              type="button"
              onClick={() => setInput(cmd)}
              className="text-[10px] px-2 py-0.5 rounded bg-[#2d2d2d] hover:bg-[#3a3a3a] border border-[#424242] text-[#c8c8c8] cursor-pointer"
            >
              {cmd}
            </button>
          ))}
        </div>
        <form onSubmit={handleSend} className="flex gap-1.5">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Введите команду..."
            className="flex-1 bg-[#191919] border border-[#444] rounded px-2.5 py-1.5 text-xs text-[#e0e0e0] focus:outline-none focus:border-[#cc99ff]"
          />
          <button
            type="submit"
            className="px-2.5 py-1.5 bg-[#cc99ff]/25 hover:bg-[#cc99ff]/40 border border-[#cc99ff]/50 text-[#ebd6ff] rounded cursor-pointer"
          >
            <Send className="w-3.5 h-3.5" />
          </button>
        </form>
      </div>
    </aside>
  );
};
