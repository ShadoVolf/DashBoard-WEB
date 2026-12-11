/** Клиент авторизации: /api/auth/* (сессия в HttpOnly cookie). */

import { UserAccount } from '../types/morion';
import { apiGet, apiPost } from './client';

/** Пользователь в ответе backend (app/services/auth_service._user_payload). */
export interface ApiUser {
  name: string;
  role: string;
  toleranceLevel: string;
  fName: string;
  pName: string;
  nName: string;
  displayName?: string;
  mode?: 'db' | 'env';
}

/** Строка комбобокса входа (GET /api/auth/users). */
export interface LoginUserOption {
  name: string;
  displayName?: string;
  role?: string;
}

/** Преобразование API-пользователя в доменный тип морion.ts. */
export function toAccount(user: ApiUser): UserAccount {
  return {
    name: user.name,
    password: '',
    barCodeData: '',
    role: user.role ?? '',
    toleranceLevel: user.toleranceLevel ?? '',
    fName: user.fName ?? user.name,
    pName: user.pName ?? '',
    nName: user.nName ?? '',
  };
}

interface LoginResponse {
  ok: boolean;
  user: ApiUser;
}

export const authApi = {
  users: (): Promise<{ ok: boolean; users: LoginUserOption[]; notice?: string }> =>
    apiGet('/api/auth/users'),

  login: (username: string, password: string): Promise<LoginResponse> =>
    apiPost('/api/auth/login', { username, password }),

  loginBarcode: (barcode: string): Promise<LoginResponse> =>
    apiPost('/api/auth/login', { barcode }),

  me: (): Promise<LoginResponse> => apiGet('/api/auth/me'),

  logout: (): Promise<{ ok: boolean }> => apiPost('/api/auth/logout'),
};
