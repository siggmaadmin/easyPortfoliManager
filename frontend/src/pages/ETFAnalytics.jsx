import React, { useState, useMemo } from 'react';
import {
  Box,
  Typography,
  Card,
  CardContent,
  Grid,
  TextField,
  Button,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Skeleton,
  Chip,
  Alert,
  Paper,
  InputAdornment,
} from '@mui/material';
import SearchIcon from '@mui/icons-material/Search';
import PieChartIcon from '@mui/icons-material/PieChart';
import WarningAmberIcon from '@mui/icons-material/WarningAmber';
import { etf } from '../api/endpoints';
import { usePortfolios } from '../hooks/useAPI';
import usePortfolioStore from '../stores/portfolioStore';

function OverlapHeatmap({ matrix = [], symbols = [] }) {
  if (symbols.length === 0) return null;

  const getColor = (val) => {
    if (val >= 80) return '#c62828';
    if (val >= 60) return '#e53935';
    if (val >= 40) return '#ff7043';
    if (val >= 20) return '#ffcc02';
    return '#66bb6a';
  };

  return (
    <TableContainer sx={{ maxWidth: '100%', overflow: 'auto' }}>
      <Table size="small">
        <TableHead>
          <TableRow>
            <TableCell sx={{ fontWeight: 700 }} />
            {symbols.map((s) => (
              <TableCell key={s} align="center" sx={{ fontWeight: 700, minWidth: 70 }}>
                {s}
              </TableCell>
            ))}
          </TableRow>
        </TableHead>
        <TableBody>
          {symbols.map((row, ri) => (
            <TableRow key={row}>
              <TableCell sx={{ fontWeight: 700 }}>{row}</TableCell>
              {symbols.map((col, ci) => {
                const val = matrix[ri]?.[ci] ?? (ri === ci ? 100 : 0);
                return (
                  <TableCell
                    key={col}
                    align="center"
                    sx={{
                      bgcolor: getColor(val),
                      color: '#fff',
                      fontWeight: 700,
                      fontSize: '0.8rem',
                    }}
                  >
                    {val.toFixed(0)}%
                  </TableCell>
                );
              })}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  );
}

function DiversificationGauge({ score = 0 }) {
  const getColor = () => {
    if (score >= 80) return '#4caf50';
    if (score >= 60) return '#ff9800';
    return '#f44336';
  };

  const getLabel = () => {
    if (score >= 80) return 'Excellent';
    if (score >= 60) return 'Good';
    if (score >= 40) return 'Fair';
    return 'Poor';
  };

  return (
    <Box className="flex flex-col items-center">
      <Box
        sx={{
          width: 140,
          height: 140,
          borderRadius: '50%',
          border: `8px solid ${getColor()}`,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          flexDirection: 'column',
          mb: 1,
        }}
      >
        <Typography variant="h4" fontWeight={800} sx={{ color: getColor() }}>
          {score}
        </Typography>
        <Typography variant="caption" color="text.secondary">
          / 100
        </Typography>
      </Box>
      <Chip label={getLabel()} sx={{ bgcolor: getColor(), color: '#fff', fontWeight: 700 }} />
    </Box>
  );
}

export default function ETFAnalytics() {
  const { data: portfoliosList } = usePortfolios();
  const selectedPortfolio = usePortfolioStore((s) => s.selectedPortfolio);
  const portfolioId = selectedPortfolio?.id || portfoliosList?.[0]?.id;

  const [etfSymbol, setEtfSymbol] = useState('');
  const [decomposition, setDecomposition] = useState(null);
  const [loadingDecomp, setLoadingDecomp] = useState(false);

  const [overlapSymbols, setOverlapSymbols] = useState('');
  const [overlapData, setOverlapData] = useState(null);
  const [loadingOverlap, setLoadingOverlap] = useState(false);

  const [diversification, setDiversification] = useState(null);
  const [loadingDiv, setLoadingDiv] = useState(false);

  const handleDecompose = async () => {
    if (!etfSymbol.trim()) return;
    setLoadingDecomp(true);
    try {
      const { data } = await etf.decompose(etfSymbol.trim().toUpperCase());
      setDecomposition(data);
    } catch {
      setDecomposition({ holdings: [] });
    }
    setLoadingDecomp(false);
  };

  const handleOverlap = async () => {
    const symbols = overlapSymbols.split(',').map((s) => s.trim().toUpperCase()).filter(Boolean);
    if (symbols.length < 2) return;
    setLoadingOverlap(true);
    try {
      const { data } = await etf.overlap(symbols);
      setOverlapData({ ...data, symbols });
    } catch {
      setOverlapData({ matrix: [], symbols, warnings: [] });
    }
    setLoadingOverlap(false);
  };

  const handleDiversification = async () => {
    if (!portfolioId) return;
    setLoadingDiv(true);
    try {
      const { data } = await etf.diversification(portfolioId);
      setDiversification(data);
    } catch {
      setDiversification({ score: 0 });
    }
    setLoadingDiv(false);
  };

  const holdings = decomposition?.holdings || [];
  const warnings = overlapData?.warnings || [];

  return (
    <Box>
      <Typography variant="h4" fontWeight={700} className="mb-1">
        ETF Analytics
      </Typography>
      <Typography variant="body2" color="text.secondary" className="mb-6">
        Decompose ETF holdings, analyze overlap, and measure diversification
      </Typography>

      <Grid container spacing={3}>
        {/* Decomposition */}
        <Grid item xs={12} md={7}>
          <Card sx={{ mb: 3 }}>
            <CardContent>
              <Typography variant="h6" fontWeight={600} className="mb-3">
                Holdings Decomposition
              </Typography>
              <Box className="flex gap-2 mb-3">
                <TextField
                  size="small"
                  placeholder="Enter ETF symbol (e.g., SPY)"
                  value={etfSymbol}
                  onChange={(e) => setEtfSymbol(e.target.value)}
                  sx={{ flex: 1 }}
                  InputProps={{
                    startAdornment: (
                      <InputAdornment position="start">
                        <SearchIcon fontSize="small" />
                      </InputAdornment>
                    ),
                  }}
                  onKeyDown={(e) => e.key === 'Enter' && handleDecompose()}
                />
                <Button variant="contained" onClick={handleDecompose} disabled={loadingDecomp}>
                  Decompose
                </Button>
              </Box>

              {loadingDecomp ? (
                <Box>{[1, 2, 3, 4, 5].map((i) => <Skeleton key={i} height={40} sx={{ mb: 1 }} />)}</Box>
              ) : holdings.length > 0 ? (
                <TableContainer sx={{ maxHeight: 400 }}>
                  <Table size="small" stickyHeader>
                    <TableHead>
                      <TableRow>
                        <TableCell sx={{ fontWeight: 700 }}>#</TableCell>
                        <TableCell sx={{ fontWeight: 700 }}>Symbol</TableCell>
                        <TableCell sx={{ fontWeight: 700 }}>Name</TableCell>
                        <TableCell align="right" sx={{ fontWeight: 700 }}>Weight</TableCell>
                        <TableCell sx={{ fontWeight: 700 }}>Sector</TableCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {holdings.map((h, i) => (
                        <TableRow key={h.symbol || i} hover>
                          <TableCell>{i + 1}</TableCell>
                          <TableCell>
                            <Typography variant="body2" fontWeight={600}>{h.symbol}</Typography>
                          </TableCell>
                          <TableCell>
                            <Typography variant="body2" noWrap sx={{ maxWidth: 160 }}>{h.name || '--'}</Typography>
                          </TableCell>
                          <TableCell align="right">
                            <Typography variant="body2" fontWeight={600}>
                              {(h.weight || 0).toFixed(2)}%
                            </Typography>
                          </TableCell>
                          <TableCell>
                            <Chip label={h.sector || 'N/A'} size="small" variant="outlined" />
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </TableContainer>
              ) : decomposition ? (
                <Typography color="text.secondary" className="text-center py-4">No holdings data found</Typography>
              ) : null}
            </CardContent>
          </Card>
        </Grid>

        {/* Diversification score */}
        <Grid item xs={12} md={5}>
          <Card sx={{ mb: 3 }}>
            <CardContent sx={{ textAlign: 'center' }}>
              <Box className="flex items-center gap-2 mb-3 justify-center">
                <PieChartIcon color="primary" />
                <Typography variant="h6" fontWeight={600}>Diversification Score</Typography>
              </Box>

              <Button
                variant="outlined"
                onClick={handleDiversification}
                disabled={loadingDiv || !portfolioId}
                sx={{ mb: 3 }}
              >
                Analyze Portfolio
              </Button>

              {loadingDiv ? (
                <Skeleton variant="circular" width={140} height={140} sx={{ mx: 'auto' }} />
              ) : diversification ? (
                <DiversificationGauge score={diversification.score || 0} />
              ) : (
                <Typography variant="body2" color="text.secondary" className="py-4">
                  Click &quot;Analyze Portfolio&quot; to calculate diversification score
                </Typography>
              )}

              {diversification?.recommendations && (
                <Box className="mt-3 text-left">
                  {diversification.recommendations.map((r, i) => (
                    <Alert key={i} severity="info" sx={{ mb: 1, fontSize: '0.8rem' }}>
                      {r}
                    </Alert>
                  ))}
                </Box>
              )}
            </CardContent>
          </Card>
        </Grid>

        {/* Overlap analysis */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" fontWeight={600} className="mb-3">
                Overlap Heatmap
              </Typography>
              <Box className="flex gap-2 mb-3">
                <TextField
                  size="small"
                  placeholder="Enter ETF symbols separated by commas (e.g., SPY, QQQ, VTI)"
                  value={overlapSymbols}
                  onChange={(e) => setOverlapSymbols(e.target.value)}
                  sx={{ flex: 1 }}
                  onKeyDown={(e) => e.key === 'Enter' && handleOverlap()}
                />
                <Button variant="contained" onClick={handleOverlap} disabled={loadingOverlap}>
                  Analyze Overlap
                </Button>
              </Box>

              {loadingOverlap ? (
                <Skeleton variant="rectangular" height={200} />
              ) : overlapData ? (
                <Box>
                  <OverlapHeatmap
                    matrix={overlapData.matrix || []}
                    symbols={overlapData.symbols || []}
                  />

                  {warnings.length > 0 && (
                    <Box className="mt-3">
                      {warnings.map((w, i) => (
                        <Alert key={i} severity="warning" icon={<WarningAmberIcon />} sx={{ mb: 1 }}>
                          {w}
                        </Alert>
                      ))}
                    </Box>
                  )}
                </Box>
              ) : (
                <Typography color="text.secondary" className="text-center py-4">
                  Enter at least 2 ETF symbols to see their overlap
                </Typography>
              )}
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
}
