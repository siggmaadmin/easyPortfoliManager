import React, { useMemo, useState, useRef } from 'react';
import {
  Box,
  Card,
  CardContent,
  Typography,
  Grid,
  Button,
  IconButton,
  Tooltip,
  Chip,
  TextField,
  MenuItem,
  Skeleton,
  Alert,
} from '@mui/material';
import SyncIcon from '@mui/icons-material/Sync';
import FileUploadIcon from '@mui/icons-material/FileUpload';
import FileDownloadIcon from '@mui/icons-material/FileDownload';
import TrendingUpIcon from '@mui/icons-material/TrendingUp';
import TrendingDownIcon from '@mui/icons-material/TrendingDown';
import AccountBalanceWalletIcon from '@mui/icons-material/AccountBalanceWallet';
import ShowChartIcon from '@mui/icons-material/ShowChart';
import {
  useReactTable,
  getCoreRowModel,
  getSortedRowModel,
  getFilteredRowModel,
  flexRender,
  createColumnHelper,
} from '@tanstack/react-table';
import { LineChart, Line, ResponsiveContainer } from 'recharts';
import {
  usePortfolios,
  usePortfolio,
  useSyncPortfolio,
  useImportCSV,
  useExportCSV,
} from '../hooks/useAPI';
import usePortfolioStore from '../stores/portfolioStore';
import Badge from '../components/Badge';

const columnHelper = createColumnHelper();
const fmt = (v) => {
  if (v == null) return '--';
  return new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: 'USD',
    minimumFractionDigits: 2,
  }).format(v);
};

const pctFmt = (v) => {
  if (v == null) return '--';
  const sign = v >= 0 ? '+' : '';
  return `${sign}${v.toFixed(2)}%`;
};

function SummaryCard({ title, value, subtitle, icon, color }) {
  return (
    <Card className="hover-card" sx={{ height: '100%' }}>
      <CardContent>
        <Box className="flex items-start justify-between">
          <Box>
            <Typography variant="caption" color="text.secondary" fontWeight={500}>
              {title}
            </Typography>
            <Typography variant="h5" fontWeight={700} sx={{ color, my: 0.5 }}>
              {value}
            </Typography>
            {subtitle && (
              <Typography variant="body2" color="text.secondary">
                {subtitle}
              </Typography>
            )}
          </Box>
          <Box
            sx={{
              bgcolor: `${color}15`,
              borderRadius: 2,
              p: 1,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            {icon}
          </Box>
        </Box>
      </CardContent>
    </Card>
  );
}

export default function Dashboard() {
  const { data: portfoliosList, isLoading: loadingList } = usePortfolios();
  const selectedPortfolio = usePortfolioStore((s) => s.selectedPortfolio);
  const setPortfolio = usePortfolioStore((s) => s.setPortfolio);

  const portfolioId = selectedPortfolio?.id || portfoliosList?.[0]?.id;
  const { data: portfolio, isLoading: loadingPortfolio } = usePortfolio(portfolioId);

  const syncMutation = useSyncPortfolio();
  const importMutation = useImportCSV();
  const exportMutation = useExportCSV();
  const fileInputRef = useRef(null);

  const [sorting, setSorting] = useState([]);
  const [globalFilter, setGlobalFilter] = useState('');
  const [frameworkFilter, setFrameworkFilter] = useState('all');

  const holdings = useMemo(() => {
    const h = portfolio?.holdings || [];
    if (frameworkFilter === 'all') return h;
    return h.filter((item) =>
      (item.framework || '').toLowerCase().includes(frameworkFilter.toLowerCase())
    );
  }, [portfolio, frameworkFilter]);

  const totals = useMemo(() => {
    const h = portfolio?.holdings || [];
    const invested = h.reduce((sum, i) => sum + (i.quantity || 0) * (i.buy_price || 0), 0);
    const current = h.reduce((sum, i) => sum + (i.quantity || 0) * (i.current_price || 0), 0);
    const gainLoss = current - invested;
    const gainPct = invested > 0 ? (gainLoss / invested) * 100 : 0;
    return {
      invested,
      current,
      gainLoss,
      gainPct,
      xirr: portfolio?.xirr || 0,
      holdingsCount: h.length,
    };
  }, [portfolio]);

  const frameworkOptions = useMemo(() => {
    const h = portfolio?.holdings || [];
    const fws = [...new Set(h.map((i) => i.framework).filter(Boolean))];
    return ['all', ...fws];
  }, [portfolio]);

  const columns = useMemo(
    () => [
      columnHelper.accessor('symbol', {
        header: 'Symbol',
        cell: (info) => (
          <Typography variant="body2" fontWeight={700}>
            {info.getValue()}
          </Typography>
        ),
      }),
      columnHelper.accessor('name', {
        header: 'Name',
        cell: (info) => (
          <Typography variant="body2" noWrap sx={{ maxWidth: 160 }}>
            {info.getValue() || '--'}
          </Typography>
        ),
      }),
      columnHelper.accessor('quantity', {
        header: 'Qty',
        cell: (info) => info.getValue()?.toFixed(2) || '0',
      }),
      columnHelper.accessor('buy_price', {
        header: 'Buy Price',
        cell: (info) => fmt(info.getValue()),
      }),
      columnHelper.accessor('current_price', {
        header: 'Current',
        cell: (info) => fmt(info.getValue()),
      }),
      columnHelper.accessor(
        (row) => {
          const invested = (row.quantity || 0) * (row.buy_price || 0);
          const current = (row.quantity || 0) * (row.current_price || 0);
          return current - invested;
        },
        {
          id: 'gain_loss',
          header: 'Gain/Loss',
          cell: (info) => {
            const v = info.getValue();
            const isPositive = v >= 0;
            return (
              <Typography
                variant="body2"
                fontWeight={600}
                sx={{ color: isPositive ? '#4caf50' : '#f44336' }}
              >
                {isPositive ? '+' : ''}{fmt(v)}
              </Typography>
            );
          },
        }
      ),
      columnHelper.accessor(
        (row) => {
          const invested = (row.quantity || 0) * (row.buy_price || 0);
          const current = (row.quantity || 0) * (row.current_price || 0);
          return invested > 0 ? ((current - invested) / invested) * 100 : 0;
        },
        {
          id: 'gain_pct',
          header: '%',
          cell: (info) => {
            const v = info.getValue();
            const isPositive = v >= 0;
            return (
              <Chip
                label={pctFmt(v)}
                size="small"
                sx={{
                  bgcolor: isPositive ? '#4caf5015' : '#f4433615',
                  color: isPositive ? '#4caf50' : '#f44336',
                  fontWeight: 600,
                  fontSize: '0.75rem',
                }}
              />
            );
          },
        }
      ),
      columnHelper.accessor('framework', {
        header: 'Framework',
        cell: (info) =>
          info.getValue() ? <Badge label={info.getValue()} /> : '--',
      }),
      columnHelper.display({
        id: 'sparkline',
        header: 'Trend',
        cell: (info) => {
          const row = info.row.original;
          const sparkData = (row.sparkline || []).map((v, i) => ({ i, v }));
          const isUp = (row.current_price || 0) >= (row.buy_price || 0);
          if (sparkData.length === 0) {
            // generate placeholder
            const base = row.current_price || 100;
            for (let i = 0; i < 15; i++) {
              sparkData.push({ i, v: base + (Math.random() - 0.5) * base * 0.08 });
            }
          }
          return (
            <ResponsiveContainer width={80} height={32}>
              <LineChart data={sparkData}>
                <Line
                  type="monotone"
                  dataKey="v"
                  stroke={isUp ? '#4caf50' : '#f44336'}
                  strokeWidth={1.5}
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          );
        },
      }),
    ],
    []
  );

  const table = useReactTable({
    data: holdings,
    columns,
    state: { sorting, globalFilter },
    onSortingChange: setSorting,
    onGlobalFilterChange: setGlobalFilter,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
  });

  const handleSync = () => {
    if (portfolioId) syncMutation.mutate(portfolioId);
  };

  const handleImport = (e) => {
    const file = e.target.files?.[0];
    if (!file || !portfolioId) return;
    const formData = new FormData();
    formData.append('file', file);
    importMutation.mutate({ id: portfolioId, formData });
    e.target.value = '';
  };

  const handleExport = () => {
    if (!portfolioId) return;
    exportMutation.mutate(portfolioId, {
      onSuccess: (response) => {
        const url = window.URL.createObjectURL(new Blob([response.data]));
        const link = document.createElement('a');
        link.href = url;
        link.setAttribute('download', `portfolio_${portfolioId}.csv`);
        document.body.appendChild(link);
        link.click();
        link.remove();
      },
    });
  };

  const isLoading = loadingList || loadingPortfolio;

  return (
    <Box>
      {/* Header */}
      <Box className="flex flex-wrap items-center justify-between gap-3 mb-6">
        <Box>
          <Typography variant="h4" fontWeight={700}>
            Dashboard
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Overview of your portfolio performance
          </Typography>
        </Box>

        <Box className="flex items-center gap-2">
          {/* Portfolio selector */}
          {portfoliosList?.length > 0 && (
            <TextField
              select
              size="small"
              value={portfolioId || ''}
              onChange={(e) => {
                const p = portfoliosList.find((x) => x.id === e.target.value);
                if (p) setPortfolio(p);
              }}
              sx={{ minWidth: 180 }}
              label="Portfolio"
            >
              {portfoliosList.map((p) => (
                <MenuItem key={p.id} value={p.id}>
                  {p.name || `Portfolio ${p.id}`}
                </MenuItem>
              ))}
            </TextField>
          )}

          <Tooltip title="Sync prices">
            <IconButton onClick={handleSync} disabled={syncMutation.isPending}>
              <SyncIcon className={syncMutation.isPending ? 'animate-spin' : ''} />
            </IconButton>
          </Tooltip>

          <input
            type="file"
            accept=".csv"
            hidden
            ref={fileInputRef}
            onChange={handleImport}
          />
          <Tooltip title="Import CSV">
            <IconButton onClick={() => fileInputRef.current?.click()}>
              <FileUploadIcon />
            </IconButton>
          </Tooltip>

          <Tooltip title="Export CSV">
            <IconButton onClick={handleExport}>
              <FileDownloadIcon />
            </IconButton>
          </Tooltip>
        </Box>
      </Box>

      {/* Summary cards */}
      <Grid container spacing={3} sx={{ mb: 4 }}>
        <Grid item xs={12} sm={6} md={3}>
          {isLoading ? (
            <Skeleton variant="rounded" height={120} />
          ) : (
            <SummaryCard
              title="Total Invested"
              value={fmt(totals.invested)}
              subtitle={`${totals.holdingsCount} holdings`}
              icon={<AccountBalanceWalletIcon sx={{ color: '#1976d2' }} />}
              color="#1976d2"
            />
          )}
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          {isLoading ? (
            <Skeleton variant="rounded" height={120} />
          ) : (
            <SummaryCard
              title="Current Value"
              value={fmt(totals.current)}
              subtitle="Market value"
              icon={<ShowChartIcon sx={{ color: '#9c27b0' }} />}
              color="#9c27b0"
            />
          )}
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          {isLoading ? (
            <Skeleton variant="rounded" height={120} />
          ) : (
            <SummaryCard
              title="Total Gain/Loss"
              value={fmt(totals.gainLoss)}
              subtitle={pctFmt(totals.gainPct)}
              icon={
                totals.gainLoss >= 0 ? (
                  <TrendingUpIcon sx={{ color: '#4caf50' }} />
                ) : (
                  <TrendingDownIcon sx={{ color: '#f44336' }} />
                )
              }
              color={totals.gainLoss >= 0 ? '#4caf50' : '#f44336'}
            />
          )}
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          {isLoading ? (
            <Skeleton variant="rounded" height={120} />
          ) : (
            <SummaryCard
              title="XIRR"
              value={pctFmt(totals.xirr)}
              subtitle="Annualized return"
              icon={<TrendingUpIcon sx={{ color: '#ff9800' }} />}
              color="#ff9800"
            />
          )}
        </Grid>
      </Grid>

      {syncMutation.isSuccess && (
        <Alert severity="success" sx={{ mb: 2 }}>
          Portfolio synced successfully!
        </Alert>
      )}

      {/* Holdings table */}
      <Card>
        <CardContent>
          <Box className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <Typography variant="h6" fontWeight={600}>
              Holdings
            </Typography>
            <Box className="flex items-center gap-2">
              <TextField
                size="small"
                placeholder="Search holdings..."
                value={globalFilter}
                onChange={(e) => setGlobalFilter(e.target.value)}
                sx={{ minWidth: 200 }}
              />
              <TextField
                select
                size="small"
                value={frameworkFilter}
                onChange={(e) => setFrameworkFilter(e.target.value)}
                sx={{ minWidth: 140 }}
                label="Framework"
              >
                {frameworkOptions.map((f) => (
                  <MenuItem key={f} value={f}>
                    {f === 'all' ? 'All Frameworks' : f}
                  </MenuItem>
                ))}
              </TextField>
            </Box>
          </Box>

          {isLoading ? (
            <Box>
              {[1, 2, 3, 4, 5].map((i) => (
                <Skeleton key={i} variant="rectangular" height={48} sx={{ mb: 1 }} />
              ))}
            </Box>
          ) : holdings.length === 0 ? (
            <Box className="text-center py-12">
              <Typography color="text.secondary">
                No holdings found. Import a CSV or add stocks to get started.
              </Typography>
            </Box>
          ) : (
            <Box sx={{ overflowX: 'auto' }}>
              <table className="w-full" style={{ borderCollapse: 'collapse' }}>
                <thead>
                  {table.getHeaderGroups().map((hg) => (
                    <tr key={hg.id}>
                      {hg.headers.map((header) => (
                        <th
                          key={header.id}
                          onClick={header.column.getToggleSortingHandler()}
                          style={{
                            padding: '12px 16px',
                            textAlign: 'left',
                            fontWeight: 600,
                            fontSize: '0.8rem',
                            color: 'var(--text-secondary, #666)',
                            borderBottom: '2px solid var(--divider, #e0e0e0)',
                            cursor: header.column.getCanSort() ? 'pointer' : 'default',
                            userSelect: 'none',
                            whiteSpace: 'nowrap',
                          }}
                        >
                          {flexRender(header.column.columnDef.header, header.getContext())}
                          {{ asc: ' ↑', desc: ' ↓' }[header.column.getIsSorted()] ?? ''}
                        </th>
                      ))}
                    </tr>
                  ))}
                </thead>
                <tbody>
                  {table.getRowModel().rows.map((row) => (
                    <tr
                      key={row.id}
                      style={{ borderBottom: '1px solid var(--divider, #f0f0f0)' }}
                      className="hover:bg-black/5 dark:hover:bg-white/5 transition-colors"
                    >
                      {row.getVisibleCells().map((cell) => (
                        <td
                          key={cell.id}
                          style={{
                            padding: '10px 16px',
                            fontSize: '0.875rem',
                            whiteSpace: 'nowrap',
                          }}
                        >
                          {flexRender(cell.column.columnDef.cell, cell.getContext())}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </Box>
          )}
        </CardContent>
      </Card>
    </Box>
  );
}
