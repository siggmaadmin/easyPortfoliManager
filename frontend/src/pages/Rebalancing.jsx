import React, { useState, useMemo } from 'react';
import {
  Box,
  Typography,
  Card,
  CardContent,
  Grid,
  Button,
  TextField,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Switch,
  FormControlLabel,
  Skeleton,
  Chip,
  IconButton,
  Tooltip,
  Alert,
} from '@mui/material';
import BalanceIcon from '@mui/icons-material/Balance';
import AutoFixHighIcon from '@mui/icons-material/AutoFixHigh';
import SaveIcon from '@mui/icons-material/Save';
import {
  usePortfolios,
  useAllocation,
  useDrift,
  useTargetAllocation,
} from '../hooks/useAPI';
import { rebalancing } from '../api/endpoints';
import usePortfolioStore from '../stores/portfolioStore';
import AllocationChart from '../components/AllocationChart';
import DriftIndicator from '../components/DriftIndicator';

export default function Rebalancing() {
  const { data: portfoliosList } = usePortfolios();
  const selectedPortfolio = usePortfolioStore((s) => s.selectedPortfolio);
  const portfolioId = selectedPortfolio?.id || portfoliosList?.[0]?.id;

  const { data: allocation, isLoading: loadingAlloc } = useAllocation(portfolioId);
  const { data: driftData, isLoading: loadingDrift } = useDrift(portfolioId);
  const { data: targetData } = useTargetAllocation(portfolioId);

  const [taxAware, setTaxAware] = useState(false);
  const [trades, setTrades] = useState([]);
  const [targets, setTargets] = useState({});
  const [saving, setSaving] = useState(false);
  const [generated, setGenerated] = useState(false);

  const allocItems = allocation?.items || allocation || [];
  const driftItems = driftData?.items || driftData || [];
  const targetItems = targetData?.targets || targetData || [];

  // Initialize targets from API data
  React.useEffect(() => {
    if (targetItems.length > 0 && Object.keys(targets).length === 0) {
      const t = {};
      targetItems.forEach((item) => {
        t[item.asset || item.symbol || item.name] = item.target || item.weight || 0;
      });
      setTargets(t);
    }
  }, [targetItems]);

  const handleTargetChange = (key, value) => {
    setTargets((prev) => ({ ...prev, [key]: parseFloat(value) || 0 }));
  };

  const handleSaveTargets = async () => {
    if (!portfolioId) return;
    setSaving(true);
    try {
      await rebalancing.setTarget(portfolioId, {
        targets: Object.entries(targets).map(([asset, target]) => ({ asset, target })),
      });
    } catch {
      // handle error
    }
    setSaving(false);
  };

  const handleGenerateTrades = async () => {
    if (!portfolioId) return;
    try {
      const endpoint = taxAware ? rebalancing.taxAware : rebalancing.generateTrades;
      const { data } = await endpoint(portfolioId, { targets });
      setTrades(data?.trades || data || []);
      setGenerated(true);
    } catch {
      // handle error
    }
  };

  const totalTarget = Object.values(targets).reduce((s, v) => s + v, 0);

  return (
    <Box>
      <Box className="flex flex-wrap items-center justify-between gap-3 mb-6">
        <Box>
          <Typography variant="h4" fontWeight={700}>
            Rebalancing
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Align your portfolio with target allocations
          </Typography>
        </Box>
        <Box className="flex items-center gap-2">
          <FormControlLabel
            control={<Switch checked={taxAware} onChange={(e) => setTaxAware(e.target.checked)} />}
            label="Tax-Aware"
          />
          <Button
            variant="contained"
            startIcon={<AutoFixHighIcon />}
            onClick={handleGenerateTrades}
          >
            Generate Trades
          </Button>
        </Box>
      </Box>

      <Grid container spacing={3}>
        {/* Current allocation chart */}
        <Grid item xs={12} md={5}>
          <Card sx={{ mb: 3 }}>
            <CardContent>
              <Typography variant="h6" fontWeight={600} className="mb-2">
                Current Allocation
              </Typography>
              {loadingAlloc ? (
                <Skeleton variant="circular" width={240} height={240} sx={{ mx: 'auto' }} />
              ) : (
                <AllocationChart
                  data={allocItems.map((a) => ({
                    name: a.name || a.asset || a.symbol,
                    value: a.weight || a.percentage || 0,
                    amount: a.value || a.amount || 0,
                  }))}
                  height={300}
                />
              )}
            </CardContent>
          </Card>
        </Grid>

        {/* Target allocation editor */}
        <Grid item xs={12} md={7}>
          <Card sx={{ mb: 3 }}>
            <CardContent>
              <Box className="flex items-center justify-between mb-3">
                <Typography variant="h6" fontWeight={600}>
                  Target Allocation
                </Typography>
                <Box className="flex items-center gap-2">
                  <Chip
                    label={`Total: ${totalTarget.toFixed(1)}%`}
                    color={Math.abs(totalTarget - 100) < 0.5 ? 'success' : 'error'}
                    size="small"
                    sx={{ fontWeight: 600 }}
                  />
                  <Tooltip title="Save targets">
                    <IconButton onClick={handleSaveTargets} disabled={saving}>
                      <SaveIcon />
                    </IconButton>
                  </Tooltip>
                </Box>
              </Box>

              {Math.abs(totalTarget - 100) >= 0.5 && (
                <Alert severity="warning" sx={{ mb: 2 }}>
                  Target allocations should sum to 100%. Currently: {totalTarget.toFixed(1)}%
                </Alert>
              )}

              <TableContainer sx={{ maxHeight: 350 }}>
                <Table size="small" stickyHeader>
                  <TableHead>
                    <TableRow>
                      <TableCell sx={{ fontWeight: 700 }}>Asset</TableCell>
                      <TableCell align="right" sx={{ fontWeight: 700 }}>Current %</TableCell>
                      <TableCell align="right" sx={{ fontWeight: 700 }}>Target %</TableCell>
                      <TableCell sx={{ fontWeight: 700 }}>Drift</TableCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {allocItems.map((item) => {
                      const key = item.name || item.asset || item.symbol;
                      const currentPct = item.weight || item.percentage || 0;
                      const targetPct = targets[key] ?? currentPct;
                      const drift = currentPct - targetPct;
                      return (
                        <TableRow key={key} hover>
                          <TableCell>
                            <Typography variant="body2" fontWeight={600}>
                              {key}
                            </Typography>
                          </TableCell>
                          <TableCell align="right">
                            {currentPct.toFixed(1)}%
                          </TableCell>
                          <TableCell align="right">
                            <TextField
                              type="number"
                              size="small"
                              value={targetPct}
                              onChange={(e) => handleTargetChange(key, e.target.value)}
                              inputProps={{ min: 0, max: 100, step: 0.5 }}
                              sx={{ width: 80 }}
                            />
                          </TableCell>
                          <TableCell>
                            <DriftIndicator driftPct={drift} assetName={key} />
                          </TableCell>
                        </TableRow>
                      );
                    })}
                  </TableBody>
                </Table>
              </TableContainer>
            </CardContent>
          </Card>
        </Grid>

        {/* Drift indicators */}
        <Grid item xs={12}>
          <Typography variant="h6" fontWeight={600} className="mb-3">
            Drift Overview
          </Typography>
          <Grid container spacing={2} sx={{ mb: 3 }}>
            {driftItems.map((d, i) => (
              <Grid item xs={6} sm={4} md={3} lg={2} key={d.asset || i}>
                <Card variant="outlined" className="hover-card">
                  <CardContent sx={{ py: 1.5, textAlign: 'center', '&:last-child': { pb: 1.5 } }}>
                    <Typography variant="subtitle2" fontWeight={600} className="mb-1">
                      {d.asset || d.name}
                    </Typography>
                    <DriftIndicator driftPct={d.drift || 0} assetName={d.asset || d.name} />
                  </CardContent>
                </Card>
              </Grid>
            ))}
            {driftItems.length === 0 && !loadingDrift && (
              <Grid item xs={12}>
                <Typography color="text.secondary" className="text-center">
                  Set target allocations and save to see drift indicators
                </Typography>
              </Grid>
            )}
          </Grid>
        </Grid>

        {/* Generated trades */}
        {generated && (
          <Grid item xs={12}>
            <Card>
              <CardContent>
                <Box className="flex items-center gap-2 mb-3">
                  <BalanceIcon color="primary" />
                  <Typography variant="h6" fontWeight={600}>
                    Suggested Trades
                  </Typography>
                  {taxAware && <Chip label="Tax-Aware" color="info" size="small" />}
                </Box>

                {trades.length === 0 ? (
                  <Typography color="text.secondary">
                    Your portfolio is already balanced. No trades needed.
                  </Typography>
                ) : (
                  <TableContainer>
                    <Table size="small">
                      <TableHead>
                        <TableRow>
                          <TableCell sx={{ fontWeight: 700 }}>Action</TableCell>
                          <TableCell sx={{ fontWeight: 700 }}>Symbol</TableCell>
                          <TableCell align="right" sx={{ fontWeight: 700 }}>Shares</TableCell>
                          <TableCell align="right" sx={{ fontWeight: 700 }}>Est. Amount</TableCell>
                          {taxAware && <TableCell sx={{ fontWeight: 700 }}>Tax Impact</TableCell>}
                        </TableRow>
                      </TableHead>
                      <TableBody>
                        {trades.map((t, i) => (
                          <TableRow key={`${t.symbol}-${i}`} hover>
                            <TableCell>
                              <Chip
                                label={t.action}
                                size="small"
                                color={t.action === 'BUY' ? 'success' : 'error'}
                                sx={{ fontWeight: 700, minWidth: 60 }}
                              />
                            </TableCell>
                            <TableCell>
                              <Typography variant="body2" fontWeight={600}>
                                {t.symbol}
                              </Typography>
                            </TableCell>
                            <TableCell align="right">{t.shares?.toFixed(2)}</TableCell>
                            <TableCell align="right">
                              ${(t.amount || 0).toLocaleString(undefined, { minimumFractionDigits: 2 })}
                            </TableCell>
                            {taxAware && (
                              <TableCell>
                                <Typography
                                  variant="body2"
                                  sx={{ color: (t.tax_impact || 0) > 0 ? '#f44336' : '#4caf50' }}
                                >
                                  ${(t.tax_impact || 0).toFixed(2)}
                                </Typography>
                              </TableCell>
                            )}
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </TableContainer>
                )}
              </CardContent>
            </Card>
          </Grid>
        )}
      </Grid>
    </Box>
  );
}
