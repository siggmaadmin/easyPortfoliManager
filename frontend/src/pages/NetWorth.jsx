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
  MenuItem,
  Skeleton,
  Divider,
  Chip,
} from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import AccountBalanceWalletIcon from '@mui/icons-material/AccountBalanceWallet';
import TrendingUpIcon from '@mui/icons-material/TrendingUp';
import TrendingDownIcon from '@mui/icons-material/TrendingDown';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';
import { useFormik } from 'formik';
import * as Yup from 'yup';
import {
  useNetWorth,
  useNetWorthTrend,
  useGoals,
  useAddAsset,
  useAddLiability,
  useCreateGoal,
} from '../hooks/useAPI';
import AllocationChart from '../components/AllocationChart';
import GoalProgressBar from '../components/GoalProgressBar';

const fmt = (v) => {
  if (v == null) return '--';
  const abs = Math.abs(v);
  const sign = v < 0 ? '-' : '';
  if (abs >= 1_000_000) return `${sign}$${(abs / 1_000_000).toFixed(2)}M`;
  if (abs >= 1_000) return `${sign}$${(abs / 1_000).toFixed(1)}K`;
  return `${sign}$${abs.toFixed(2)}`;
};

const ASSET_CATEGORIES = ['stocks', 'bonds', 'real_estate', 'cash', 'crypto', 'retirement', 'other'];
const LIABILITY_CATEGORIES = ['mortgage', 'student_loan', 'auto_loan', 'credit_card', 'other'];

const assetSchema = Yup.object({
  name: Yup.string().required('Name is required'),
  category: Yup.string().required('Category is required'),
  value: Yup.number().positive('Must be positive').required('Value is required'),
});

const liabilitySchema = Yup.object({
  name: Yup.string().required('Name is required'),
  category: Yup.string().required('Category is required'),
  value: Yup.number().positive('Must be positive').required('Value is required'),
  interest_rate: Yup.number().min(0).max(100),
});

const goalSchema = Yup.object({
  name: Yup.string().required('Name is required'),
  target: Yup.number().positive().required('Target is required'),
  deadline: Yup.string(),
});

export default function NetWorth() {
  const { data: nwData, isLoading } = useNetWorth();
  const { data: trendData } = useNetWorthTrend();
  const { data: goalsData } = useGoals();
  const addAssetMutation = useAddAsset();
  const addLiabilityMutation = useAddLiability();
  const createGoalMutation = useCreateGoal();

  const [dialog, setDialog] = useState(null); // 'asset' | 'liability' | 'goal' | null

  const nw = nwData || {};
  const totalAssets = nw.total_assets || 0;
  const totalLiabilities = nw.total_liabilities || 0;
  const netWorth = nw.net_worth || totalAssets - totalLiabilities;
  const assets = nw.assets || [];
  const liabilities = nw.liabilities || [];
  const trend = trendData?.series || trendData || [];
  const goals = goalsData?.goals || goalsData || [];

  const assetChartData = assets.map((a) => ({
    name: a.name || a.category,
    value: a.percentage || ((a.value / (totalAssets || 1)) * 100),
    amount: a.value,
  }));

  const assetFormik = useFormik({
    initialValues: { name: '', category: 'stocks', value: '' },
    validationSchema: assetSchema,
    onSubmit: async (values, { resetForm }) => {
      await addAssetMutation.mutateAsync(values);
      resetForm();
      setDialog(null);
    },
  });

  const liabilityFormik = useFormik({
    initialValues: { name: '', category: 'mortgage', value: '', interest_rate: '' },
    validationSchema: liabilitySchema,
    onSubmit: async (values, { resetForm }) => {
      await addLiabilityMutation.mutateAsync(values);
      resetForm();
      setDialog(null);
    },
  });

  const goalFormik = useFormik({
    initialValues: { name: '', target: '', deadline: '' },
    validationSchema: goalSchema,
    onSubmit: async (values, { resetForm }) => {
      await createGoalMutation.mutateAsync(values);
      resetForm();
      setDialog(null);
    },
  });

  return (
    <Box>
      <Box className="flex flex-wrap items-center justify-between gap-3 mb-6">
        <Box>
          <Typography variant="h4" fontWeight={700}>Net Worth</Typography>
          <Typography variant="body2" color="text.secondary">
            Track your total financial picture
          </Typography>
        </Box>
        <Box className="flex gap-2">
          <Button variant="outlined" startIcon={<AddIcon />} onClick={() => setDialog('asset')}>
            Add Asset
          </Button>
          <Button variant="outlined" color="error" startIcon={<AddIcon />} onClick={() => setDialog('liability')}>
            Add Liability
          </Button>
          <Button variant="contained" startIcon={<AddIcon />} onClick={() => setDialog('goal')}>
            Add Goal
          </Button>
        </Box>
      </Box>

      {/* Hero card */}
      <Card
        sx={{
          mb: 4,
          background: 'linear-gradient(135deg, #1976d2 0%, #0d47a1 100%)',
          color: '#fff',
        }}
      >
        <CardContent sx={{ py: 4, textAlign: 'center' }}>
          <Typography variant="overline" sx={{ opacity: 0.8 }}>
            Total Net Worth
          </Typography>
          <Typography variant="h3" fontWeight={800} sx={{ my: 1 }}>
            {isLoading ? <Skeleton width={200} sx={{ mx: 'auto' }} /> : fmt(netWorth)}
          </Typography>
          <Box className="flex items-center justify-center gap-4">
            <Box className="flex items-center gap-1">
              <TrendingUpIcon fontSize="small" />
              <Typography variant="body2">Assets: {fmt(totalAssets)}</Typography>
            </Box>
            <Box className="flex items-center gap-1">
              <TrendingDownIcon fontSize="small" />
              <Typography variant="body2">Liabilities: {fmt(totalLiabilities)}</Typography>
            </Box>
          </Box>
        </CardContent>
      </Card>

      <Grid container spacing={3}>
        {/* Trend chart */}
        <Grid item xs={12} md={8}>
          <Card sx={{ mb: 3 }}>
            <CardContent>
              <Typography variant="h6" fontWeight={600} className="mb-3">
                Net Worth Trend
              </Typography>
              {trend.length === 0 ? (
                <Box className="flex items-center justify-center" sx={{ height: 300 }}>
                  <Typography color="text.secondary">No trend data yet</Typography>
                </Box>
              ) : (
                <ResponsiveContainer width="100%" height={300}>
                  <LineChart data={trend}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 11 }} tickFormatter={(v) => fmt(v)} />
                    <Tooltip formatter={(v) => [fmt(v), 'Net Worth']} />
                    <Line
                      type="monotone"
                      dataKey="net_worth"
                      stroke="#1976d2"
                      strokeWidth={2.5}
                      dot={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              )}
            </CardContent>
          </Card>
        </Grid>

        {/* Donut chart */}
        <Grid item xs={12} md={4}>
          <Card sx={{ mb: 3 }}>
            <CardContent>
              <Typography variant="h6" fontWeight={600} className="mb-2">
                Asset Breakdown
              </Typography>
              <AllocationChart data={assetChartData} height={300} innerRadius={50} outerRadius={90} />
            </CardContent>
          </Card>
        </Grid>

        {/* Assets breakdown */}
        <Grid item xs={12} md={6}>
          <Card sx={{ mb: 3 }}>
            <CardContent>
              <Typography variant="h6" fontWeight={600} className="mb-3">
                Assets
              </Typography>
              {assets.length === 0 ? (
                <Typography color="text.secondary">No assets added yet</Typography>
              ) : (
                assets.map((a, i) => (
                  <Box key={a.id || i} className="flex items-center justify-between py-2" sx={{ borderBottom: i < assets.length - 1 ? 1 : 0, borderColor: 'divider' }}>
                    <Box>
                      <Typography variant="body2" fontWeight={600}>{a.name}</Typography>
                      <Chip label={a.category} size="small" variant="outlined" sx={{ mt: 0.5 }} />
                    </Box>
                    <Typography variant="subtitle1" fontWeight={700} color="success.main">
                      {fmt(a.value)}
                    </Typography>
                  </Box>
                ))
              )}
            </CardContent>
          </Card>
        </Grid>

        {/* Liabilities breakdown */}
        <Grid item xs={12} md={6}>
          <Card sx={{ mb: 3 }}>
            <CardContent>
              <Typography variant="h6" fontWeight={600} className="mb-3">
                Liabilities
              </Typography>
              {liabilities.length === 0 ? (
                <Typography color="text.secondary">No liabilities added yet</Typography>
              ) : (
                liabilities.map((l, i) => (
                  <Box key={l.id || i} className="flex items-center justify-between py-2" sx={{ borderBottom: i < liabilities.length - 1 ? 1 : 0, borderColor: 'divider' }}>
                    <Box>
                      <Typography variant="body2" fontWeight={600}>{l.name}</Typography>
                      <Box className="flex items-center gap-1 mt-0.5">
                        <Chip label={l.category} size="small" variant="outlined" />
                        {l.interest_rate != null && (
                          <Chip label={`${l.interest_rate}% APR`} size="small" color="warning" variant="outlined" />
                        )}
                      </Box>
                    </Box>
                    <Typography variant="subtitle1" fontWeight={700} color="error.main">
                      {fmt(l.value)}
                    </Typography>
                  </Box>
                ))
              )}
            </CardContent>
          </Card>
        </Grid>

        {/* Goals */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Typography variant="h6" fontWeight={600} className="mb-3">
                Financial Goals
              </Typography>
              {goals.length === 0 ? (
                <Typography color="text.secondary" className="text-center py-4">
                  No goals created yet. Add a goal to track your progress.
                </Typography>
              ) : (
                goals.map((g, i) => (
                  <GoalProgressBar
                    key={g.id || i}
                    name={g.name}
                    currentValue={g.current_value || 0}
                    targetValue={g.target || g.target_value || 0}
                    deadline={g.deadline}
                  />
                ))
              )}
            </CardContent>
          </Card>
        </Grid>
      </Grid>

      {/* Add Asset dialog */}
      <Dialog open={dialog === 'asset'} onClose={() => setDialog(null)} maxWidth="sm" fullWidth>
        <form onSubmit={assetFormik.handleSubmit}>
          <DialogTitle>Add Asset</DialogTitle>
          <DialogContent>
            <TextField fullWidth label="Name" name="name" value={assetFormik.values.name} onChange={assetFormik.handleChange} error={assetFormik.touched.name && Boolean(assetFormik.errors.name)} helperText={assetFormik.touched.name && assetFormik.errors.name} sx={{ mt: 1, mb: 2 }} />
            <TextField fullWidth select label="Category" name="category" value={assetFormik.values.category} onChange={assetFormik.handleChange} sx={{ mb: 2 }}>
              {ASSET_CATEGORIES.map((c) => <MenuItem key={c} value={c}>{c.replace('_', ' ').replace(/\b\w/g, (l) => l.toUpperCase())}</MenuItem>)}
            </TextField>
            <TextField fullWidth label="Value ($)" name="value" type="number" value={assetFormik.values.value} onChange={assetFormik.handleChange} error={assetFormik.touched.value && Boolean(assetFormik.errors.value)} helperText={assetFormik.touched.value && assetFormik.errors.value} />
          </DialogContent>
          <DialogActions sx={{ px: 3, pb: 2 }}>
            <Button onClick={() => setDialog(null)}>Cancel</Button>
            <Button type="submit" variant="contained" disabled={addAssetMutation.isPending}>Add</Button>
          </DialogActions>
        </form>
      </Dialog>

      {/* Add Liability dialog */}
      <Dialog open={dialog === 'liability'} onClose={() => setDialog(null)} maxWidth="sm" fullWidth>
        <form onSubmit={liabilityFormik.handleSubmit}>
          <DialogTitle>Add Liability</DialogTitle>
          <DialogContent>
            <TextField fullWidth label="Name" name="name" value={liabilityFormik.values.name} onChange={liabilityFormik.handleChange} error={liabilityFormik.touched.name && Boolean(liabilityFormik.errors.name)} helperText={liabilityFormik.touched.name && liabilityFormik.errors.name} sx={{ mt: 1, mb: 2 }} />
            <TextField fullWidth select label="Category" name="category" value={liabilityFormik.values.category} onChange={liabilityFormik.handleChange} sx={{ mb: 2 }}>
              {LIABILITY_CATEGORIES.map((c) => <MenuItem key={c} value={c}>{c.replace('_', ' ').replace(/\b\w/g, (l) => l.toUpperCase())}</MenuItem>)}
            </TextField>
            <TextField fullWidth label="Value ($)" name="value" type="number" value={liabilityFormik.values.value} onChange={liabilityFormik.handleChange} error={liabilityFormik.touched.value && Boolean(liabilityFormik.errors.value)} helperText={liabilityFormik.touched.value && liabilityFormik.errors.value} sx={{ mb: 2 }} />
            <TextField fullWidth label="Interest Rate (%)" name="interest_rate" type="number" value={liabilityFormik.values.interest_rate} onChange={liabilityFormik.handleChange} />
          </DialogContent>
          <DialogActions sx={{ px: 3, pb: 2 }}>
            <Button onClick={() => setDialog(null)}>Cancel</Button>
            <Button type="submit" variant="contained" color="error" disabled={addLiabilityMutation.isPending}>Add</Button>
          </DialogActions>
        </form>
      </Dialog>

      {/* Add Goal dialog */}
      <Dialog open={dialog === 'goal'} onClose={() => setDialog(null)} maxWidth="sm" fullWidth>
        <form onSubmit={goalFormik.handleSubmit}>
          <DialogTitle>Create Goal</DialogTitle>
          <DialogContent>
            <TextField fullWidth label="Goal Name" name="name" value={goalFormik.values.name} onChange={goalFormik.handleChange} error={goalFormik.touched.name && Boolean(goalFormik.errors.name)} helperText={goalFormik.touched.name && goalFormik.errors.name} sx={{ mt: 1, mb: 2 }} />
            <TextField fullWidth label="Target Amount ($)" name="target" type="number" value={goalFormik.values.target} onChange={goalFormik.handleChange} error={goalFormik.touched.target && Boolean(goalFormik.errors.target)} helperText={goalFormik.touched.target && goalFormik.errors.target} sx={{ mb: 2 }} />
            <TextField fullWidth label="Deadline" name="deadline" type="date" value={goalFormik.values.deadline} onChange={goalFormik.handleChange} InputLabelProps={{ shrink: true }} />
          </DialogContent>
          <DialogActions sx={{ px: 3, pb: 2 }}>
            <Button onClick={() => setDialog(null)}>Cancel</Button>
            <Button type="submit" variant="contained" disabled={createGoalMutation.isPending}>Create</Button>
          </DialogActions>
        </form>
      </Dialog>
    </Box>
  );
}
