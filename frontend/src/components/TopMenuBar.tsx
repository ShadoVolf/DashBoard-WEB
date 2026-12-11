import React, { useEffect, useRef, useState } from 'react';
import { ChevronDown, Terminal, Bot, LogOut, Layers } from 'lucide-react';
import { ModuleId, UserAccount } from '../types/morion';
import { APP_VERSION, UPDATE_DATE } from '../data/mockDatabase';

interface TopMenuBarProps {
  activeModule: ModuleId;
  openModules: ModuleId[];
  onSelectModule: (m: ModuleId) => void;
  onCloseModule: (m: ModuleId) => void;
  showAssistant: boolean;
  onToggleAssistant: () => void;
  showConsole: boolean;
  onToggleConsole: () => void;
  currentUser: UserAccount;
  onLogout: () => void;
}

const MODULE_LABELS: Record<ModuleId, string> = {
  dashboard: 'Статистика — DashBoard',
  graph: 'Графики резонаторов',
  archive: 'Архив БД',
  protocols: 'Протоколы',
  spec_editor: 'Редактор спецификаций',
  pairs: 'Формирование пар резонаторов',
  measure_elec: 'Измерения электрических параметров',
  freq_measure: 'Измерение частоты Ч3-85/6',
  rt_stand: 'Стенд измерения параметров РТ',
  virtual_measure: 'Виртуальный замер',
  temp_profiles: 'Температурные таблицы',
  documentation: 'Документация',
};

export const TopMenuBar: React.FC<TopMenuBarProps> = ({
  activeModule,
  openModules,
  onSelectModule,
  onCloseModule,
  showAssistant,
  onToggleAssistant,
  showConsole,
  onToggleConsole,
  currentUser,
  onLogout,
}) => {
  const [openMenu, setOpenMenu] = useState<string | null>(null);
  const barRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const handler = (e: MouseEvent) => {
      if (barRef.current && !barRef.current.contains(e.target as Node)) {
        setOpenMenu(null);
      }
    };
    document.addEventListener('mousedown', handler);
    return () => document.removeEventListener('mousedown', handler);
  }, []);

  const pick = (m: ModuleId) => {
    onSelectModule(m);
    setOpenMenu(null);
  };

  const MenuBtn = ({ id, label }: { id: string; label: string }) => (
    <button
      type="button"
      onClick={() => setOpenMenu((cur) => (cur === id ? null : id))}
      className={`px-2.5 py-1 text-xs flex items-center gap-1 rounded-xs transition-colors cursor-pointer ${
        openMenu === id
          ? 'bg-[#3c5c7a] text-white'
          : 'text-[#d8d8d8] hover:bg-[#3d3d3d]'
      }`}
    >
      <span>{label}</span>
      <ChevronDown className="w-3 h-3 opacity-70" />
    </button>
  );

  const DropdownItem = ({
    label,
    onClick,
    active = false,
  }: {
    label: string;
    onClick: () => void;
    active?: boolean;
  }) => (
    <button
      type="button"
      onClick={onClick}
      className={`w-full text-left px-3 py-1.5 text-xs flex items-center justify-between hover:bg-[#365a7d] hover:text-white cursor-pointer ${
        active ? 'bg-[#2c4660] text-[#87cefa]' : 'text-[#d4d4d4]'
      }`}
    >
      <span>{label}</span>
    </button>
  );

  return (
    <header className="no-print bg-[#303030] border-b border-[#444444] select-none" ref={barRef}>
      <div className="flex items-center justify-between px-2 py-0.5 gap-2 flex-wrap">
        <div className="flex items-center gap-0.5 flex-wrap">
          <div className="flex items-center gap-1.5 pr-2 mr-1 border-r border-[#4a4a4a]">
            <img src="/assets/morion_40.png" alt="Morion" className="w-4 h-4 object-contain" />
            <span className="text-xs font-bold tracking-wider text-[#e6e6e6]">
              MORION
            </span>
          </div>

          {/* Файл */}
          <div className="relative">
            <MenuBtn id="file" label="Файл" />
            {openMenu === 'file' && (
              <div className="absolute left-0 top-full mt-0.5 w-48 bg-[#282828] border border-[#4a4a4a] shadow-xl z-50 py-1">
                <DropdownItem
                  label="Сменить пользователя"
                  onClick={() => {
                    setOpenMenu(null);
                    onLogout();
                  }}
                />
                <div className="my-1 border-t border-[#3b3b3b]" />
                <DropdownItem
                  label="Выход"
                  onClick={() => {
                    setOpenMenu(null);
                    onLogout();
                  }}
                />
              </div>
            )}
          </div>

          {/* Анализ данных */}
          <div className="relative">
            <MenuBtn id="analysis" label="Анализ данных" />
            {openMenu === 'analysis' && (
              <div className="absolute left-0 top-full mt-0.5 w-56 bg-[#282828] border border-[#4a4a4a] shadow-xl z-50 py-1">
                <div className="px-3 py-1 text-[10px] uppercase tracking-wider text-[#888]">
                  Статистика
                </div>
                <DropdownItem
                  label="DashBoard"
                  active={activeModule === 'dashboard'}
                  onClick={() => pick('dashboard')}
                />
                <div className="my-1 border-t border-[#3b3b3b]" />
                <div className="px-3 py-1 text-[10px] uppercase tracking-wider text-[#888]">
                  Данные
                </div>
                <DropdownItem
                  label="Графики резонаторов"
                  active={activeModule === 'graph'}
                  onClick={() => pick('graph')}
                />
                <DropdownItem
                  label="Архив БД"
                  active={activeModule === 'archive'}
                  onClick={() => pick('archive')}
                />
                <DropdownItem
                  label="Протоколы"
                  active={activeModule === 'protocols'}
                  onClick={() => pick('protocols')}
                />
              </div>
            )}
          </div>

          {/* Ассистент */}
          <button
            type="button"
            onClick={() => {
              setOpenMenu(null);
              onToggleAssistant();
            }}
            className={`px-2.5 py-1 text-xs flex items-center gap-1 rounded-xs transition-colors cursor-pointer ${
              showAssistant
                ? 'bg-[#cc99ff]/25 text-[#e6ccff] border border-[#cc99ff]/40'
                : 'text-[#d8d8d8] hover:bg-[#3d3d3d]'
            }`}
          >
            <Bot className="w-3.5 h-3.5" />
            <span>Ассистент</span>
          </button>

          {/* Спецификации */}
          <div className="relative">
            <MenuBtn id="specs" label="Спецификации" />
            {openMenu === 'specs' && (
              <div className="absolute left-0 top-full mt-0.5 w-56 bg-[#282828] border border-[#4a4a4a] shadow-xl z-50 py-1">
                <DropdownItem
                  label="Температурные таблицы"
                  active={activeModule === 'temp_profiles'}
                  onClick={() => pick('temp_profiles')}
                />
                <DropdownItem
                  label="Редактор спецификаций"
                  active={activeModule === 'spec_editor'}
                  onClick={() => pick('spec_editor')}
                />
              </div>
            )}
          </div>

          {/* Измерения */}
          <div className="relative">
            <MenuBtn id="measure" label="Измерения" />
            {openMenu === 'measure' && (
              <div className="absolute left-0 top-full mt-0.5 w-64 bg-[#282828] border border-[#4a4a4a] shadow-xl z-50 py-1">
                <DropdownItem
                  label="Измерения электрических параметров"
                  active={activeModule === 'measure_elec'}
                  onClick={() => pick('measure_elec')}
                />
                <DropdownItem
                  label="Виртуальный замер"
                  active={activeModule === 'virtual_measure'}
                  onClick={() => pick('virtual_measure')}
                />
                <div className="my-1 border-t border-[#3b3b3b]" />
                <div className="px-3 py-1 text-[10px] uppercase tracking-wider text-[#888]">
                  Утилиты
                </div>
                <DropdownItem
                  label="Формирование пар резонаторов"
                  active={activeModule === 'pairs'}
                  onClick={() => pick('pairs')}
                />
              </div>
            )}
          </div>

          {/* Установки */}
          <div className="relative">
            <MenuBtn id="stands" label="Установки" />
            {openMenu === 'stands' && (
              <div className="absolute left-0 top-full mt-0.5 w-64 bg-[#282828] border border-[#4a4a4a] shadow-xl z-50 py-1">
                <DropdownItem
                  label="Стенд измерения параметров РТ"
                  active={activeModule === 'rt_stand'}
                  onClick={() => pick('rt_stand')}
                />
                <DropdownItem
                  label="Измерение частоты Ч3-85/6"
                  active={activeModule === 'freq_measure'}
                  onClick={() => pick('freq_measure')}
                />
              </div>
            )}
          </div>

          {/* Окна */}
          <div className="relative">
            <MenuBtn id="windows" label="Окна" />
            {openMenu === 'windows' && (
              <div className="absolute left-0 top-full mt-0.5 w-64 bg-[#282828] border border-[#4a4a4a] shadow-xl z-50 py-1">
                {(Object.keys(MODULE_LABELS) as ModuleId[]).map((mId) => (
                  <DropdownItem
                    key={mId}
                    label={MODULE_LABELS[mId]}
                    active={activeModule === mId}
                    onClick={() => pick(mId)}
                  />
                ))}
              </div>
            )}
          </div>

          {/* Справка */}
          <div className="relative">
            <MenuBtn id="help" label="Справка" />
            {openMenu === 'help' && (
              <div className="absolute left-0 top-full mt-0.5 w-48 bg-[#282828] border border-[#4a4a4a] shadow-xl z-50 py-1">
                <DropdownItem
                  label="Документация"
                  active={activeModule === 'documentation'}
                  onClick={() => pick('documentation')}
                />
              </div>
            )}
          </div>

          {/* Консоль */}
          <button
            type="button"
            onClick={() => {
              setOpenMenu(null);
              onToggleConsole();
            }}
            className={`px-2.5 py-1 text-xs flex items-center gap-1 rounded-xs transition-colors cursor-pointer ${
              showConsole
                ? 'bg-[#7fffd4]/20 text-[#7fffd4] border border-[#7fffd4]/40'
                : 'text-[#d8d8d8] hover:bg-[#3d3d3d]'
            }`}
          >
            <Terminal className="w-3.5 h-3.5" />
            <span>Консоль</span>
          </button>
        </div>

        {/* User badge (from Authorization/Login.py add_login_window) */}
        <div className="flex items-center gap-3 text-[11px] text-[#bdbdbd] pr-1">
          <div className="hidden md:flex flex-col items-end leading-tight">
            <span className="text-[#e2e2e2] font-medium">
              {currentUser.fName} {currentUser.nName} — {currentUser.toleranceLevel}
            </span>
            <span className="text-[10px] text-[#8f8f8f] font-mono-tech">
              Версия {APP_VERSION} · Дата обновления {UPDATE_DATE}
            </span>
          </div>
          <button
            type="button"
            onClick={onLogout}
            title="Сменить пользователя"
            className="p-1 rounded hover:bg-[#444] text-[#b0b0b0] hover:text-white cursor-pointer"
          >
            <LogOut className="w-3.5 h-3.5" />
          </button>
        </div>
      </div>

      {/* Active windows tab bar (like Windows_Menu quick switcher) */}
      <div className="bg-[#252525] border-t border-[#383838] px-2 py-1 flex items-center gap-1 overflow-x-auto">
        <Layers className="w-3.5 h-3.5 text-[#7d7d7d] shrink-0 mr-1" />
        {openModules.map((mId) => {
          const isActive = activeModule === mId;
          return (
            <div
              key={mId}
              className={`flex items-center gap-1.5 px-2.5 py-0.5 rounded-xs text-xs border shrink-0 transition-colors ${
                isActive
                  ? 'bg-[#2f4b66] border-[#5181ad] text-white'
                  : 'bg-[#2c2c2c] border-[#3d3d3d] text-[#b5b5b5] hover:bg-[#343434]'
              }`}
            >
              <button
                type="button"
                onClick={() => onSelectModule(mId)}
                className="cursor-pointer"
              >
                {MODULE_LABELS[mId]}
              </button>
              {openModules.length > 1 && (
                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    onCloseModule(mId);
                  }}
                  className="text-[#999] hover:text-white leading-none cursor-pointer"
                  title="Закрыть вкладку"
                >
                  ×
                </button>
              )}
            </div>
          );
        })}
      </div>
    </header>
  );
};
