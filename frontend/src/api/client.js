import { errorMessage } from './errors';

const BASE = (import.meta.env?.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '');
const KEY = 'fp.token';

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

// sessionStorage: the token disappears when the tab is closed.
let token = null;
try { token = sessionStorage.getItem(KEY); } catch { /* storage blocked: memory only */ }

export const getToken = () => token;
export function setToken(value) {
  token = value;
  try {
    if (value) sessionStorage.setItem(KEY, value);
    else sessionStorage.removeItem(KEY);
  } catch { /* memory only */ }
}

let onExpired = () => {};
export const onSessionExpired = (handler) => { onExpired = handler; };

function query(params = {}) {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') search.set(k, v);
  });
  const text = search.toString();
  return text ? `?${text}` : '';
}

async function request(path, { method = 'GET', params, json, form, body, blob, signal } = {}) {
  const headers = {};
  const sentToken = token;
  if (sentToken) headers.Authorization = `Bearer ${sentToken}`;
  if (json) headers['Content-Type'] = 'application/json';

  let response;
  try {
    response = await fetch(BASE + path + query(params), {
      method,
      headers,
      signal,
      body: json ? JSON.stringify(json) : form ? new URLSearchParams(form) : body,
    });
  } catch (error) {
    if (error.name === 'AbortError') throw error;
    throw new ApiError(0, 'Serveur injoignable ou erreur interne. Vérifiez le backend et son journal.');
  }

  if (!response.ok) {
    const data = await response.json().catch(() => ({}));
    // Only end the session if the rejected token is still the current one.
    if (response.status === 401 && sentToken && sentToken === token) onExpired();
    throw new ApiError(response.status, errorMessage(response.status, data.detail));
  }
  return blob ? response.blob() : response.json();
}

export const api = {
  login: (email, password) => request('/auth/login', { method: 'POST', form: { username: email, password } }),
  me: () => request('/auth/me'),
  registerCompany: (json) => request('/auth/register-company', { method: 'POST', json }),

  summary: (params, signal) => request('/dashboard/summary', { params, signal }),
  monthly: (params, signal) => request('/dashboard/monthly', { params, signal }),
  byCategory: (params, signal) => request('/dashboard/by-category', { params, signal }),

  accounts: () => request('/accounts'),
  createAccount: (json) => request('/accounts', { method: 'POST', json }),

  categories: () => request('/transactions/categories'),
  transactions: (params, signal) => request('/transactions', { params, signal }),

  importTemplate: () => request('/imports/template', { blob: true }),
  importTransactions: (accountId, file, dryRun) => {
    const body = new FormData();
    body.append('file', file);
    return request('/imports/transactions', { method: 'POST', params: { account_id: accountId, dry_run: dryRun }, body });
  },

  anomalies: (params, signal) => request('/anomalies', { params, signal }),

  forecast: (signal) => request('/forecast', { signal }),

  ask: (question) => request('/assistant/ask', { method: 'POST', json: { question } }),

  users: () => request('/users'),
  createUser: (json) => request('/users', { method: 'POST', json }),
  updateUser: (id, json) => request(`/users/${id}`, { method: 'PATCH', json }),

  audit: (params, signal) => request('/audit', { params, signal }),
  adminAudit: (params, signal) => request('/admin/audit', { params, signal }),
  companies: () => request('/admin/companies'),
  setCompanyStatus: (id, statut) => request(`/admin/companies/${id}/status`, { method: 'PATCH', json: { statut } }),
};
