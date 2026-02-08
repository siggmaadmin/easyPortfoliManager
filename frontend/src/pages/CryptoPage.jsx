import React, { useState } from 'react';
import {
  Box,
  Typography,
  Card,
  CardContent,
  Grid,
  Button,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  TextField,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  IconButton,
  Chip,
  Skeleton,
  Tooltip,
  MenuItem,
} from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import SyncIcon from '@mui/icons-material/Sync';
import DeleteIcon from '@mui/icons-material/Delete';
import CurrencyBitcoinIcon from '@mui/icons-material/CurrencyBitcoin';
import { useFormik } from 'formik';
import * as Yup from 'yup';
import {
  usePortfolios,
  useCryptoPortfolio,
  useAddCryptoHolding,
  useSyncCrypto,
} from '../hooks/useAPI';
import { crypto } from '../api/endpoints';
import usePortfolioStore from '../stores/portfolioStore';
import AllocationChart from '../components/AllocationChart';
import CryptoTicker from '../components/CryptoTicker';

const fmt = (v) => {
  if (v == null) return '--';
  if (v >= 1) return `$${v.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  return `$${v.toFixed(6)}`;
};

const holdingSchema = Yup.object({
  symbol: Yup.string().required('Symbol is required'),
  quantity: Yup.number().positive().required('Quantity is required'),
  buy_price: Yup.number().positive().required('Buy price is required'),
  exchange: Yup.string(),
});

export default function CryptoPage() {
  const { data: portfoliosList } = usePortfolios();
  const selectedPortfolio = usePortfolioStore((s) => s.selectedPortfolio);
  const portfolioId = selectedPortfolio?.id || portfoliosList?.[0]?.id;

  const { data: cryptoData, isLoading } = useCryptoPortfolio(portfolioId);
  const addHolding = useAddCryptoHolding();
  const syncMutation = useSyncCrypto();
  const [dialogOpen, setDialogOpen] = useState(false);

  const holdings = cryptoData?.holdings || cryptoData || [];
  const summary = cryptoData?.summary || {};
  const totalValue = summary.total_value || holdings.reduce((s, h) => s + (h.quantity || 0) * (h.current_price || 0), 0);
  const totalCost = summary.total_cost || holdings.reduce((s, h) => s + (h.quantity || 0) * (h.buy_price || 0), 0);
  const totalGain = totalValue - totalCost;
  const gainPct = totalCost > 0 ? (totalGain / totalCost) * 100 : 0;

  const tickerCoins = holdings.map((h) => ({
    symbol: h.symbol,
    name: h.name || h.symbol,
    price: h.current_price || 0,
    change24h: h.change_24h || 0,
  }));

  const allocationData = holdings.map((h) => ({
    name: h.symbol,
    value: totalValue > 0 ? ((h.quantity || 0) * (h.current_price || 0) / totalValue * 100) : 0,
    amount: (h.quantity || 0) * (h.current_price || 0),
  }));

  // Traditional vs crypto pie
  const portfolioAllocation = [
    { name: 'Crypto', value: summary.crypto_pct || 30, amount: totalValue },
    { name: 'Traditional', value: summary.traditional_pct || 70, amount: summary.traditional_value || 0 },
  ];

  const formik = useFormik({
    initialValues: { symbol: '', quantity: '', buy_price: '', exchange: '' },
    validationSchema: holdingSchema,
    onSubmit: async (values, { resetForm }) => {
      if (!portfolioId) return;
      await addHolding.mutateAsync({
        portfolioId,
        data: { ...values, symbol: values.symbol.toUpperCase() },
      });
      resetForm();
      setDialogOpen(false);
    },
  });

  const handleDelete = async (holdingId) => {
    if (!window.confirm('Delete this holding?') || !portfolioId) return;
    try {
      await crypto.deleteHolding(portfolioId, holdingId);
    } catch {
      // handle error
    }
  };

  return (
    <Box>
      <Box className="flex flex-wrap items-center justify-between gap-3 mb-4">
        <Box>
          <Typography variant="h4" fontWeight={700}>Crypto Portfolio</Typography>
          <Typography variant="body2" color="text.secondary">
            Track cryptocurrency holdings and performance
          </Typography>
        </Box>
        <Box className="flex gap-2">
          <Button
            variant="outlined"
            startIcon={<SyncIcon />}
            onClick={() => portfolioId && syncMutation.mutate(portfolioId)}
            disabled={syncMutation.isPending}
          >
            Sync
          </Button>
          <Button variant="contained" startIcon={<AddIcon />} onClick={() => setDialogOpen(true)}>
            Add Holding
          </Button>
        </Box>
      </Box>

      {/* Ticker */}
      <CryptoTicker coins={tickerCoins} />

      {/* Summary cards */}
      <Grid container spacing={3} sx={{ my: 2 }}>
        <Grid item xs={12} sm={6} md={3}>
          <Card className="hover-card">
            <CardContent>
              <Typography variant="caption" color="text.secondary">Total Value</Typography>
              <Typography variant="h5" fontWeight={700}>{fmt(totalValue)}</Typography>
            </CardContent>
          </Card>
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          <Card className="hover-card">
            <CardContent>
              <Typography variant="caption" color="text.secondary">Total Cost</Typography>
              <Typography variant="h5" fontWeight={700}>{fmt(totalCost)}</Typography>
            </CardContent>
          </Card>
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          <Card className="hover-card">
            <CardContent>
              <Typography variant="caption" color="text.secondary">Total Gain/Loss</Typography>
              <Typography variant="h5" fontWeight={700} sx={{ color: totalGain >= 0 ? '#4caf50' : '#f44336' }}>
                {totalGain >= 0 ? '+' : ''}{fmt(totalGain)}
              </Typography>
              <Typography variant="body2" sx={{ color: gainPct >= 0 ? '#4caf50' : '#f44336' }}>
                {gainPct >= 0 ? '+' : ''}{gainPct.toFixed(2)}%
              </Typography>
            </CardContent>
          </Card>
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          <Card className="hover-card">
            <CardContent>
              <Typography variant="caption" color="text.secondary">Holdings</Typography>
              <Typography variant="h5" fontWeight={700}>{holdings.length}</Typography>
            </CardContent>
          </Card>
        </Grid>
      </Grid>

      <Grid container spacing={3}>
        {/* Holdings table */}
        <Grid item xs={12} md={8}>
          <Card sx={{ mb: 3 }}>
            <CardContent>
              <Typography variant="h6" fontWeight={600} className="mb-3">
                Crypto Holdings
              </Typography>
              {isLoading ? (
                <Box>{[1, 2, 3].map((i) => <Skeleton key={i} height={50} sx={{ mb: 1 }} />)}</Box>
              ) : holdings.length === 0 ? (
                <Typography color="text.secondary" className="text-center py-8">
                  No crypto holdings yet. Add your first holding to get started.
                </Typography>
              ) : (
                <TableContainer>
                  <Table size="small">
                    <TableHead>
                      <TableRow>
                        <TableCell sx={{ fontWeight: 700 }}>Symbol</TableCell>
                        <TableCell align="right" sx={{ fontWeight: 700 }}>Quantity</TableCell>
                        <TableCell align="right" sx={{ fontWeight: 700 }}>Buy Price</TableCell>
                        <TableCell align="right" sx={{ fontWeight: 700 }}>Current</TableCell>
                        <TableCell align="right" sx={{ fontWeight: 700 }}>Value</TableCell>
                        <TableCell align="right" sx={{ fontWeight: 700 }}>Gain/Loss</TableCell>
                        <TableCell sx={{ fontWeight: 700 }}>24h</TableCell>
                        <TableCell />
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {holdings.map((h, i) => {
                        const value = (h.quantity || 0) * (h.current_price || 0);
                        const cost = (h.quantity || 0) * (h.buy_price || 0);
                        const gl = value - cost;
                        const glPct = cost > 0 ? (gl / cost) * 100 : 0;
                        const isUp = gl >= 0;
                        return (
                          <TableRow key={h.id || `${h.symbol}-${i}`} hover>
                            <TableCell>
                              <Box className="flex items-center gap-1">
                                <CurrencyBitcoinIcon fontSize="small" color="warning" />
                                <Typography variant="body2" fontWeight={700}>{h.symbol}</Typography>
                              </Box>
                            </TableCell>
                            <TableCell align="right">{(h.quantity || 0).toFixed(6)}</TableCell>
                            <TableCell align="right">{fmt(h.buy_price)}</TableCell>
                            <TableCell align="right">
                              <Typography variant="body2" fontWeight={600}>{fmt(h.current_price)}</Typography>
                            </TableCell>
                            <TableCell align="right">{fmt(value)}</TableCell>
                            <TableCell align="right">
                              <Typography variant="body2" fontWeight={600} sx={{ color: isUp ? '#4caf50' : '#f44336' }}>
                                {isUp ? '+' : ''}{fmt(gl)} ({isUp ? '+' : ''}{glPct.toFixed(2)}%)
                              </Typography>
                            </TableCell>
                            <TableCell>
                              <Chip
                                label={`${(h.change_24h || 0) >= 0 ? '+' : ''}${(h.change_24h || 0).toFixed(2)}%`}
                                size="small"
                                color={(h.change_24h || 0) >= 0 ? 'success' : 'error'}
                                variant="outlined"
                                sx={{ fontWeight: 600, fontSize: '0.7rem' }}
                              />
                            </TableCell>
                            <TableCell>
                              <Tooltip title="Delete">
                                <IconButton size="small" color="error" onClick={() => handleDelete(h.id)}>
                                  <DeleteIcon fontSize="small" />
                                </IconButton>
                              </Tooltip>
                            </TableCell>
                          </TableRow>
                        );
                      })}
                    </TableBody>
                  </Table>
                </TableContainer>
              )}
            </CardContent>
          </Card>
        </Grid>

        {/* Allocation charts */}
        <Grid item xs={12} md={4}>
          <Card sx={{ mb: 3 }}>
            <CardContent>
              <Typography variant="h6" fontWeight={600} className="mb-2">
                Crypto Allocation
              </Typography>
              <AllocationChart data={allocationData} height={250} innerRadius={40} outerRadius={80} />
            </CardContent>
          </Card>

          <Card>
            <CardContent>
              <Typography variant="h6" fontWeight={600} className="mb-2">
                Crypto vs Traditional
              </Typography>
              <AllocationChart data={portfolioAllocation} height={250} innerRadius={40} outerRadius={80} />
            </CardContent>
          </Card>
        </Grid>
      </Grid>

      {/* Add holding dialog */}
      <Dialog open={dialogOpen} onClose={() => setDialogOpen(false)} maxWidth="sm" fullWidth>
        <form onSubmit={formik.handleSubmit}>
          <DialogTitle>Add Crypto Holding</DialogTitle>
          <DialogContent>
            <TextField
              fullWidth label="Symbol (e.g., BTC)" name="symbol"
              value={formik.values.symbol} onChange={formik.handleChange}
              error={formik.touched.symbol && Boolean(formik.errors.symbol)}
              helperText={formik.touched.symbol && formik.errors.symbol}
              sx={{ mt: 1, mb: 2 }}
            />
            <TextField
              fullWidth label="Quantity" name="quantity" type="number"
              value={formik.values.quantity} onChange={formik.handleChange}
              error={formik.touched.quantity && Boolean(formik.errors.quantity)}
              helperText={formik.touched.quantity && formik.errors.quantity}
              sx={{ mb: 2 }}
            />
            <TextField
              fullWidth label="Buy Price ($)" name="buy_price" type="number"
              value={formik.values.buy_price} onChange={formik.handleChange}
              error={formik.touched.buy_price && Boolean(formik.errors.buy_price)}
              helperText={formik.touched.buy_price && formik.errors.buy_price}
              sx={{ mb: 2 }}
            />
            <TextField
              fullWidth label="Exchange (optional)" name="exchange"
              value={formik.values.exchange} onChange={formik.handleChange}
            />
          </DialogContent>
          <DialogActions sx={{ px: 3, pb: 2 }}>
            <Button onClick={() => setDialogOpen(false)}>Cancel</Button>
            <Button type="submit" variant="contained" disabled={addHolding.isPending}>Add</Button>
          </DialogActions>
        </form>
      </Dialog>
    </Box>
  );
}
