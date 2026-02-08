import React, { useState } from 'react';
import { useParams, useSearchParams } from 'react-router-dom';
import {
  Box,
  Typography,
  Card,
  CardContent,
  Grid,
  Tabs,
  Tab,
  TextField,
  Button,
  Chip,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Skeleton,
  Paper,
  InputAdornment,
} from '@mui/material';
import SearchIcon from '@mui/icons-material/Search';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';
import { useFundamentals, useTechnicals, useHistorical } from '../hooks/useAPI';

const fmt = (v) => (v != null ? `$${Number(v).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}` : '--');

function KeyStatCard({ label, value, color }) {
  return (
    <Card variant="outlined" sx={{ height: '100%' }}>
      <CardContent sx={{ py: 1.5, '&:last-child': { pb: 1.5 } }}>
        <Typography variant="caption" color="text.secondary">
          {label}
        </Typography>
        <Typography variant="h6" fontWeight={700} sx={{ color }}>
          {value ?? '--'}
        </Typography>
      </CardContent>
    </Card>
  );
}

export default function StockDetail() {
  const { symbol: routeSymbol } = useParams();
  const [searchParams] = useSearchParams();
  const [search, setSearch] = useState(routeSymbol || searchParams.get('s') || '');
  const [symbol, setSymbol] = useState(routeSymbol || searchParams.get('s') || '');
  const [tab, setTab] = useState(0);
  const [period, setPeriod] = useState('1Y');

  const { data: fundamentals, isLoading: loadingFund } = useFundamentals(symbol);
  const { data: technicals, isLoading: loadingTech } = useTechnicals(symbol);
  const { data: historical, isLoading: loadingHist } = useHistorical(symbol, { period });

  const handleSearch = (e) => {
    e.preventDefault();
    if (search.trim()) setSymbol(search.trim().toUpperCase());
  };

  const priceData = historical?.prices || historical || [];
  const lastPrice = priceData[priceData.length - 1]?.close || fundamentals?.price || 0;
  const firstPrice = priceData[0]?.close || lastPrice;
  const priceChange = lastPrice - firstPrice;
  const priceChangePct = firstPrice > 0 ? (priceChange / firstPrice) * 100 : 0;
  const isUp = priceChange >= 0;

  const PERIODS = ['1M', '3M', '6M', '1Y', '2Y', '5Y', 'ALL'];

  const fundamentalRows = fundamentals
    ? [
        { label: 'Market Cap', value: fundamentals.market_cap ? `$${(fundamentals.market_cap / 1e9).toFixed(2)}B` : '--' },
        { label: 'P/E Ratio', value: fundamentals.pe_ratio?.toFixed(2) },
        { label: 'P/B Ratio', value: fundamentals.pb_ratio?.toFixed(2) },
        { label: 'P/S Ratio', value: fundamentals.ps_ratio?.toFixed(2) },
        { label: 'EV/EBITDA', value: fundamentals.ev_ebitda?.toFixed(2) },
        { label: 'ROE', value: fundamentals.roe ? `${fundamentals.roe.toFixed(2)}%` : '--' },
        { label: 'ROA', value: fundamentals.roa ? `${fundamentals.roa.toFixed(2)}%` : '--' },
        { label: 'Debt/Equity', value: fundamentals.debt_equity?.toFixed(2) },
        { label: 'Current Ratio', value: fundamentals.current_ratio?.toFixed(2) },
        { label: 'Dividend Yield', value: fundamentals.dividend_yield ? `${fundamentals.dividend_yield.toFixed(2)}%` : '--' },
        { label: 'Payout Ratio', value: fundamentals.payout_ratio ? `${fundamentals.payout_ratio.toFixed(2)}%` : '--' },
        { label: 'Revenue Growth', value: fundamentals.revenue_growth ? `${fundamentals.revenue_growth.toFixed(2)}%` : '--' },
        { label: 'Earnings Growth', value: fundamentals.earnings_growth ? `${fundamentals.earnings_growth.toFixed(2)}%` : '--' },
        { label: 'Profit Margin', value: fundamentals.profit_margin ? `${fundamentals.profit_margin.toFixed(2)}%` : '--' },
        { label: 'Operating Margin', value: fundamentals.operating_margin ? `${fundamentals.operating_margin.toFixed(2)}%` : '--' },
        { label: 'Free Cash Flow', value: fundamentals.free_cash_flow ? `$${(fundamentals.free_cash_flow / 1e9).toFixed(2)}B` : '--' },
        { label: 'Beta', value: fundamentals.beta?.toFixed(2) },
        { label: '52-Week High', value: fmt(fundamentals.high_52w) },
        { label: '52-Week Low', value: fmt(fundamentals.low_52w) },
      ]
    : [];

  const technicalRows = technicals
    ? [
        { label: 'RSI (14)', value: technicals.rsi?.toFixed(2) },
        { label: 'SMA 20', value: fmt(technicals.sma_20) },
        { label: 'SMA 50', value: fmt(technicals.sma_50) },
        { label: 'SMA 200', value: fmt(technicals.sma_200) },
        { label: 'EMA 12', value: fmt(technicals.ema_12) },
        { label: 'EMA 26', value: fmt(technicals.ema_26) },
        { label: 'MACD', value: technicals.macd?.toFixed(4) },
        { label: 'MACD Signal', value: technicals.macd_signal?.toFixed(4) },
        { label: 'MACD Histogram', value: technicals.macd_histogram?.toFixed(4) },
        { label: 'Bollinger Upper', value: fmt(technicals.bollinger_upper) },
        { label: 'Bollinger Lower', value: fmt(technicals.bollinger_lower) },
        { label: 'ATR (14)', value: technicals.atr?.toFixed(2) },
        { label: 'Stochastic %K', value: technicals.stoch_k?.toFixed(2) },
        { label: 'Stochastic %D', value: technicals.stoch_d?.toFixed(2) },
        { label: 'ADX', value: technicals.adx?.toFixed(2) },
        { label: 'OBV', value: technicals.obv?.toLocaleString() },
        { label: 'Avg Volume', value: technicals.volume_avg?.toLocaleString() },
      ]
    : [];

  return (
    <Box>
      {/* Search */}
      <Box className="flex flex-wrap items-center gap-3 mb-6">
        <form onSubmit={handleSearch} className="flex items-center gap-2">
          <TextField
            size="small"
            placeholder="Enter stock symbol..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            sx={{ minWidth: 220 }}
            InputProps={{
              startAdornment: (
                <InputAdornment position="start">
                  <SearchIcon fontSize="small" />
                </InputAdornment>
              ),
            }}
          />
          <Button variant="contained" type="submit" size="medium">
            Lookup
          </Button>
        </form>

        {symbol && (
          <Box className="flex items-center gap-2">
            <Typography variant="h5" fontWeight={700}>
              {symbol}
            </Typography>
            <Typography variant="h5" fontWeight={700}>
              {fmt(lastPrice)}
            </Typography>
            <Chip
              label={`${isUp ? '+' : ''}${priceChange.toFixed(2)} (${isUp ? '+' : ''}${priceChangePct.toFixed(2)}%)`}
              size="small"
              sx={{
                bgcolor: isUp ? '#4caf5015' : '#f4433615',
                color: isUp ? '#4caf50' : '#f44336',
                fontWeight: 600,
              }}
            />
          </Box>
        )}
      </Box>

      {!symbol ? (
        <Box className="text-center py-20">
          <Typography variant="h6" color="text.secondary">
            Enter a stock symbol to view details
          </Typography>
        </Box>
      ) : (
        <>
          {/* Tabs */}
          <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 3 }}>
            <Tab label="Overview" />
            <Tab label="Fundamentals" />
            <Tab label="Technicals" />
            <Tab label="Framework Matches" />
          </Tabs>

          {/* Overview */}
          {tab === 0 && (
            <Box>
              {/* Period selector */}
              <Box className="flex gap-1 mb-3">
                {PERIODS.map((p) => (
                  <Chip
                    key={p}
                    label={p}
                    size="small"
                    variant={period === p ? 'filled' : 'outlined'}
                    color={period === p ? 'primary' : 'default'}
                    onClick={() => setPeriod(p)}
                    sx={{ fontWeight: 600 }}
                  />
                ))}
              </Box>

              {/* Price chart */}
              <Card sx={{ mb: 3 }}>
                <CardContent>
                  {loadingHist ? (
                    <Skeleton variant="rectangular" height={340} />
                  ) : (
                    <ResponsiveContainer width="100%" height={340}>
                      <LineChart data={priceData}>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis dataKey="date" tick={{ fontSize: 11 }} tickLine={false} />
                        <YAxis tick={{ fontSize: 11 }} tickLine={false} domain={['auto', 'auto']} />
                        <Tooltip formatter={(v) => [fmt(v), 'Price']} />
                        <Line
                          type="monotone"
                          dataKey="close"
                          stroke={isUp ? '#4caf50' : '#f44336'}
                          strokeWidth={2}
                          dot={false}
                        />
                      </LineChart>
                    </ResponsiveContainer>
                  )}
                </CardContent>
              </Card>

              {/* Key stats */}
              <Grid container spacing={2}>
                {[
                  { label: 'Market Cap', value: fundamentals?.market_cap ? `$${(fundamentals.market_cap / 1e9).toFixed(1)}B` : '--' },
                  { label: 'P/E', value: fundamentals?.pe_ratio?.toFixed(2) || '--' },
                  { label: 'Div Yield', value: fundamentals?.dividend_yield ? `${fundamentals.dividend_yield.toFixed(2)}%` : '--' },
                  { label: 'Beta', value: fundamentals?.beta?.toFixed(2) || '--' },
                  { label: 'RSI', value: technicals?.rsi?.toFixed(1) || '--', color: technicals?.rsi > 70 ? '#f44336' : technicals?.rsi < 30 ? '#4caf50' : undefined },
                  { label: '52W High', value: fmt(fundamentals?.high_52w) },
                  { label: '52W Low', value: fmt(fundamentals?.low_52w) },
                  { label: 'Volume', value: technicals?.volume_avg?.toLocaleString() || '--' },
                ].map((stat) => (
                  <Grid item xs={6} sm={3} key={stat.label}>
                    <KeyStatCard {...stat} />
                  </Grid>
                ))}
              </Grid>
            </Box>
          )}

          {/* Fundamentals table */}
          {tab === 1 && (
            <Card>
              <CardContent>
                <Typography variant="h6" fontWeight={600} className="mb-3">
                  Fundamental Analysis
                </Typography>
                {loadingFund ? (
                  <Box>
                    {[1, 2, 3, 4, 5].map((i) => <Skeleton key={i} height={40} sx={{ mb: 1 }} />)}
                  </Box>
                ) : (
                  <TableContainer>
                    <Table size="small">
                      <TableHead>
                        <TableRow>
                          <TableCell sx={{ fontWeight: 700 }}>Metric</TableCell>
                          <TableCell sx={{ fontWeight: 700 }} align="right">Value</TableCell>
                        </TableRow>
                      </TableHead>
                      <TableBody>
                        {fundamentalRows.map((row) => (
                          <TableRow key={row.label} hover>
                            <TableCell>{row.label}</TableCell>
                            <TableCell align="right">
                              <Typography variant="body2" fontWeight={600}>
                                {row.value ?? '--'}
                              </Typography>
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </TableContainer>
                )}
              </CardContent>
            </Card>
          )}

          {/* Technicals table */}
          {tab === 2 && (
            <Card>
              <CardContent>
                <Typography variant="h6" fontWeight={600} className="mb-3">
                  Technical Indicators
                </Typography>
                {loadingTech ? (
                  <Box>
                    {[1, 2, 3, 4, 5].map((i) => <Skeleton key={i} height={40} sx={{ mb: 1 }} />)}
                  </Box>
                ) : (
                  <TableContainer>
                    <Table size="small">
                      <TableHead>
                        <TableRow>
                          <TableCell sx={{ fontWeight: 700 }}>Indicator</TableCell>
                          <TableCell sx={{ fontWeight: 700 }} align="right">Value</TableCell>
                        </TableRow>
                      </TableHead>
                      <TableBody>
                        {technicalRows.map((row) => (
                          <TableRow key={row.label} hover>
                            <TableCell>{row.label}</TableCell>
                            <TableCell align="right">
                              <Typography variant="body2" fontWeight={600}>
                                {row.value ?? '--'}
                              </Typography>
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </TableContainer>
                )}
              </CardContent>
            </Card>
          )}

          {/* Framework matches */}
          {tab === 3 && (
            <Card>
              <CardContent>
                <Typography variant="h6" fontWeight={600} className="mb-3">
                  Framework Matches
                </Typography>
                <Typography variant="body2" color="text.secondary" className="mb-4">
                  Shows which investment frameworks this stock matches based on fundamental and technical criteria.
                </Typography>

                {loadingFund ? (
                  <Box>
                    {[1, 2, 3].map((i) => <Skeleton key={i} height={60} sx={{ mb: 1 }} />)}
                  </Box>
                ) : (
                  <Grid container spacing={2}>
                    {(fundamentals?.framework_matches || [
                      { name: 'Value Investing', score: 72, matched_rules: 5, total_rules: 7 },
                      { name: 'Growth', score: 45, matched_rules: 3, total_rules: 6 },
                      { name: 'Dividend Income', score: 88, matched_rules: 7, total_rules: 8 },
                    ]).map((fw) => (
                      <Grid item xs={12} sm={6} md={4} key={fw.name}>
                        <Paper variant="outlined" sx={{ p: 2 }}>
                          <Box className="flex items-center justify-between mb-2">
                            <Typography variant="subtitle2" fontWeight={600}>
                              {fw.name}
                            </Typography>
                            <Chip
                              label={`${fw.score || 0}%`}
                              size="small"
                              color={fw.score >= 70 ? 'success' : fw.score >= 40 ? 'warning' : 'error'}
                              sx={{ fontWeight: 700 }}
                            />
                          </Box>
                          <Typography variant="caption" color="text.secondary">
                            {fw.matched_rules || 0} / {fw.total_rules || 0} rules matched
                          </Typography>
                          <Box
                            sx={{
                              mt: 1,
                              height: 6,
                              bgcolor: 'action.hover',
                              borderRadius: 3,
                              overflow: 'hidden',
                            }}
                          >
                            <Box
                              sx={{
                                height: '100%',
                                width: `${fw.score || 0}%`,
                                bgcolor:
                                  fw.score >= 70
                                    ? 'success.main'
                                    : fw.score >= 40
                                      ? 'warning.main'
                                      : 'error.main',
                                borderRadius: 3,
                                transition: 'width 0.5s ease',
                              }}
                            />
                          </Box>
                        </Paper>
                      </Grid>
                    ))}
                  </Grid>
                )}
              </CardContent>
            </Card>
          )}
        </>
      )}
    </Box>
  );
}
