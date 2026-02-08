import React, { useState } from 'react';
import {
  Box,
  Typography,
  Card,
  CardContent,
  Grid,
  Button,
  Chip,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Skeleton,
  MenuItem,
  TextField,
  Divider,
  Alert,
  Paper,
  List,
  ListItem,
  ListItemText,
  ListItemIcon,
} from '@mui/material';
import AccountBalanceIcon from '@mui/icons-material/AccountBalance';
import DownloadIcon from '@mui/icons-material/Download';
import CalendarMonthIcon from '@mui/icons-material/CalendarMonth';
import TrendingDownIcon from '@mui/icons-material/TrendingDown';
import WarningAmberIcon from '@mui/icons-material/WarningAmber';
import usePortfolioStore from '../stores/portfolioStore';
import { usePortfolios, useTaxSummary, useTaxHarvest, useTaxCalendar } from '../hooks/useAPI';
import { tax } from '../api/endpoints';
import TaxSummaryCard from '../components/TaxSummaryCard';

const fmt = (v) => {
  if (v == null) return '--';
  const abs = Math.abs(v);
  const sign = v < 0 ? '-' : '';
  return `${sign}$${abs.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
};

export default function TaxCenter() {
  const { data: portfoliosList } = usePortfolios();
  const selectedPortfolio = usePortfolioStore((s) => s.selectedPortfolio);
  const portfolioId = selectedPortfolio?.id || portfoliosList?.[0]?.id;

  const [year, setYear] = useState(new Date().getFullYear());
  const { data: taxData, isLoading } = useTaxSummary(portfolioId, { year });
  const { data: harvestData } = useTaxHarvest(portfolioId);
  const { data: calendarData } = useTaxCalendar(portfolioId);

  const summary = taxData || {};
  const realizedGains = summary.realized_gains || 0;
  const unrealizedGains = summary.unrealized_gains || 0;
  const stcg = summary.stcg || 0;
  const ltcg = summary.ltcg || 0;
  const estimatedTax = summary.estimated_tax || 0;

  const lots = summary.lots || [];
  const harvest = harvestData?.opportunities || harvestData || [];
  const calendar = calendarData?.deadlines || calendarData || [];

  const handleDownloadReport = async () => {
    try {
      const response = await tax.report(portfolioId, { year });
      const url = window.URL.createObjectURL(new Blob([response.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `tax_report_${year}.pdf`);
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch {
      // handle error
    }
  };

  return (
    <Box>
      {/* Header */}
      <Box className="flex flex-wrap items-center justify-between gap-3 mb-6">
        <Box>
          <Typography variant="h4" fontWeight={700}>
            Tax Center
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Manage your tax obligations and find optimization opportunities
          </Typography>
        </Box>
        <Box className="flex items-center gap-2">
          <TextField
            select
            size="small"
            value={year}
            onChange={(e) => setYear(e.target.value)}
            sx={{ minWidth: 100 }}
            label="Year"
          >
            {[2026, 2025, 2024, 2023, 2022].map((y) => (
              <MenuItem key={y} value={y}>{y}</MenuItem>
            ))}
          </TextField>
          <Button
            variant="contained"
            startIcon={<DownloadIcon />}
            onClick={handleDownloadReport}
          >
            Download Report
          </Button>
        </Box>
      </Box>

      {/* Summary cards */}
      <Grid container spacing={3} sx={{ mb: 4 }}>
        <Grid item xs={12} sm={6} md={3}>
          {isLoading ? <Skeleton height={140} /> : (
            <Card className="hover-card" sx={{ height: '100%' }}>
              <CardContent>
                <Typography variant="caption" color="text.secondary">Realized Gains</Typography>
                <Typography variant="h5" fontWeight={700} sx={{ color: realizedGains >= 0 ? '#4caf50' : '#f44336' }}>
                  {fmt(realizedGains)}
                </Typography>
              </CardContent>
            </Card>
          )}
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          {isLoading ? <Skeleton height={140} /> : (
            <Card className="hover-card" sx={{ height: '100%' }}>
              <CardContent>
                <Typography variant="caption" color="text.secondary">Unrealized Gains</Typography>
                <Typography variant="h5" fontWeight={700} sx={{ color: unrealizedGains >= 0 ? '#4caf50' : '#f44336' }}>
                  {fmt(unrealizedGains)}
                </Typography>
              </CardContent>
            </Card>
          )}
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          {isLoading ? <Skeleton height={140} /> : (
            <TaxSummaryCard stcg={stcg} ltcg={ltcg} totalTax={estimatedTax} harvestable={harvest.reduce?.((s, h) => s + (h.potential_saving || 0), 0) || 0} />
          )}
        </Grid>
        <Grid item xs={12} sm={6} md={3}>
          {isLoading ? <Skeleton height={140} /> : (
            <Card className="hover-card" sx={{ height: '100%' }}>
              <CardContent>
                <Typography variant="caption" color="text.secondary">Estimated Tax</Typography>
                <Typography variant="h5" fontWeight={700} color="warning.main">
                  {fmt(estimatedTax)}
                </Typography>
                <Typography variant="caption" color="text.secondary">
                  STCG: {fmt(stcg)} | LTCG: {fmt(ltcg)}
                </Typography>
              </CardContent>
            </Card>
          )}
        </Grid>
      </Grid>

      <Grid container spacing={3}>
        {/* STCG/LTCG breakdown table */}
        <Grid item xs={12} md={8}>
          <Card sx={{ mb: 3 }}>
            <CardContent>
              <Typography variant="h6" fontWeight={600} className="mb-3">
                STCG / LTCG Breakdown
              </Typography>
              {lots.length === 0 && !isLoading ? (
                <Typography color="text.secondary">No tax lot data available for this period.</Typography>
              ) : (
                <TableContainer sx={{ maxHeight: 400 }}>
                  <Table size="small" stickyHeader>
                    <TableHead>
                      <TableRow>
                        <TableCell sx={{ fontWeight: 700 }}>Symbol</TableCell>
                        <TableCell sx={{ fontWeight: 700 }}>Buy Date</TableCell>
                        <TableCell sx={{ fontWeight: 700 }}>Type</TableCell>
                        <TableCell align="right" sx={{ fontWeight: 700 }}>Cost</TableCell>
                        <TableCell align="right" sx={{ fontWeight: 700 }}>Proceeds</TableCell>
                        <TableCell align="right" sx={{ fontWeight: 700 }}>Gain/Loss</TableCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {lots.map((lot, i) => {
                        const gl = (lot.proceeds || 0) - (lot.cost || 0);
                        return (
                          <TableRow key={`${lot.symbol}-${i}`} hover>
                            <TableCell>
                              <Typography variant="body2" fontWeight={600}>{lot.symbol}</Typography>
                            </TableCell>
                            <TableCell>{lot.buy_date || '--'}</TableCell>
                            <TableCell>
                              <Chip
                                label={lot.type || 'STCG'}
                                size="small"
                                color={lot.type === 'LTCG' ? 'primary' : 'warning'}
                                variant="outlined"
                                sx={{ fontWeight: 600, fontSize: '0.7rem' }}
                              />
                            </TableCell>
                            <TableCell align="right">{fmt(lot.cost)}</TableCell>
                            <TableCell align="right">{fmt(lot.proceeds)}</TableCell>
                            <TableCell align="right">
                              <Typography variant="body2" fontWeight={600} sx={{ color: gl >= 0 ? '#4caf50' : '#f44336' }}>
                                {fmt(gl)}
                              </Typography>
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

        {/* Tax calendar */}
        <Grid item xs={12} md={4}>
          <Card sx={{ mb: 3 }}>
            <CardContent>
              <Box className="flex items-center gap-2 mb-3">
                <CalendarMonthIcon color="primary" />
                <Typography variant="h6" fontWeight={600}>Tax Calendar</Typography>
              </Box>
              {calendar.length === 0 ? (
                <Typography variant="body2" color="text.secondary">No upcoming deadlines.</Typography>
              ) : (
                <List dense>
                  {calendar.map((item, i) => (
                    <ListItem key={i} sx={{ px: 0 }}>
                      <ListItemIcon sx={{ minWidth: 32 }}>
                        <WarningAmberIcon color="warning" fontSize="small" />
                      </ListItemIcon>
                      <ListItemText
                        primary={item.title || item.description}
                        secondary={item.date}
                        primaryTypographyProps={{ variant: 'body2', fontWeight: 600 }}
                        secondaryTypographyProps={{ variant: 'caption' }}
                      />
                    </ListItem>
                  ))}
                </List>
              )}
            </CardContent>
          </Card>
        </Grid>

        {/* Tax-loss harvesting */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Box className="flex items-center gap-2 mb-3">
                <TrendingDownIcon color="primary" />
                <Typography variant="h6" fontWeight={600}>
                  Tax-Loss Harvesting Opportunities
                </Typography>
              </Box>
              {harvest.length === 0 ? (
                <Typography color="text.secondary">No harvesting opportunities found.</Typography>
              ) : (
                <TableContainer>
                  <Table size="small">
                    <TableHead>
                      <TableRow>
                        <TableCell sx={{ fontWeight: 700 }}>Symbol</TableCell>
                        <TableCell align="right" sx={{ fontWeight: 700 }}>Unrealized Loss</TableCell>
                        <TableCell align="right" sx={{ fontWeight: 700 }}>Potential Tax Saving</TableCell>
                        <TableCell sx={{ fontWeight: 700 }}>Wash Sale Risk</TableCell>
                        <TableCell sx={{ fontWeight: 700 }}>Action</TableCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {harvest.map((h, i) => (
                        <TableRow key={`${h.symbol}-${i}`} hover>
                          <TableCell>
                            <Typography variant="body2" fontWeight={600}>{h.symbol}</Typography>
                          </TableCell>
                          <TableCell align="right">
                            <Typography variant="body2" sx={{ color: '#f44336' }}>
                              {fmt(h.unrealized_loss)}
                            </Typography>
                          </TableCell>
                          <TableCell align="right">
                            <Typography variant="body2" fontWeight={600} sx={{ color: '#4caf50' }}>
                              {fmt(h.potential_saving)}
                            </Typography>
                          </TableCell>
                          <TableCell>
                            <Chip
                              label={h.wash_sale_risk ? 'Yes' : 'No'}
                              size="small"
                              color={h.wash_sale_risk ? 'error' : 'success'}
                              variant="outlined"
                              sx={{ fontWeight: 600 }}
                            />
                          </TableCell>
                          <TableCell>
                            <Button size="small" variant="outlined">
                              Harvest
                            </Button>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </TableContainer>
              )}
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
}
