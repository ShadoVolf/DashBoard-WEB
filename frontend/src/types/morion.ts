export type ModuleId =
  | 'dashboard'
  | 'graph'
  | 'archive'
  | 'protocols'
  | 'spec_editor'
  | 'pairs'
  | 'measure_elec'
  | 'freq_measure'
  | 'rt_stand'
  | 'virtual_measure'
  | 'temp_profiles'
  | 'documentation';

export interface UserAccount {
  name: string;
  password: string;
  barCodeData: string;
  role: string;
  toleranceLevel: string;
  fName: string;
  pName: string;
  nName: string;
}

export type ParameterKey = 'Fr' | 'Fs' | 'FL' | 'R' | 'C0' | 'C1' | 'L1' | 'Q';

export interface NormRange {
  min: number | null;
  max: number | null;
  use: boolean;
  code?: string;
}

export interface Specification {
  id: number;
  name: string;
  nameR: string; // Тип резонатора
  spcCode: string;
  nominal: string; // e.g. "10.000 МГц"
  nominalHz: number;
  profile: string;
  loadType: string; // Последовательный / Нагрузочный
  loadValuePf: number;
  tu: string;
  corpus: string;
  powerUw: number;
  garmonica: number;
  tNastr: number;
  tMinLimit: number;
  tMaxLimit: number;
  polyDegree: number;
  // Norms
  norms: Record<string, NormRange>;
  // Extra flags
  bdSave: boolean;
  printProtocol: boolean;
  printGraph: boolean;
  anomalFilter: boolean;
  spurUse: boolean;
  spurMaxDb?: number;
  rtParams?: {
    iMax?: number;
    iUst?: number;
    uUst1?: number;
    dfTime1Ppm?: number;
  };
  deleted?: boolean;
}

export interface SpecLogEntry {
  id: number;
  action: 'UPDATE' | 'CREATE' | 'DELETE' | 'RESTORE';
  specName: string;
  changes: string;
  userLogin: string;
  dateTime: string;
}

export interface TempPoint {
  temp: number;
  fPpm: number;
  flPpm: number;
  rOhm: number;
  qK: number;
  c0Pf: number;
  cqFf: number;
  lMh: number;
  rbOhm: number;
}

export interface ResonatorRecord {
  id: number;
  measureId: number;
  source: 'Основная' | 'Временная' | 'Архивная';
  slotId: number;
  slotName: string;
  resonatorType: string;
  spc: string;
  msk: string;
  date: string;
  nRaw: string;
  position: number;
  // Normal conditions (НУ)
  Fr: number;
  Fs: number;
  FL: number;
  R: number;
  C0: number;
  C1: number;
  L1: number;
  Q: number;
  // TCH summary
  Fmax: number;
  Fmin: number;
  Fptp: number;
  Mono: number;
  MonoT: number;
  Slope: number;
  TurnOver: number;
  Rb: number;
  RcRb: number;
  Spur: number;
  status: 'Годен' | 'Брак';
  defectCode?: string;
  tempCurve: TempPoint[];
}

export interface PairPoolItem {
  id: number;
  measureId: number;
  nNormalized: string;
  spc: string;
  msk: string;
  fValue: number; // ppm
  rValue: number; // Ohm
  status: 'free' | 'paired';
}

export interface MatchedPair {
  poolId1: number;
  poolId2: number;
  measureId1: number;
  measureId2: number;
  n1: string;
  n2: string;
  spc1: string;
  spc2: string;
  msk1: string;
  msk2: string;
  f1: number;
  f2: number;
  r1: number;
  r2: number;
  signedDeltaF: number;
  deltaF: number;
  devFromTarget: number;
  deltaR: number;
}

export interface ProtocolRecord {
  id: number;
  title: string;
  spc: string;
  msk: string;
  date: string;
  customer: string;
  tu: string;
  batch: string;
  operator: string;
  totalCount: number;
  passCount: number;
  failCount: number;
  resonatorIds: number[];
  notes: string;
}

export interface TempProfile {
  name: string;
  description: string;
  points: number[];
}

export interface DocArticle {
  slug: string;
  section: string;
  title: string;
  content: string;
}

export interface ConsoleEntry {
  id: number;
  time: string;
  module: string;
  level: 'info' | 'warn' | 'error' | 'success';
  message: string;
}
