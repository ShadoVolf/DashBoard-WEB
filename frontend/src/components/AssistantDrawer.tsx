import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Bot, Send, X } from 'lucide-react';
import { ModuleId } from '../types/morion';
import { AssistantReply, assistantApi, assistantWsUrl } from '../api/assistant';

interface AssistantDrawerProps {
  onClose: () => void;
  onNavigate: (m: ModuleId) => void;
}

interface ChatMsg {
  id: number;
  sender: 'user' | 'bot';
  text: string;
}

const GREETING =
  'Командный ассистент MORION готов. Доступны команды: «открой статистику», «открой графики», ' +
  '«открой архив», «протоколы», «спецификации», «пары», «ч3-85/6», «справка», «сводка по базе», ' +
  '«статистика мск 456», «помощь».';

/** Панель ассистента: диалог через WebSocket /api/assistant/ws с REST-фолбэком.
 *  Навигационные ответы переключают модуль (onNavigate). */
export const AssistantDrawer: React.FC<AssistantDrawerProps> = ({ onClose, onNavigate }) => {
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState<ChatMsg[]>([
    { id: 1, sender: 'bot', text: GREETING },
  ]);
  const [wsOnline, setWsOnline] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);
  const nextId = useRef(2);

  const push = useCallback((sender: 'user' | 'bot', text: string) => {
    setMessages((prev) => [...prev, { id: nextId.current++, sender, text }]);
  }, []);

  const handleResult = useCallback(
    (result: AssistantReply) => {
      push('bot', result.reply);
      if (result.navigate) onNavigate(result.navigate);
      if (result.protocolPdfUrl) {
        window.open(result.protocolPdfUrl, '_blank', 'noopener');
      }
    },
    [onNavigate, push]
  );

  // WebSocket-канал диалога (паттерн RoketBot webapp.py /ws)
  useEffect(() => {
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(assistantWsUrl());
    } catch {
      setWsOnline(false);
      return;
    }
    wsRef.current = ws;
    ws.onopen = () => setWsOnline(true);
    ws.onclose = () => setWsOnline(false);
    ws.onerror = () => setWsOnline(false);
    ws.onmessage = (event) => {
      try {
        const msg = JSON.parse(event.data as string);
        if (msg.type === 'reply' && msg.payload) handleResult(msg.payload as AssistantReply);
        if (msg.type === 'error' && msg.payload?.detail) push('bot', `[Ошибка] ${msg.payload.detail}`);
      } catch {
        // не-JSON ответ игнорируем
      }
    };
    return () => {
      ws?.close();
      wsRef.current = null;
    };
  }, [handleResult, push]);

  const send = async (raw: string) => {
    const text = raw.trim();
    if (!text) return;
    push('user', text);
    setInput('');
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ text }));
    } else {
      // REST-фолбэк (POST /api/assistant/ask)
      try {
        const result = await assistantApi.ask(text);
        handleResult(result);
      } catch (e) {
        push('bot', `[Ошибка] ${(e as Error).message}`);
      }
    }
  };

  return (
    <aside className="no-print w-80 shrink-0 bg-[#212121] border-r border-[#3d3d3d] flex flex-col h-full">
      <div className="bg-[#2c2538] px-3 py-2 border-b border-[#3e3450] flex items-center justify-between">
        <div className="flex items-center gap-2 text-xs font-semibold text-[#e6ccff]">
          <Bot className="w-4 h-4 text-[#cc99ff]" />
          <span>Ассистент комплекса</span>
          <span
            className={`w-1.5 h-1.5 rounded-full ${wsOnline ? 'bg-[#38bd71]' : 'bg-[#f0c05a]'}`}
            title={wsOnline ? 'WebSocket-канал активен' : 'REST-режим (WebSocket недоступен)'}
          />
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
          {['Сводка по базе', 'Графики', 'Пары', 'Спецификации', 'помощь'].map((cmd) => (
            <button
              key={cmd}
              type="button"
              onClick={() => void send(cmd)}
              className="text-[10px] px-2 py-0.5 rounded bg-[#2d2d2d] hover:bg-[#3a3a3a] border border-[#424242] text-[#c8c8c8] cursor-pointer"
            >
              {cmd}
            </button>
          ))}
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void send(input);
          }}
          className="flex gap-1.5"
        >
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
