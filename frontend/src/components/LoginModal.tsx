import React, { useEffect, useState } from 'react';
import { KeyRound, ScanBarcode, ShieldCheck } from 'lucide-react';
import { UserAccount } from '../types/morion';
import { authApi, ApiUser, LoginUserOption, toAccount } from '../api/auth';

interface LoginModalProps {
  onLogin: (user: UserAccount) => void;
  onError: (message: string) => void;
}

export const LoginModal: React.FC<LoginModalProps> = ({ onLogin, onError }) => {
  const [users, setUsers] = useState<LoginUserOption[]>([]);
  const [selectedName, setSelectedName] = useState('');
  const [password, setPassword] = useState('');
  const [barcode, setBarcode] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  // Список логинов для комбобокса (как в Authorization/Login.py DashBoard_New)
  useEffect(() => {
    authApi
      .users()
      .then((resp) => {
        setUsers(resp.users);
        if (resp.users.length > 0) setSelectedName(resp.users[0].name);
        if (resp.notice) onError(resp.notice);
      })
      .catch((e) => onError(`Сервер недоступен: ${(e as Error).message}`));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const run = async (fn: () => Promise<{ user: ApiUser }>) => {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      const resp = await fn();
      onLogin(toAccount(resp.user));
    } catch (e) {
      setError((e as Error).message || 'Ошибка входа');
    } finally {
      setBusy(false);
    }
  };

  const handlePasswordSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void run(() => authApi.login(selectedName.trim(), password));
  };

  const handleBarcodeSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    void run(() => authApi.loginBarcode(barcode.trim()));
  };

  return (
    <div className="min-h-screen bg-[#191919] flex flex-col items-center justify-center p-4">
      <div className="w-full max-w-md bg-[#212121] border border-[#3e3e3e] rounded shadow-2xl overflow-hidden">
        {/* DearPyGui-style title bar */}
        <div className="bg-[#2b4257] px-3 py-2 flex items-center justify-between border-b border-[#3a3a3a]">
          <div className="flex items-center gap-2">
            <img src="/assets/morion_40.png" alt="Morion" className="w-5 h-5 object-contain" />
            <span className="text-sm font-semibold text-white tracking-wide">
              MORION RESONATORS — Авторизация
            </span>
          </div>
          <span className="text-[11px] font-mono-tech text-[#b8d4ee]">WEB v0.1.0</span>
        </div>

        <div className="p-5 space-y-4">
          <div className="flex items-center gap-3 pb-3 border-b border-[#333]">
            <img
              src="/assets/Morion_logo.png"
              alt="АО Морион"
              className="h-10 object-contain bg-white/90 px-2 py-1 rounded-xs"
            />
            <div className="text-xs text-[#a8a8a8] leading-snug">
              Комплекс статистического анализа, измерений и управления спецификациями
            </div>
          </div>

          <form onSubmit={handlePasswordSubmit} className="space-y-3">
            <div>
              <label className="block text-xs text-[#b8b8b8] mb-1">Пользователь</label>
              <input
                type="text"
                list="morion-users"
                value={selectedName}
                onChange={(e) => setSelectedName(e.target.value)}
                placeholder="Логин или выберите из списка"
                className="w-full bg-[#2b2b2b] border border-[#454545] rounded px-2.5 py-1.5 text-sm text-[#e0e0e0] focus:outline-none focus:border-[#5fa8e6]"
              />
              <datalist id="morion-users">
                {users.map((u) => (
                  <option key={u.name} value={u.name}>
                    {u.displayName} ({u.role})
                  </option>
                ))}
              </datalist>
            </div>

            <div>
              <label className="block text-xs text-[#b8b8b8] mb-1">Пароль</label>
              <div className="flex gap-2">
                <div className="relative flex-1">
                  <KeyRound className="w-3.5 h-3.5 text-[#888] absolute left-2.5 top-2.5" />
                  <input
                    type="password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Пароль"
                    className="w-full bg-[#2b2b2b] border border-[#454545] rounded pl-8 pr-2.5 py-1.5 text-sm text-[#e0e0e0] focus:outline-none focus:border-[#5fa8e6]"
                  />
                </div>
                <button
                  type="submit"
                  disabled={busy}
                  className="px-4 py-1.5 bg-[#3870a8] hover:bg-[#4283c2] text-white text-xs font-medium rounded border border-[#5694cf] transition-colors cursor-pointer disabled:opacity-60 disabled:cursor-not-allowed"
                >
                  {busy ? '…' : 'Войти'}
                </button>
              </div>
            </div>
          </form>

          <form onSubmit={handleBarcodeSubmit} className="pt-2 border-t border-[#323232]">
            <label className="block text-xs text-[#b8b8b8] mb-1">
              Идентификатор (штрих-код пропуска)
            </label>
            <div className="flex gap-2">
              <div className="relative flex-1">
                <ScanBarcode className="w-3.5 h-3.5 text-[#888] absolute left-2.5 top-2.5" />
                <input
                  type="text"
                  value={barcode}
                  onChange={(e) => setBarcode(e.target.value)}
                  placeholder="Пример: 10042, 10085, 10112"
                  className="w-full bg-[#2b2b2b] border border-[#454545] rounded pl-8 pr-2.5 py-1.5 text-sm font-mono-tech text-[#e0e0e0] focus:outline-none focus:border-[#5fa8e6]"
                />
              </div>
              <button
                type="submit"
                disabled={busy}
                className="px-3 py-1.5 bg-[#333333] hover:bg-[#3f3f3f] text-[#d8d8d8] text-xs rounded border border-[#4a4a4a] transition-colors cursor-pointer disabled:opacity-60 disabled:cursor-not-allowed"
              >
                По ID
              </button>
            </div>
          </form>

          {error && (
            <div className="bg-[#5a1e1e] border border-[#a13b3b] text-[#ffcccc] text-xs px-3 py-2 rounded">
              {error}
            </div>
          )}

          <div className="flex items-center justify-between pt-2 border-t border-[#323232] text-[11px] text-[#8a8a8a]">
            <span className="flex items-center gap-1">
              <ShieldCheck className="w-3.5 h-3.5 text-[#38bd71]" />
              Вход по БД либо по WEB_UI_PASSWORD (.env)
            </span>
            <span className="font-mono-tech">DashBoard-WEB</span>
          </div>
        </div>
      </div>
    </div>
  );
};
