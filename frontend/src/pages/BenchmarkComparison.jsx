import React, { useState } from 'react';
import {
  Box,
  Typography,
  Card,
  CardContent,
  Grid,
  Chip,
  Skeleton,
} from '@mui/material';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  AreaChart,
  Area,
  Cell,
} from 'recharts';
import {
  usePortfolios,
  useBenchmarkComparison,
  useBenchmarkRiskMetrics,
  useBenchmarkAttribution,
  useBenchmarkDrawdown,
} from '../hooks/useAPI';
import usePortfolioStore from '../stores/portfolioStore';
import BenchmarkOverlay from '../components/BenchmarkOverlay';

const PERIODS = [
  { value: '1M', label: '1M' },
  { value: '3M', label: '3M' },
  { value: '6M', label: '6M' },
  { value: '1Y', label: '1Y' },
  { value: '3Y', label: '3Y' },
  { value: '5Y', label: '5Y' },
  { value: 'ALL', label: 'ALL' },
];

function MetricCard({ label, value, description, color }) {
  return (
    <Card variant="outlined" className="hover-card" sx={{ height: '100%' }}>
      <CardContent sx={{ textAlign: 'center' }}>
        <Typography variant="caption" color="text.secondary">
          {label}
        </Typography>
        <Typography variant="h5" fontWeight={700} sx={{ color, my: 0.5 }}>
          {value ?? '--'}
        </Typography>
        {description && (
          <Typography variant="caption" color="text.secondary">
            {description}
          </Typography>
        )}
      </CardContent>
    </Card>
  );
}

export default function BenchmarkComparison() {
  const { data: portfoliosList } = usePortfolios();
  const selectedPortfolio = usePortfolioStore((s) => s.selectedPortfolio);
  const portfolioId = selectedPortfolio?.id || portfoliosList?.[0]?.id;

  const [period, setPeriod] = useState('1Y');

  const { data: comparison, isLoading: loadingComp } = useBenchmarkComparison(portfolioId, period);
  const { data: riskData, isLoading: loadingRisk } = useBenchmarkRiskMetrics(portfolioId, period);
  const { data: attribution } = useBenchmarkAttribution(portfolioId, period);
  const { data: drawdown } = useBenchmarkDrawdown(portfolioId, period);

  const comparisonData = comparison?.series || comparison || [];
  const risk = riskData || {};
  const attributionData = attribution?.factors || attribution || [];
  const drawdownData = drawdown?.series || drawdown || [];

  const getMetricColor = (label, val) => {
    if (val == null) return undefined;
    if (label === 'Alpha') return val >= 0 ? '#4caf50' : '#f44336';
    if (label === 'Sharpe' || label === 'Sortino') return val >= 1 ? '#4caf50' : val >= 0 ? '#ff9800' : '#f44336';
    return '#1976d2';
  };

  return (
    <Box>
      <Typography variant="h4" fontWeight={700} className="mb-1">
        Benchmark Comparison
      </Typography>
      <Typography variant="body2" color="text.secondary" className="mb-6">
        Compare your portfolio against market benchmarks
      </Typography>

      {/* Period selector */}
      <Box className="flex gap-1 mb-4">
        {PERIODS.map((p) => (
          <Chip
            key={p.value}
            label={p.label}
            size="small"
            variant={period === p.value ? 'filled' : 'outlined'}
            color={period === p.value ? 'primary' : 'default'}
            onClick={() => setPeriod(p.value)}
            sx={{ fontWeight: 600 }}
          />
        ))}
      </Box>

      {/* Overlay chart */}
      <Card sx={{ mb: 3 }}>
        <CardContent>
          {loadingComp ? (
            <Skeleton variant="rectangular" height={360} />
          ) : (
            <BenchmarkOverlay
              data={comparisonData}
              title="Portfolio vs Benchmark"
              height={360}
            />
          )}
        </CardContent>
      </Card>

      {/* Risk metrics */}
      <Typography variant="h6" fontWeight={600} className="mb-3">
        Risk Metrics
      </Typography>
      <Grid container spacing={2} sx={{ mb: 4 }}>
        {[
          { label: 'Sharpe Ratio', value: risk.sharpe?.toFixed(2), desc: 'Risk-adjusted return' },
          { label: 'Sortino Ratio', value: risk.sortino?.toFixed(2), desc: 'Downside risk-adjusted' },
          { label: 'Alpha', value: risk.alpha != null ? `${risk.alpha >= 0 ? '+' : ''}${risk.alpha.toFixed(2)}%` : undefined, desc: 'Excess return' },
          { label: 'Beta', value: risk.beta?.toFixed(2), desc: 'Market sensitivity' },
          { label: 'Treynor Ratio', value: risk.treynor?.toFixed(2), desc: 'Return per unit of systematic risk' },
          { label: 'Max Drawdown', value: risk.max_drawdown != null ? `${risk.max_drawdown.toFixed(2)}%` : undefined, desc: 'Largest peak-to-trough' },
          { label: 'Std Deviation', value: risk.std_deviation != null ? `${risk.std_deviation.toFixed(2)}%` : undefined, desc: 'Volatility' },
          { label: 'Tracking Error', value: risk.tracking_error != null ? `${risk.tracking_error.toFixed(2)}%` : undefined, desc: 'vs benchmark' },
        ].map((m) => (
          <Grid item xs={6} sm={4} md={3} key={m.label}>
            {loadingRisk ? (
              <Skeleton height={100} />
            ) : (
              <MetricCard
                label={m.label}
                value={m.value}
                description={m.desc}
                color={getMetricColor(m.label, parseFloat(m.value))}
              />
            )}
          </Grid>
        ))}
      </Grid>

      <Grid container spacing={3}>
        {/* Return attribution waterfall */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" fontWeight={600} className="mb-3">
                Return Attribution
              </Typography>
              {attributionData.length === 0 ? (
                <Box className="flex items-center justify-center" sx={{ height: 300 }}>
                  <Typography color="text.secondary">No attribution data</Typography>
                </Box>
              ) : (
                <ResponsiveContainer width="100%" height={300}>
                  <BarChart data={attributionData} layout="vertical">
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis type="number" tick={{ fontSize: 11 }} tickFormatter={(v) => `${v}%`} />
                    <YAxis type="category" dataKey="factor" tick={{ fontSize: 11 }} width={100} />
                    <Tooltip formatter={(v) => [`${v.toFixed(2)}%`, 'Contribution']} />
                    <Bar dataKey="contribution" radius={[0, 4, 4, 0]}>
                      {attributionData.map((entry, i) => (
                        <Cell
                          key={i}
                          fill={entry.contribution >= 0 ? '#4caf50' : '#f44336'}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              )}
            </CardContent>
          </Card>
        </Grid>

        {/* Drawdown chart */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Typography variant="h6" fontWeight={600} className="mb-3">
                Drawdown Chart
              </Typography>
              {drawdownData.length === 0 ? (
                <Box className="flex items-center justify-center" sx={{ height: 300 }}>
                  <Typography color="text.secondary">No drawdown data</Typography>
                </Box>
              ) : (
                <ResponsiveContainer width="100%" height={300}>
                  <AreaChart data={drawdownData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `${v}%`} />
                    <Tooltip formatter={(v) => [`${v.toFixed(2)}%`, 'Drawdown']} />
                    <Area
                      type="monotone"
                      dataKey="drawdown"
                      stroke="#f44336"
                      fill="#f4433620"
                      strokeWidth={2}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              )}
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
}
