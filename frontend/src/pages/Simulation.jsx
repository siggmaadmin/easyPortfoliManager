import React, { useState } from 'react';
import {
  Box,
  Typography,
  Card,
  CardContent,
  Grid,
  Button,
  TextField,
  Tabs,
  Tab,
  Slider,
  Chip,
  Divider,
  Skeleton,
  Alert,
  Paper,
  MenuItem,
} from '@mui/material';
import PlayArrowIcon from '@mui/icons-material/PlayArrow';
import CasinoIcon from '@mui/icons-material/Casino';
import ElderlyIcon from '@mui/icons-material/Elderly';
import CompareArrowsIcon from '@mui/icons-material/CompareArrows';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
} from 'recharts';
import { useFormik } from 'formik';
import * as Yup from 'yup';
import { useMonteCarlo, useRetirementSim, useWhatIf } from '../hooks/useAPI';
import usePortfolioStore from '../stores/portfolioStore';
import SimulationCone from '../components/SimulationCone';

const monteCarloSchema = Yup.object({
  initial_value: Yup.number().positive().required('Required'),
  annual_return: Yup.number().required('Required'),
  volatility: Yup.number().positive().required('Required'),
  years: Yup.number().integer().positive().required('Required'),
  simulations: Yup.number().integer().positive().required('Required'),
  annual_contribution: Yup.number().min(0),
});

const retirementSchema = Yup.object({
  current_age: Yup.number().integer().positive().required('Required'),
  retirement_age: Yup.number().integer().positive().required('Required'),
  life_expectancy: Yup.number().integer().positive().required('Required'),
  current_savings: Yup.number().min(0).required('Required'),
  annual_contribution: Yup.number().min(0).required('Required'),
  expected_return: Yup.number().required('Required'),
  annual_expense: Yup.number().min(0).required('Required'),
  inflation_rate: Yup.number().min(0),
});

const whatIfSchema = Yup.object({
  scenario_name: Yup.string().required('Required'),
  initial_value: Yup.number().positive().required('Required'),
  years: Yup.number().integer().positive().required('Required'),
  annual_return: Yup.number().required('Required'),
  annual_contribution: Yup.number().min(0),
});

const fmt = (v) => {
  if (v >= 1_000_000) return `$${(v / 1_000_000).toFixed(1)}M`;
  if (v >= 1_000) return `$${(v / 1_000).toFixed(0)}K`;
  return `$${v.toFixed(0)}`;
};

export default function Simulation() {
  const [tab, setTab] = useState(0);
  const monteCarlo = useMonteCarlo();
  const retirementSim = useRetirementSim();
  const whatIf = useWhatIf();

  const [mcResult, setMcResult] = useState(null);
  const [retResult, setRetResult] = useState(null);
  const [scenarios, setScenarios] = useState([]);

  // Monte Carlo form
  const mcFormik = useFormik({
    initialValues: {
      initial_value: 100000,
      annual_return: 8,
      volatility: 15,
      years: 20,
      simulations: 1000,
      annual_contribution: 12000,
    },
    validationSchema: monteCarloSchema,
    onSubmit: (values) => {
      monteCarlo.mutate(values, {
        onSuccess: (res) => setMcResult(res.data),
      });
    },
  });

  // Retirement form
  const retFormik = useFormik({
    initialValues: {
      current_age: 30,
      retirement_age: 65,
      life_expectancy: 90,
      current_savings: 50000,
      annual_contribution: 20000,
      expected_return: 7,
      annual_expense: 60000,
      inflation_rate: 2.5,
    },
    validationSchema: retirementSchema,
    onSubmit: (values) => {
      retirementSim.mutate(values, {
        onSuccess: (res) => setRetResult(res.data),
      });
    },
  });

  // What-if form
  const wiFormik = useFormik({
    initialValues: {
      scenario_name: '',
      initial_value: 100000,
      years: 10,
      annual_return: 8,
      annual_contribution: 12000,
    },
    validationSchema: whatIfSchema,
    onSubmit: (values) => {
      whatIf.mutate(values, {
        onSuccess: (res) => {
          setScenarios((prev) => [
            ...prev,
            { name: values.scenario_name, data: res.data?.projections || res.data || [] },
          ]);
        },
      });
    },
  });

  const mcConeData = mcResult?.percentiles || mcResult?.projection || [];
  const retProjection = retResult?.projection || [];
  const retSummary = retResult?.summary || {};

  const COLORS = ['#1976d2', '#4caf50', '#ff9800', '#f44336', '#9c27b0', '#00bcd4'];

  return (
    <Box>
      <Typography variant="h4" fontWeight={700} className="mb-1">
        Simulation
      </Typography>
      <Typography variant="body2" color="text.secondary" className="mb-6">
        Monte Carlo, retirement planning, and what-if scenarios
      </Typography>

      <Tabs value={tab} onChange={(_, v) => setTab(v)} sx={{ mb: 3 }}>
        <Tab icon={<CasinoIcon />} label="Monte Carlo" iconPosition="start" />
        <Tab icon={<ElderlyIcon />} label="Retirement" iconPosition="start" />
        <Tab icon={<CompareArrowsIcon />} label="What-If" iconPosition="start" />
      </Tabs>

      {/* Monte Carlo */}
      {tab === 0 && (
        <Grid container spacing={3}>
          <Grid item xs={12} md={4}>
            <Card>
              <CardContent>
                <Typography variant="h6" fontWeight={600} className="mb-3">
                  Parameters
                </Typography>
                <form onSubmit={mcFormik.handleSubmit}>
                  <TextField fullWidth label="Initial Value ($)" name="initial_value" type="number" value={mcFormik.values.initial_value} onChange={mcFormik.handleChange} error={mcFormik.touched.initial_value && Boolean(mcFormik.errors.initial_value)} size="small" sx={{ mb: 2 }} />
                  <TextField fullWidth label="Expected Annual Return (%)" name="annual_return" type="number" value={mcFormik.values.annual_return} onChange={mcFormik.handleChange} size="small" sx={{ mb: 2 }} />
                  <TextField fullWidth label="Volatility (%)" name="volatility" type="number" value={mcFormik.values.volatility} onChange={mcFormik.handleChange} size="small" sx={{ mb: 2 }} />
                  <TextField fullWidth label="Years" name="years" type="number" value={mcFormik.values.years} onChange={mcFormik.handleChange} size="small" sx={{ mb: 2 }} />
                  <TextField fullWidth label="Annual Contribution ($)" name="annual_contribution" type="number" value={mcFormik.values.annual_contribution} onChange={mcFormik.handleChange} size="small" sx={{ mb: 2 }} />
                  <TextField fullWidth label="Simulations" name="simulations" type="number" value={mcFormik.values.simulations} onChange={mcFormik.handleChange} size="small" sx={{ mb: 2 }} />
                  <Button
                    type="submit"
                    variant="contained"
                    fullWidth
                    startIcon={<PlayArrowIcon />}
                    disabled={monteCarlo.isPending}
                  >
                    {monteCarlo.isPending ? 'Running...' : 'Run Simulation'}
                  </Button>
                </form>
              </CardContent>
            </Card>
          </Grid>
          <Grid item xs={12} md={8}>
            <Card>
              <CardContent>
                <SimulationCone data={mcConeData} title="Monte Carlo Probability Cone" height={420} />

                {mcResult?.statistics && (
                  <Grid container spacing={2} sx={{ mt: 2 }}>
                    {[
                      { label: 'Median Outcome', value: fmt(mcResult.statistics.median) },
                      { label: 'Best Case (95th)', value: fmt(mcResult.statistics.p95) },
                      { label: 'Worst Case (5th)', value: fmt(mcResult.statistics.p5) },
                      { label: 'Probability of Goal', value: `${(mcResult.statistics.success_rate || 0).toFixed(1)}%` },
                    ].map((s) => (
                      <Grid item xs={6} sm={3} key={s.label}>
                        <Paper variant="outlined" sx={{ p: 2, textAlign: 'center' }}>
                          <Typography variant="caption" color="text.secondary">{s.label}</Typography>
                          <Typography variant="h6" fontWeight={700}>{s.value}</Typography>
                        </Paper>
                      </Grid>
                    ))}
                  </Grid>
                )}
              </CardContent>
            </Card>
          </Grid>
        </Grid>
      )}

      {/* Retirement */}
      {tab === 1 && (
        <Grid container spacing={3}>
          <Grid item xs={12} md={4}>
            <Card>
              <CardContent>
                <Typography variant="h6" fontWeight={600} className="mb-3">
                  Retirement Calculator
                </Typography>
                <form onSubmit={retFormik.handleSubmit}>
                  <TextField fullWidth label="Current Age" name="current_age" type="number" value={retFormik.values.current_age} onChange={retFormik.handleChange} size="small" sx={{ mb: 2 }} />
                  <TextField fullWidth label="Retirement Age" name="retirement_age" type="number" value={retFormik.values.retirement_age} onChange={retFormik.handleChange} size="small" sx={{ mb: 2 }} />
                  <TextField fullWidth label="Life Expectancy" name="life_expectancy" type="number" value={retFormik.values.life_expectancy} onChange={retFormik.handleChange} size="small" sx={{ mb: 2 }} />
                  <TextField fullWidth label="Current Savings ($)" name="current_savings" type="number" value={retFormik.values.current_savings} onChange={retFormik.handleChange} size="small" sx={{ mb: 2 }} />
                  <TextField fullWidth label="Annual Contribution ($)" name="annual_contribution" type="number" value={retFormik.values.annual_contribution} onChange={retFormik.handleChange} size="small" sx={{ mb: 2 }} />
                  <TextField fullWidth label="Expected Return (%)" name="expected_return" type="number" value={retFormik.values.expected_return} onChange={retFormik.handleChange} size="small" sx={{ mb: 2 }} />
                  <TextField fullWidth label="Annual Expense in Retirement ($)" name="annual_expense" type="number" value={retFormik.values.annual_expense} onChange={retFormik.handleChange} size="small" sx={{ mb: 2 }} />
                  <TextField fullWidth label="Inflation Rate (%)" name="inflation_rate" type="number" value={retFormik.values.inflation_rate} onChange={retFormik.handleChange} size="small" sx={{ mb: 2 }} />
                  <Button type="submit" variant="contained" fullWidth startIcon={<PlayArrowIcon />} disabled={retirementSim.isPending}>
                    {retirementSim.isPending ? 'Calculating...' : 'Calculate'}
                  </Button>
                </form>
              </CardContent>
            </Card>
          </Grid>
          <Grid item xs={12} md={8}>
            <Card sx={{ mb: 3 }}>
              <CardContent>
                <Typography variant="h6" fontWeight={600} className="mb-3">
                  Retirement Projection
                </Typography>

                {retProjection.length === 0 ? (
                  <Box className="flex items-center justify-center" sx={{ height: 380 }}>
                    <Typography color="text.secondary">Run the calculator to see your projection</Typography>
                  </Box>
                ) : (
                  <ResponsiveContainer width="100%" height={380}>
                    <LineChart data={retProjection}>
                      <CartesianGrid strokeDasharray="3 3" />
                      <XAxis dataKey="age" tick={{ fontSize: 11 }} label={{ value: 'Age', position: 'insideBottom', offset: -5 }} />
                      <YAxis tick={{ fontSize: 11 }} tickFormatter={fmt} />
                      <Tooltip formatter={(v) => [fmt(v), '']} />
                      <Legend />
                      <Line type="monotone" dataKey="savings" name="Portfolio Value" stroke="#1976d2" strokeWidth={2.5} dot={false} />
                      {retProjection[0]?.contributions != null && (
                        <Line type="monotone" dataKey="contributions" name="Total Contributions" stroke="#ff9800" strokeWidth={1.5} strokeDasharray="5 5" dot={false} />
                      )}
                    </LineChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>

            {retSummary.retirement_corpus != null && (
              <Grid container spacing={2}>
                {[
                  { label: 'Retirement Corpus', value: fmt(retSummary.retirement_corpus), color: '#1976d2' },
                  { label: 'Corpus Lasts Until', value: retSummary.corpus_lasts_until ? `Age ${retSummary.corpus_lasts_until}` : 'N/A', color: retSummary.corpus_lasts_until >= retFormik.values.life_expectancy ? '#4caf50' : '#f44336' },
                  { label: 'Monthly Income', value: fmt((retSummary.annual_income || 0) / 12), color: '#4caf50' },
                  { label: 'Shortfall', value: retSummary.shortfall ? fmt(retSummary.shortfall) : 'None', color: retSummary.shortfall > 0 ? '#f44336' : '#4caf50' },
                ].map((s) => (
                  <Grid item xs={6} sm={3} key={s.label}>
                    <Card variant="outlined">
                      <CardContent sx={{ textAlign: 'center' }}>
                        <Typography variant="caption" color="text.secondary">{s.label}</Typography>
                        <Typography variant="h6" fontWeight={700} sx={{ color: s.color }}>{s.value}</Typography>
                      </CardContent>
                    </Card>
                  </Grid>
                ))}
              </Grid>
            )}
          </Grid>
        </Grid>
      )}

      {/* What-If */}
      {tab === 2 && (
        <Grid container spacing={3}>
          <Grid item xs={12} md={4}>
            <Card>
              <CardContent>
                <Typography variant="h6" fontWeight={600} className="mb-3">
                  Scenario Builder
                </Typography>
                <form onSubmit={wiFormik.handleSubmit}>
                  <TextField fullWidth label="Scenario Name" name="scenario_name" value={wiFormik.values.scenario_name} onChange={wiFormik.handleChange} error={wiFormik.touched.scenario_name && Boolean(wiFormik.errors.scenario_name)} size="small" sx={{ mb: 2 }} />
                  <TextField fullWidth label="Initial Value ($)" name="initial_value" type="number" value={wiFormik.values.initial_value} onChange={wiFormik.handleChange} size="small" sx={{ mb: 2 }} />
                  <TextField fullWidth label="Years" name="years" type="number" value={wiFormik.values.years} onChange={wiFormik.handleChange} size="small" sx={{ mb: 2 }} />
                  <TextField fullWidth label="Annual Return (%)" name="annual_return" type="number" value={wiFormik.values.annual_return} onChange={wiFormik.handleChange} size="small" sx={{ mb: 2 }} />
                  <TextField fullWidth label="Annual Contribution ($)" name="annual_contribution" type="number" value={wiFormik.values.annual_contribution} onChange={wiFormik.handleChange} size="small" sx={{ mb: 2 }} />
                  <Button type="submit" variant="contained" fullWidth startIcon={<PlayArrowIcon />} disabled={whatIf.isPending}>
                    Add Scenario
                  </Button>
                </form>

                {scenarios.length > 0 && (
                  <Box className="mt-3">
                    <Divider sx={{ mb: 2 }} />
                    <Typography variant="subtitle2" fontWeight={600} className="mb-2">
                      Scenarios ({scenarios.length})
                    </Typography>
                    {scenarios.map((s, i) => (
                      <Chip
                        key={i}
                        label={s.name}
                        size="small"
                        sx={{ mr: 1, mb: 1, fontWeight: 600, bgcolor: COLORS[i % COLORS.length] + '20', color: COLORS[i % COLORS.length] }}
                        onDelete={() => setScenarios((prev) => prev.filter((_, j) => j !== i))}
                      />
                    ))}
                  </Box>
                )}
              </CardContent>
            </Card>
          </Grid>
          <Grid item xs={12} md={8}>
            <Card>
              <CardContent>
                <Typography variant="h6" fontWeight={600} className="mb-3">
                  Side-by-Side Comparison
                </Typography>

                {scenarios.length === 0 ? (
                  <Box className="flex items-center justify-center" sx={{ height: 400 }}>
                    <Typography color="text.secondary">
                      Add scenarios to compare them side by side
                    </Typography>
                  </Box>
                ) : (
                  <Box>
                    <ResponsiveContainer width="100%" height={400}>
                      <LineChart>
                        <CartesianGrid strokeDasharray="3 3" />
                        <XAxis
                          dataKey="year"
                          tick={{ fontSize: 11 }}
                          type="number"
                          domain={['dataMin', 'dataMax']}
                          allowDuplicatedCategory={false}
                        />
                        <YAxis tick={{ fontSize: 11 }} tickFormatter={fmt} />
                        <Tooltip formatter={(v) => [fmt(v), '']} />
                        <Legend />
                        {scenarios.map((s, i) => (
                          <Line
                            key={s.name}
                            data={s.data}
                            type="monotone"
                            dataKey="value"
                            name={s.name}
                            stroke={COLORS[i % COLORS.length]}
                            strokeWidth={2}
                            dot={false}
                          />
                        ))}
                      </LineChart>
                    </ResponsiveContainer>

                    {/* Comparison table */}
                    <Grid container spacing={2} sx={{ mt: 2 }}>
                      {scenarios.map((s, i) => {
                        const last = s.data[s.data.length - 1];
                        const first = s.data[0];
                        const totalReturn = first?.value > 0 ? ((last?.value || 0) - first.value) / first.value * 100 : 0;
                        return (
                          <Grid item xs={12} sm={6} md={4} key={s.name}>
                            <Paper variant="outlined" sx={{ p: 2 }}>
                              <Box className="flex items-center gap-2 mb-1">
                                <Box sx={{ width: 12, height: 12, borderRadius: '50%', bgcolor: COLORS[i % COLORS.length] }} />
                                <Typography variant="subtitle2" fontWeight={600}>{s.name}</Typography>
                              </Box>
                              <Typography variant="body2" color="text.secondary">
                                Final: <strong>{fmt(last?.value || 0)}</strong>
                              </Typography>
                              <Typography variant="body2" sx={{ color: totalReturn >= 0 ? '#4caf50' : '#f44336' }}>
                                Return: {totalReturn >= 0 ? '+' : ''}{totalReturn.toFixed(1)}%
                              </Typography>
                            </Paper>
                          </Grid>
                        );
                      })}
                    </Grid>
                  </Box>
                )}
              </CardContent>
            </Card>
          </Grid>
        </Grid>
      )}
    </Box>
  );
}
