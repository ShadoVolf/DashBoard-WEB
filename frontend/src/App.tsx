import React, { useCallback, useEffect, useState } from 'react';
import {
  ConsoleEntry,
  MatchedPair,
  ModuleId,
  PairPoolItem,
  ProtocolRecord,
  ResonatorRecord,
  Specification,
  SpecLogEntry,
  UserAccount,
} from './types/morion';
import {
  buildPairPoolFromRecords,
  buildSeededMeasurements,
  INITIAL_PROTOCOLS,
  loadDebugCsvResonators,
} from './data/mockDatabase';
import { authApi, toAccount } from './api/auth';
import { specsApi } from './api/specs';
import { LoginModal } from './components/LoginModal';
import { TopMenuBar } from './components/TopMenuBar';
import { AssistantDrawer } from './components/AssistantDrawer';
import { ConsoleDrawer } from './components/ConsoleDrawer';
import { StatDashboard } from './modules/StatDashboard';
import { ResonatorGraphView } from './modules/ResonatorGraphView';
import { ArchiveView } from './modules/ArchiveView';
import { SpecEditorView } from './modules/SpecEditorView';
import { ProtocolManagerView } from './modules/ProtocolManagerView';
import { ResonatorPairsView } from './modules/ResonatorPairsView';
import { MeasurementsView } from './modules/MeasurementsView';
import { DocumentationView } from './modules/DocumentationView';

function nowTime(): string {
  return new Date().toLocaleTimeString('ru-RU');
}

export function App() {
  const [currentUser, setCurrentUser] = useState<UserAccount | null>(null);
  const [authChecking, setAuthChecking] = useState<boolean>(true);
  const [activeModule, setActiveModule] = useState<ModuleId>('dashboard');
  const [openModules, setOpenModules] = useState<ModuleId[]>(['dashboard', 'graph', 'archive']);
  const [showAssistant, setShowAssistant] = useState<boolean>(false);
  const [showConsole, setShowConsole] = useState<boolean>(false);

  // Спецификации и журнал приходят с backend (/api/specs); сессия — в cookie.
  const [specs, setSpecs] = useState<Specification[]>([]);
  const [specLogs, setSpecLogs] = useState<SpecLogEntry[]>([]);
  const [records, setRecords] = useState<ResonatorRecord[]>(() => buildSeededMeasurements());
  const [protocols, setProtocols] = useState<ProtocolRecord[]>(INITIAL_PROTOCOLS);
  const [pairPool, setPairPool] = useState<PairPoolItem[]>(() =>
    buildPairPoolFromRecords(buildSeededMeasurements())
  );

  const [consoleEntries, setConsoleEntries] = useState<ConsoleEntry[]>([
    {
      id: 1,
      time: nowTime(),
      module: 'System',
      level: 'info',
      message: 'MORION RESONATORS (DashBoard-WEB) инициализирован.',
    },
  ]);

  const addLog = useCallback(
    (
      module: string,
      message: string,
      level: 'info' | 'warn' | 'error' | 'success' = 'info'
    ) => {
      setConsoleEntries((prev) => [
        ...prev.slice(-199),
        {
          id: Date.now() + Math.floor(Math.random() * 1000),
          time: nowTime(),
          module,
          level,
          message,
        },
      ]);
    },
    []
  );

  // Восстановление сессии из cookie при загрузке страницы
  useEffect(() => {
    (async () => {
      try {
        const resp = await authApi.me();
        setCurrentUser(toAccount(resp.user));
      } catch {
        setCurrentUser(null);
      } finally {
        setAuthChecking(false);
      }
    })();
  }, []);

  const refreshSpecs = useCallback(async (): Promise<void> => {
    try {
      const [list, log] = await Promise.all([specsApi.list(), specsApi.log()]);
      setSpecs(list.specs);
      setSpecLogs(log.log);
    } catch (e) {
      addLog('SpecEditor', `Не удалось загрузить спецификации: ${(e as Error).message}`, 'error');
    }
  }, [addLog]);

  useEffect(() => {
    if (currentUser) void refreshSpecs();
  }, [currentUser, refreshSpecs]);

  // Load real repository CSV sample into records on boot
  const loadCsvIntoRecords = useCallback(async (): Promise<number> => {
    const csvRows = await loadDebugCsvResonators();
    if (csvRows.length === 0) return 0;
    setRecords((prev) => {
      const filtered = prev.filter((r) => r.msk !== 'CSV-debug-mask');
      return [...filtered, ...csvRows];
    });
    return csvRows.length;
  }, []);

  useEffect(() => {
    loadCsvIntoRecords().then((cnt) => {
      if (cnt > 0) {
        addLog('Data', `Загружено ${cnt} резонаторов из debug_data_before_mask.csv`, 'success');
      }
    });
  }, [loadCsvIntoRecords, addLog]);

  const handleSelectModule = (m: ModuleId) => {
    setActiveModule(m);
    setOpenModules((prev) => (prev.includes(m) ? prev : [...prev, m]));
  };

  const handleCloseModule = (m: ModuleId) => {
    setOpenModules((prev) => {
      const next = prev.filter((x) => x !== m);
      if (next.length === 0) return ['dashboard'];
      if (activeModule === m) setActiveModule(next[next.length - 1]);
      return next;
    });
  };

  /** Создание/обновление спецификации через backend (журнал ведёт сервер). */
  const handleSaveSpec = async (
    spec: Specification,
    action: 'UPDATE' | 'CREATE',
    _changes: string
  ): Promise<Specification | null> => {
    try {
      const result = action === 'CREATE' ? await specsApi.create(spec) : await specsApi.update(spec);
      await refreshSpecs();
      addLog(
        'SpecEditor',
        `Спецификация «${result.spec.name}» сохранена${result.changes ? `: ${result.changes}` : ''}`,
        'success'
      );
      return result.spec;
    } catch (e) {
      addLog('SpecEditor', (e as Error).message, 'error');
      return null;
    }
  };

  /** Корзина / восстановление через backend. */
  const handleToggleDeleteSpec = async (specId: number, deleted: boolean): Promise<void> => {
    try {
      if (deleted) {
        const result = await specsApi.trash(specId);
        await refreshSpecs();
        addLog('SpecEditor', `Спецификация «${result.spec.name}» перемещена в корзину`, 'warn');
      } else {
        const result = await specsApi.restore(specId);
        await refreshSpecs();
        addLog('SpecEditor', `Спецификация «${result.spec.name}» восстановлена из корзины`, 'success');
      }
    } catch (e) {
      addLog('SpecEditor', (e as Error).message, 'error');
    }
  };

  const handleLogout = async () => {
    try {
      await authApi.logout();
    } catch {
      // выход локально в любом случае
    }
    setCurrentUser(null);
    setSpecs([]);
    setSpecLogs([]);
    addLog('Authorization', 'Сессия завершена', 'info');
  };

  const handleDeleteRecords = (ids: number[]) => {
    const idSet = new Set(ids);
    setRecords((prev) => prev.filter((r) => !idSet.has(r.id)));
  };

  const handleCommitPairs = (pairs: MatchedPair[]) => {
    const usedIds = new Set<number>();
    for (const p of pairs) {
      usedIds.add(p.poolId1);
      usedIds.add(p.poolId2);
    }
    setPairPool((prev) =>
      prev.map((item) => (usedIds.has(item.id) ? { ...item, status: 'paired' } : item))
    );
    addLog(
      'Resonator_Pairs',
      `Зафиксировано пар: ${pairs.length} (${usedIds.size} резонаторов помечены как paired)`,
      'success'
    );
  };

  const handleResetPool = () => {
    setPairPool(buildPairPoolFromRecords(records));
  };

  const handleAddVirtualBatch = (newRows: ResonatorRecord[]) => {
    setRecords((prev) => [...newRows, ...prev]);
  };

  if (authChecking) {
    return (
      <div className="min-h-screen bg-[#191919] flex items-center justify-center text-[#8a8a8a] text-xs">
        Подключение к серверу…
      </div>
    );
  }

  if (!currentUser) {
    return (
      <LoginModal
        onLogin={(u) => {
          setCurrentUser(u);
          addLog('Authorization', `Вход выполнен: ${u.fName} ${u.nName} (${u.role})`, 'success');
        }}
        onError={(msg) => addLog('Authorization', msg, 'warn')}
      />
    );
  }

  return (
    <div className="h-screen w-screen overflow-hidden flex flex-col bg-[#1b1b1b] text-[#c8c8c8]">
      <TopMenuBar
        activeModule={activeModule}
        openModules={openModules}
        onSelectModule={handleSelectModule}
        onCloseModule={handleCloseModule}
        showAssistant={showAssistant}
        onToggleAssistant={() => setShowAssistant((v) => !v)}
        showConsole={showConsole}
        onToggleConsole={() => setShowConsole((v) => !v)}
        currentUser={currentUser}
        onLogout={handleLogout}
      />

      <div className="flex-1 flex min-h-0 overflow-hidden">
        {showAssistant && (
          <AssistantDrawer
            onClose={() => setShowAssistant(false)}
            onNavigate={handleSelectModule}
            records={records}
            specs={specs}
          />
        )}

        <main className="flex-1 min-w-0 min-h-0 overflow-auto bg-[#1b1b1b]">
          {activeModule === 'dashboard' && (
            <StatDashboard records={records} specs={specs} onLog={addLog} />
          )}
          {activeModule === 'graph' && (
            <ResonatorGraphView
              records={records}
              specs={specs}
              onLoadCsvSample={loadCsvIntoRecords}
              onLog={addLog}
            />
          )}
          {activeModule === 'archive' && (
            <ArchiveView
              records={records}
              specs={specs}
              onDeleteRecords={handleDeleteRecords}
              onLog={addLog}
            />
          )}
          {activeModule === 'spec_editor' && (
            <SpecEditorView
              specs={specs}
              logs={specLogs}
              currentUser={currentUser}
              onSaveSpec={handleSaveSpec}
              onToggleDeleteSpec={handleToggleDeleteSpec}
              onLog={addLog}
            />
          )}
          {activeModule === 'protocols' && (
            <ProtocolManagerView
              records={records}
              specs={specs}
              protocols={protocols}
              currentUser={currentUser}
              onCreateProtocol={(p) => setProtocols((prev) => [p, ...prev])}
              onLog={addLog}
            />
          )}
          {activeModule === 'pairs' && (
            <ResonatorPairsView
              pool={pairPool}
              specs={specs}
              onCommitPairs={handleCommitPairs}
              onResetPool={handleResetPool}
              onLog={addLog}
            />
          )}
          {(activeModule === 'measure_elec' ||
            activeModule === 'freq_measure' ||
            activeModule === 'rt_stand' ||
            activeModule === 'virtual_measure' ||
            activeModule === 'temp_profiles') && (
            <MeasurementsView
              mode={activeModule}
              records={records}
              specs={specs}
              onAddVirtualBatch={handleAddVirtualBatch}
              onLog={addLog}
            />
          )}
          {activeModule === 'documentation' && <DocumentationView />}
        </main>
      </div>

      {showConsole && (
        <ConsoleDrawer
          entries={consoleEntries}
          onClear={() => setConsoleEntries([])}
          onClose={() => setShowConsole(false)}
        />
      )}
    </div>
  );
}

export default App;
