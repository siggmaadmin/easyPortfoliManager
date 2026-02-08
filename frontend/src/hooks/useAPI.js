import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  portfolios,
  stocks,
  frameworks,
  monitoring,
  benchmarks,
  tax,
  dividends,
  netWorth,
  crypto,
} from '../api/endpoints';

// ── Portfolios ───────────────────────────────────────────────────

export function usePortfolios() {
  return useQuery({
    queryKey: ['portfolios'],
    queryFn: async () => {
      const { data } = await portfolios.list();
      return data;
    },
    staleTime: 60_000,
  });
}

export function usePortfolio(id) {
  return useQuery({
    queryKey: ['portfolio', id],
    queryFn: async () => {
      const { data } = await portfolios.get(id);
      return data;
    },
    enabled: !!id,
    staleTime: 60_000,
  });
}

export function useHoldings(portfolioId) {
  return useQuery({
    queryKey: ['holdings', portfolioId],
    queryFn: async () => {
      const { data } = await portfolios.get(portfolioId);
      return data?.holdings || [];
    },
    enabled: !!portfolioId,
    staleTime: 30_000,
  });
}

export function useCreatePortfolio() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data) => portfolios.create(data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['portfolios'] }),
  });
}

export function useSyncPortfolio() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id) => portfolios.sync(id),
    onSuccess: (_, id) => {
      queryClient.invalidateQueries({ queryKey: ['portfolio', id] });
      queryClient.invalidateQueries({ queryKey: ['holdings', id] });
    },
  });
}

export function useImportCSV() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, formData }) => portfolios.importCSV(id, formData),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['portfolios'] }),
  });
}

export function useExportCSV() {
  return useMutation({
    mutationFn: (id) => portfolios.exportCSV(id),
  });
}

// ── Stocks ───────────────────────────────────────────────────────

export function useStockQuotes(symbols) {
  return useQuery({
    queryKey: ['stockQuotes', symbols],
    queryFn: async () => {
      const { data } = await stocks.getQuotes(symbols);
      return data;
    },
    enabled: symbols?.length > 0,
    staleTime: 15_000,
    refetchInterval: 30_000,
  });
}

export function useFundamentals(symbol) {
  return useQuery({
    queryKey: ['fundamentals', symbol],
    queryFn: async () => {
      const { data } = await stocks.getFundamentals(symbol);
      return data;
    },
    enabled: !!symbol,
    staleTime: 300_000,
  });
}

export function useTechnicals(symbol) {
  return useQuery({
    queryKey: ['technicals', symbol],
    queryFn: async () => {
      const { data } = await stocks.getTechnicals(symbol);
      return data;
    },
    enabled: !!symbol,
    staleTime: 60_000,
  });
}

export function useHistorical(symbol, params) {
  return useQuery({
    queryKey: ['historical', symbol, params],
    queryFn: async () => {
      const { data } = await stocks.getHistorical(symbol, params);
      return data;
    },
    enabled: !!symbol,
    staleTime: 300_000,
  });
}

// ── Frameworks ───────────────────────────────────────────────────

export function useFrameworks() {
  return useQuery({
    queryKey: ['frameworks'],
    queryFn: async () => {
      const { data } = await frameworks.list();
      return data;
    },
    staleTime: 120_000,
  });
}

export function useCreateFramework() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data) => frameworks.create(data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['frameworks'] }),
  });
}

export function useUpdateFramework() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }) => frameworks.update(id, data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['frameworks'] }),
  });
}

export function useDeleteFramework() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id) => frameworks.delete(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['frameworks'] }),
  });
}

export function useMatchFramework() {
  return useMutation({
    mutationFn: ({ id, params }) => frameworks.match(id, params),
  });
}

// ── Monitoring / Alerts ──────────────────────────────────────────

export function useAlerts(params) {
  return useQuery({
    queryKey: ['alerts', params],
    queryFn: async () => {
      const { data } = await monitoring.getAlerts(params);
      return data;
    },
    staleTime: 30_000,
    refetchInterval: 60_000,
  });
}

export function useMarkAlertRead() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (alertId) => monitoring.markRead(alertId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['alerts'] }),
  });
}

// ── Benchmarks ───────────────────────────────────────────────────

export function useBenchmarkComparison(portfolioId, period) {
  return useQuery({
    queryKey: ['benchmarkComparison', portfolioId, period],
    queryFn: async () => {
      const { data } = await benchmarks.compare(portfolioId, { period });
      return data;
    },
    enabled: !!portfolioId,
    staleTime: 300_000,
  });
}

export function useBenchmarkRiskMetrics(portfolioId, period) {
  return useQuery({
    queryKey: ['riskMetrics', portfolioId, period],
    queryFn: async () => {
      const { data } = await benchmarks.riskMetrics(portfolioId, { period });
      return data;
    },
    enabled: !!portfolioId,
    staleTime: 300_000,
  });
}

export function useBenchmarkAttribution(portfolioId, period) {
  return useQuery({
    queryKey: ['attribution', portfolioId, period],
    queryFn: async () => {
      const { data } = await benchmarks.attribution(portfolioId, { period });
      return data;
    },
    enabled: !!portfolioId,
    staleTime: 300_000,
  });
}

export function useBenchmarkDrawdown(portfolioId, period) {
  return useQuery({
    queryKey: ['drawdown', portfolioId, period],
    queryFn: async () => {
      const { data } = await benchmarks.drawdown(portfolioId, { period });
      return data;
    },
    enabled: !!portfolioId,
    staleTime: 300_000,
  });
}

// ── Tax ──────────────────────────────────────────────────────────

export function useTaxSummary(portfolioId, params) {
  return useQuery({
    queryKey: ['taxSummary', portfolioId, params],
    queryFn: async () => {
      const { data } = await tax.summary(portfolioId, params);
      return data;
    },
    enabled: !!portfolioId,
    staleTime: 300_000,
  });
}

export function useTaxHarvest(portfolioId) {
  return useQuery({
    queryKey: ['taxHarvest', portfolioId],
    queryFn: async () => {
      const { data } = await tax.harvest(portfolioId);
      return data;
    },
    enabled: !!portfolioId,
    staleTime: 300_000,
  });
}

export function useTaxCalendar(portfolioId) {
  return useQuery({
    queryKey: ['taxCalendar', portfolioId],
    queryFn: async () => {
      const { data } = await tax.calendar(portfolioId);
      return data;
    },
    enabled: !!portfolioId,
  });
}

// ── Dividends ────────────────────────────────────────────────────

export function useDividendPortfolio(portfolioId, params) {
  return useQuery({
    queryKey: ['dividends', portfolioId, params],
    queryFn: async () => {
      const { data } = await dividends.portfolio(portfolioId, params);
      return data;
    },
    enabled: !!portfolioId,
    staleTime: 300_000,
  });
}

export function useDividendProjection(portfolioId, params) {
  return useQuery({
    queryKey: ['dividendProjection', portfolioId, params],
    queryFn: async () => {
      const { data } = await dividends.projection(portfolioId, params);
      return data;
    },
    enabled: !!portfolioId,
    staleTime: 300_000,
  });
}

export function useDividendCalendar(portfolioId) {
  return useQuery({
    queryKey: ['dividendCalendar', portfolioId],
    queryFn: async () => {
      const { data } = await dividends.calendar(portfolioId);
      return data;
    },
    enabled: !!portfolioId,
  });
}

export function useDividendYield(portfolioId) {
  return useQuery({
    queryKey: ['dividendYield', portfolioId],
    queryFn: async () => {
      const { data } = await dividends.yield(portfolioId);
      return data;
    },
    enabled: !!portfolioId,
  });
}

export function useDripSimulate() {
  return useMutation({
    mutationFn: ({ portfolioId, data }) =>
      dividends.dripSimulate(portfolioId, data),
  });
}

// ── Net Worth ────────────────────────────────────────────────────

export function useNetWorth() {
  return useQuery({
    queryKey: ['netWorth'],
    queryFn: async () => {
      const { data } = await netWorth.summary();
      return data;
    },
    staleTime: 120_000,
  });
}

export function useNetWorthTrend(params) {
  return useQuery({
    queryKey: ['netWorthTrend', params],
    queryFn: async () => {
      const { data } = await netWorth.trend(params);
      return data;
    },
    staleTime: 300_000,
  });
}

export function useGoals() {
  return useQuery({
    queryKey: ['goals'],
    queryFn: async () => {
      const { data } = await netWorth.listGoals();
      return data;
    },
    staleTime: 120_000,
  });
}

export function useAddAsset() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data) => netWorth.addAsset(data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['netWorth'] }),
  });
}

export function useAddLiability() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data) => netWorth.addLiability(data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['netWorth'] }),
  });
}

export function useCreateGoal() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data) => netWorth.createGoal(data),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['goals'] }),
  });
}

// ── Crypto ───────────────────────────────────────────────────────

export function useCryptoPortfolio(portfolioId) {
  return useQuery({
    queryKey: ['cryptoPortfolio', portfolioId],
    queryFn: async () => {
      const { data } = await crypto.portfolio(portfolioId);
      return data;
    },
    enabled: !!portfolioId,
    staleTime: 30_000,
    refetchInterval: 60_000,
  });
}

export function useCryptoPrices(symbols) {
  return useQuery({
    queryKey: ['cryptoPrices', symbols],
    queryFn: async () => {
      const { data } = await crypto.prices(symbols);
      return data;
    },
    enabled: symbols?.length > 0,
    staleTime: 15_000,
    refetchInterval: 30_000,
  });
}

export function useAddCryptoHolding() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ portfolioId, data }) =>
      crypto.addHolding(portfolioId, data),
    onSuccess: (_, { portfolioId }) =>
      queryClient.invalidateQueries({
        queryKey: ['cryptoPortfolio', portfolioId],
      }),
  });
}

export function useSyncCrypto() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (portfolioId) => crypto.sync(portfolioId),
    onSuccess: (_, portfolioId) =>
      queryClient.invalidateQueries({
        queryKey: ['cryptoPortfolio', portfolioId],
      }),
  });
}

// ── Rebalancing ──────────────────────────────────────────────────

export function useAllocation(portfolioId) {
  return useQuery({
    queryKey: ['allocation', portfolioId],
    queryFn: async () => {
      const { data } = await (await import('../api/endpoints')).rebalancing.allocation(portfolioId);
      return data;
    },
    enabled: !!portfolioId,
  });
}

export function useDrift(portfolioId) {
  return useQuery({
    queryKey: ['drift', portfolioId],
    queryFn: async () => {
      const { data } = await (await import('../api/endpoints')).rebalancing.drift(portfolioId);
      return data;
    },
    enabled: !!portfolioId,
  });
}

export function useTargetAllocation(portfolioId) {
  return useQuery({
    queryKey: ['targetAllocation', portfolioId],
    queryFn: async () => {
      const { data } = await (await import('../api/endpoints')).rebalancing.getTarget(portfolioId);
      return data;
    },
    enabled: !!portfolioId,
  });
}

// ── Simulation ───────────────────────────────────────────────────

export function useMonteCarlo() {
  return useMutation({
    mutationFn: (data) => (import('../api/endpoints')).then((m) => m.simulation.monteCarlo(data)),
  });
}

export function useRetirementSim() {
  return useMutation({
    mutationFn: (data) => (import('../api/endpoints')).then((m) => m.simulation.retirement(data)),
  });
}

export function useWhatIf() {
  return useMutation({
    mutationFn: (data) => (import('../api/endpoints')).then((m) => m.simulation.whatIf(data)),
  });
}
