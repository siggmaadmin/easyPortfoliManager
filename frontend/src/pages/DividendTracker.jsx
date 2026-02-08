import React, { useState } from 'react';
import {
  Box,
  Typography,
  Card,
  CardContent,
  Grid,
  Skeleton,
  TextField,
  Slider,
  Button,
  Chip,
} from '@mui/material';
import PaymentsIcon from '@mui/icons-material/Payments';
import TrendingUpIcon from '@mui/icons-material/TrendingUp';
import CalendarMonthIcon from '@mui/icons-material/CalendarMonth';
import AutorenewIcon from '@mui/icons-material/Autorenew';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  LineChart,
  Line,
  Legend,
  AreaChart,
  Area,
} from 'recharts';
import {
  usePortfolios,
  useDividendPortfolio,
  useDividendProjection,
  useDividendYield,
  useDripSimulate,
} from '../hooks/useAPI';
import usePortfolioStore from '../stores/portfolioStore';
import DividendCalendar from '../components/DividendCalendar';

const fmt = (v) => {
  if (v == null) return '--';
  return `$${Number(v).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
};

export default function DividendTracker() {
  const { data: portfoliosList } = usePortfolios();
  const selectedPortfolio = usePortfolioStore((s) => s.selectedPortfolio);
  const portfolioId = selectedPortfolio?.id || portfoliosList?.[0]?.id;

  const { data: dividendData, isLoading } = useDividendPortfolio(portfolioId);
  const { data: projection } = useDividendProjection(portfolioId);
  const { data: yieldData } = useDividendYield(portfolioId);
  const dripMutation = useDripSimulate();

  const [dripYears, setDripYears] = useState(10);
  const [dripRate, setDripRate] = useState(100);
  const [dripResult, setDripResult] = useState(null);

  const summary = dividendData || {};
  const totalIncome = summary.total_income || 0;
  const ytdIncome = summary.ytd_income || 0;
  const avgYield = yieldData?.average_yield || summary.avg_yield || 0;
  const monthlyHistory = summary.monthly_history || [];
  const upcoming = summary.upcoming || [];

  const projectionData = projection?.projection || projection || [];

  const handleDripSimulate = () => {
    if (!portfolioId) return;
    dripMutation.mutate(
      { portfolioId, data: { years: dripYears, reinvest_pct: dripRate } },
      {
        onSuccess: (res) => setDripResult(res.data),
      }
    );
  };

  const dripChartData = dripResult?.projections || dripResult || [];

  return (
    <Box>
      <Typography variant="h4" fontWeight={700} className="mb-1">
        Dividend Tracker
      </Typography>
      <Typography variant="body2" color="text.secondary" className="mb-6">
        Track dividend income, projections, and DRIP simulations
      </Typography>

      {/* Summary cards */}
      <Grid container spacing={3} sx={{ mb: 4 }}>
        <Grid item xs={12} sm={6} md={3}>
          {isLoading ? <Skeleton height={120} /> : (
            <Card className="hover-card" sx={{ height: '100%' }}>
              <CardContent>
                <Box className="flex items-center gap-1 mb-1">
                  <PaymentsIcon fontSize="small" color="primary" />
                  <Typography variant="caption" color="text.secondary">Total Income</Typography>
                </Box>
                <Typography variant="h5" fontWeight={700} color="success.main">
                  {fmt(totalIncome)}
                </Typography>
              </CardContent>
            </Card>
          )}
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          {isLoading ? <Skeleton height={120} /> : (
            <Card className="hover-card" sx={{ height: '100%' }}>
              <CardContent>
                <Box className="flex items-center gap-1 mb-1">
                  <CalendarMonthIcon fontSize="small" color="primary" />
                  <Typography variant="caption" color="text.secondary">YTD Income</Typography>
                </Box>
                <Typography variant="h5" fontWeight={700}>
                  {fmt(ytdIncome)}
                </Typography>
              </CardContent>
            </Card>
          )}
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          {isLoading ? <Skeleton height={120} /> : (
            <Card className="hover-card" sx={{ height: '100%' }}>
              <CardContent>
                <Box className="flex items-center gap-1 mb-1">
                  <TrendingUpIcon fontSize="small" color="primary" />
                  <Typography variant="caption" color="text.secondary">Avg Yield</Typography>
                </Box>
                <Typography variant="h5" fontWeight={700}>
                  {avgYield.toFixed(2)}%
                </Typography>
              </CardContent>
            </Card>
          )}
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          {isLoading ? <Skeleton height={120} /> : (
            <Card className="hover-card" sx={{ height: '100%' }}>
              <CardContent>
                <Box className="flex items-center gap-1 mb-1">
                  <PaymentsIcon fontSize="small" color="primary" />
                  <Typography variant="caption" color="text.secondary">Next Payout</Typography>
                </Box>
                <Typography variant="h5" fontWeight={700}>
                  {upcoming[0] ? fmt(upcoming[0].amount) : '--'}
                </Typography>
                <Typography variant="caption" color="text.secondary">
                  {upcoming[0]?.date || ''}
                </Typography>
              </CardContent>
            </Card>
          )}
        </Grid>
      </Grid>

      <Grid container spacing={3}>
        {/* Monthly dividend bar chart */}
        <Grid item xs={12} md={8}>
          <Card sx={{ mb: 3 }}>
            <CardContent>
              <Typography variant="h6" fontWeight={600} className="mb-3">
                Monthly Dividend Income
              </Typography>
              {monthlyHistory.length === 0 ? (
                <Box className="flex items-center justify-center" sx={{ height: 300 }}>
                  <Typography color="text.secondary">No dividend history yet</Typography>
                </Box>
              ) : (
                <ResponsiveContainer width="100%" height={300}>
                  <BarChart data={monthlyHistory}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `$${v}`} />
                    <Tooltip formatter={(v) => [`$${v.toFixed(2)}`, 'Income']} />
                    <Bar dataKey="amount" fill="#4caf50" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              )}
            </CardContent>
          </Card>
        </Grid>

        {/* Upcoming dividends calendar */}
        <Grid item xs={12} md={4}>
          <DividendCalendar payments={upcoming} />
        </Grid>

        {/* Projection */}
        <Grid item xs={12} md={6}>
          <Card sx={{ mb: 3 }}>
            <CardContent>
              <Typography variant="h6" fontWeight={600} className="mb-3">
                Income Projection
              </Typography>
              {projectionData.length === 0 ? (
                <Box className="flex items-center justify-center" sx={{ height: 280 }}>
                  <Typography color="text.secondary">No projection data available</Typography>
                </Box>
              ) : (
                <ResponsiveContainer width="100%" height={280}>
                  <AreaChart data={projectionData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="year" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `$${v >= 1000 ? `${(v / 1000).toFixed(0)}K` : v}`} />
                    <Tooltip formatter={(v) => [`$${v.toFixed(2)}`, 'Projected Income']} />
                    <Area
                      type="monotone"
                      dataKey="income"
                      stroke="#1976d2"
                      fill="#1976d215"
                      strokeWidth={2}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              )}
            </CardContent>
          </Card>
        </Grid>

        {/* DRIP Simulator */}
        <Grid item xs={12} md={6}>
          <Card sx={{ mb: 3 }}>
            <CardContent>
              <Box className="flex items-center gap-2 mb-3">
                <AutorenewIcon color="primary" />
                <Typography variant="h6" fontWeight={600}>
                  DRIP Simulator
                </Typography>
              </Box>

              <Box className="mb-4">
                <Typography variant="body2" color="text.secondary" gutterBottom>
                  Years to Simulate: {dripYears}
                </Typography>
                <Slider
                  value={dripYears}
                  onChange={(_, v) => setDripYears(v)}
                  min={1}
                  max={30}
                  step={1}
                  valueLabelDisplay="auto"
                  sx={{ mb: 2 }}
                />
                <Typography variant="body2" color="text.secondary" gutterBottom>
                  Reinvestment Rate: {dripRate}%
                </Typography>
                <Slider
                  value={dripRate}
                  onChange={(_, v) => setDripRate(v)}
                  min={0}
                  max={100}
                  step={10}
                  valueLabelDisplay="auto"
                  sx={{ mb: 2 }}
                />
                <Button
                  variant="contained"
                  onClick={handleDripSimulate}
                  disabled={dripMutation.isPending}
                  startIcon={<AutorenewIcon />}
                >
                  Simulate
                </Button>
              </Box>

              {dripChartData.length > 0 && (
                <ResponsiveContainer width="100%" height={200}>
                  <LineChart data={dripChartData}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="year" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => `$${v >= 1000 ? `${(v / 1000).toFixed(0)}K` : v}`} />
                    <Tooltip formatter={(v) => [`$${Number(v).toFixed(2)}`, '']} />
                    <Legend />
                    <Line type="monotone" dataKey="income" name="Annual Income" stroke="#4caf50" strokeWidth={2} dot={false} />
                    <Line type="monotone" dataKey="portfolio_value" name="Portfolio Value" stroke="#1976d2" strokeWidth={2} dot={false} />
                  </LineChart>
                </ResponsiveContainer>
              )}
            </CardContent>
          </Card>
        </Grid>

        {/* Yield analytics */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" fontWeight={600} className="mb-3">
                Yield Analytics
              </Typography>
              <Grid container spacing={2}>
                {(yieldData?.holdings || []).map((h, i) => (
                  <Grid item xs={6} sm={4} md={3} lg={2} key={h.symbol || i}>
                    <Card variant="outlined">
                      <CardContent sx={{ py: 1.5, '&:last-child': { pb: 1.5 } }}>
                        <Typography variant="subtitle2" fontWeight={700}>
                          {h.symbol}
                        </Typography>
                        <Typography variant="h6" fontWeight={700} color="success.main">
                          {(h.yield || 0).toFixed(2)}%
                        </Typography>
                        <Typography variant="caption" color="text.secondary">
                          {fmt(h.annual_income)} / yr
                        </Typography>
                      </CardContent>
                    </Card>
                  </Grid>
                ))}
                {(!yieldData?.holdings || yieldData.holdings.length === 0) && (
                  <Grid item xs={12}>
                    <Typography color="text.secondary" className="text-center py-4">
                      No yield data available
                    </Typography>
                  </Grid>
                )}
              </Grid>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
}
