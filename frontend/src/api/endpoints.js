import apiClient from './client';

// ── Auth ─────────────────────────────────────────────────────────
export const auth = {
  login: (credentials) => apiClient.post('/auth/login', credentials),
  register: (data) => apiClient.post('/auth/register', data),
  getMe: () => apiClient.get('/auth/me'),
};

// ── Portfolios ───────────────────────────────────────────────────
export const portfolios = {
  list: () => apiClient.get('/portfolios'),
  create: (data) => apiClient.post('/portfolios', data),
  get: (id) => apiClient.get(`/portfolios/${id}`),
  update: (id, data) => apiClient.put(`/portfolios/${id}`, data),
  delete: (id) => apiClient.delete(`/portfolios/${id}`),
  sync: (id) => apiClient.post(`/portfolios/${id}/sync`),
  importCSV: (id, formData) =>
    apiClient.post(`/portfolios/${id}/import-csv`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    }),
  exportCSV: (id) =>
    apiClient.get(`/portfolios/${id}/export-csv`, { responseType: 'blob' }),
};

// ── Stocks ───────────────────────────────────────────────────────
export const stocks = {
  getQuotes: (symbols) =>
    apiClient.get('/stocks/quotes', { params: { symbols: symbols.join(',') } }),
  getFundamentals: (symbol) =>
    apiClient.get(`/stocks/${symbol}/fundamentals`),
  getTechnicals: (symbol) =>
    apiClient.get(`/stocks/${symbol}/technicals`),
  getHistorical: (symbol, params) =>
    apiClient.get(`/stocks/${symbol}/historical`, { params }),
  getDividends: (symbol) =>
    apiClient.get(`/stocks/${symbol}/dividends`),
};

// ── Frameworks ───────────────────────────────────────────────────
export const frameworks = {
  list: () => apiClient.get('/frameworks'),
  create: (data) => apiClient.post('/frameworks', data),
  get: (id) => apiClient.get(`/frameworks/${id}`),
  update: (id, data) => apiClient.put(`/frameworks/${id}`, data),
  delete: (id) => apiClient.delete(`/frameworks/${id}`),
  match: (id, params) =>
    apiClient.post(`/frameworks/${id}/match`, params),
  history: (id) => apiClient.get(`/frameworks/${id}/history`),
};

// ── Monitoring ───────────────────────────────────────────────────
export const monitoring = {
  runCycle: () => apiClient.post('/monitoring/run-cycle'),
  getAlerts: (params) => apiClient.get('/monitoring/alerts', { params }),
  markRead: (alertId) =>
    apiClient.patch(`/monitoring/alerts/${alertId}/read`),
  getPrefs: () => apiClient.get('/monitoring/preferences'),
  updatePrefs: (data) => apiClient.put('/monitoring/preferences', data),
};

// ── Tax ──────────────────────────────────────────────────────────
export const tax = {
  summary: (portfolioId, params) =>
    apiClient.get(`/tax/${portfolioId}/summary`, { params }),
  report: (portfolioId, params) =>
    apiClient.get(`/tax/${portfolioId}/report`, { params, responseType: 'blob' }),
  harvest: (portfolioId) =>
    apiClient.get(`/tax/${portfolioId}/harvest-opportunities`),
  lots: (portfolioId) => apiClient.get(`/tax/${portfolioId}/lots`),
  calendar: (portfolioId) => apiClient.get(`/tax/${portfolioId}/calendar`),
};

// ── Dividends ────────────────────────────────────────────────────
export const dividends = {
  portfolio: (portfolioId, params) =>
    apiClient.get(`/dividends/${portfolioId}`, { params }),
  projection: (portfolioId, params) =>
    apiClient.get(`/dividends/${portfolioId}/projection`, { params }),
  calendar: (portfolioId) =>
    apiClient.get(`/dividends/${portfolioId}/calendar`),
  yield: (portfolioId) =>
    apiClient.get(`/dividends/${portfolioId}/yield`),
  dripSimulate: (portfolioId, data) =>
    apiClient.post(`/dividends/${portfolioId}/drip-simulate`, data),
};

// ── Benchmarks ───────────────────────────────────────────────────
export const benchmarks = {
  list: () => apiClient.get('/benchmarks'),
  add: (data) => apiClient.post('/benchmarks', data),
  remove: (id) => apiClient.delete(`/benchmarks/${id}`),
  compare: (portfolioId, params) =>
    apiClient.get(`/benchmarks/${portfolioId}/compare`, { params }),
  riskMetrics: (portfolioId, params) =>
    apiClient.get(`/benchmarks/${portfolioId}/risk-metrics`, { params }),
  attribution: (portfolioId, params) =>
    apiClient.get(`/benchmarks/${portfolioId}/attribution`, { params }),
  drawdown: (portfolioId, params) =>
    apiClient.get(`/benchmarks/${portfolioId}/drawdown`, { params }),
};

// ── Rebalancing ──────────────────────────────────────────────────
export const rebalancing = {
  allocation: (portfolioId) =>
    apiClient.get(`/rebalancing/${portfolioId}/allocation`),
  drift: (portfolioId) =>
    apiClient.get(`/rebalancing/${portfolioId}/drift`),
  setTarget: (portfolioId, data) =>
    apiClient.put(`/rebalancing/${portfolioId}/target`, data),
  getTarget: (portfolioId) =>
    apiClient.get(`/rebalancing/${portfolioId}/target`),
  generateTrades: (portfolioId, params) =>
    apiClient.post(`/rebalancing/${portfolioId}/generate-trades`, params),
  taxAware: (portfolioId, params) =>
    apiClient.post(`/rebalancing/${portfolioId}/tax-aware`, params),
};

// ── Net Worth ────────────────────────────────────────────────────
export const netWorth = {
  summary: () => apiClient.get('/net-worth/summary'),
  trend: (params) => apiClient.get('/net-worth/trend', { params }),
  addAsset: (data) => apiClient.post('/net-worth/assets', data),
  updateAsset: (id, data) => apiClient.put(`/net-worth/assets/${id}`, data),
  deleteAsset: (id) => apiClient.delete(`/net-worth/assets/${id}`),
  addLiability: (data) => apiClient.post('/net-worth/liabilities', data),
  updateLiability: (id, data) =>
    apiClient.put(`/net-worth/liabilities/${id}`, data),
  deleteLiability: (id) =>
    apiClient.delete(`/net-worth/liabilities/${id}`),
  createGoal: (data) => apiClient.post('/net-worth/goals', data),
  listGoals: () => apiClient.get('/net-worth/goals'),
  goalProgress: (id) => apiClient.get(`/net-worth/goals/${id}/progress`),
};

// ── ETF ──────────────────────────────────────────────────────────
export const etf = {
  decompose: (symbol) => apiClient.get(`/etf/${symbol}/decompose`),
  overlap: (symbols) =>
    apiClient.post('/etf/overlap', { symbols }),
  diversification: (portfolioId) =>
    apiClient.get(`/etf/${portfolioId}/diversification`),
};

// ── Fees ─────────────────────────────────────────────────────────
export const fees = {
  summary: (portfolioId) => apiClient.get(`/fees/${portfolioId}/summary`),
  expenseImpact: (portfolioId, params) =>
    apiClient.get(`/fees/${portfolioId}/expense-impact`, { params }),
  totalCost: (portfolioId) =>
    apiClient.get(`/fees/${portfolioId}/total-cost`),
  record: (portfolioId, data) =>
    apiClient.post(`/fees/${portfolioId}/record`, data),
  alternatives: (portfolioId) =>
    apiClient.get(`/fees/${portfolioId}/alternatives`),
};

// ── Crypto ───────────────────────────────────────────────────────
export const crypto = {
  prices: (symbols) =>
    apiClient.get('/crypto/prices', { params: { symbols: symbols.join(',') } }),
  portfolio: (portfolioId) =>
    apiClient.get(`/crypto/${portfolioId}/portfolio`),
  addHolding: (portfolioId, data) =>
    apiClient.post(`/crypto/${portfolioId}/holdings`, data),
  updateHolding: (portfolioId, holdingId, data) =>
    apiClient.put(`/crypto/${portfolioId}/holdings/${holdingId}`, data),
  deleteHolding: (portfolioId, holdingId) =>
    apiClient.delete(`/crypto/${portfolioId}/holdings/${holdingId}`),
  sync: (portfolioId) =>
    apiClient.post(`/crypto/${portfolioId}/sync`),
  metrics: (portfolioId) =>
    apiClient.get(`/crypto/${portfolioId}/metrics`),
  history: (portfolioId, params) =>
    apiClient.get(`/crypto/${portfolioId}/history`, { params }),
};

// ── Simulation ───────────────────────────────────────────────────
export const simulation = {
  monteCarlo: (data) => apiClient.post('/simulation/monte-carlo', data),
  retirement: (data) => apiClient.post('/simulation/retirement', data),
  whatIf: (data) => apiClient.post('/simulation/what-if', data),
};

// ── Estate ───────────────────────────────────────────────────────
export const estate = {
  listContacts: () => apiClient.get('/estate/contacts'),
  addContact: (data) => apiClient.post('/estate/contacts', data),
  updateContact: (id, data) =>
    apiClient.put(`/estate/contacts/${id}`, data),
  deleteContact: (id) => apiClient.delete(`/estate/contacts/${id}`),
  checkin: () => apiClient.post('/estate/checkin'),
  beneficiarySummary: () => apiClient.get('/estate/beneficiary-summary'),
};
