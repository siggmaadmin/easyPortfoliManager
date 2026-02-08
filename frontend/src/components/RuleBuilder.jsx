import React, { memo } from 'react';
import {
  Box,
  Button,
  IconButton,
  TextField,
  MenuItem,
  Typography,
  Paper,
} from '@mui/material';
import AddCircleOutlineIcon from '@mui/icons-material/AddCircleOutline';
import RemoveCircleOutlineIcon from '@mui/icons-material/RemoveCircleOutline';

const METRICS = [
  { value: 'pe_ratio', label: 'P/E Ratio' },
  { value: 'pb_ratio', label: 'P/B Ratio' },
  { value: 'ps_ratio', label: 'P/S Ratio' },
  { value: 'ev_ebitda', label: 'EV/EBITDA' },
  { value: 'roe', label: 'ROE (%)' },
  { value: 'roa', label: 'ROA (%)' },
  { value: 'debt_equity', label: 'Debt/Equity' },
  { value: 'current_ratio', label: 'Current Ratio' },
  { value: 'dividend_yield', label: 'Dividend Yield (%)' },
  { value: 'payout_ratio', label: 'Payout Ratio (%)' },
  { value: 'revenue_growth', label: 'Revenue Growth (%)' },
  { value: 'earnings_growth', label: 'Earnings Growth (%)' },
  { value: 'profit_margin', label: 'Profit Margin (%)' },
  { value: 'operating_margin', label: 'Operating Margin (%)' },
  { value: 'free_cash_flow', label: 'Free Cash Flow' },
  { value: 'market_cap', label: 'Market Cap' },
  { value: 'beta', label: 'Beta' },
  { value: 'rsi', label: 'RSI' },
  { value: 'sma_50', label: 'SMA 50' },
  { value: 'sma_200', label: 'SMA 200' },
  { value: 'macd', label: 'MACD Signal' },
  { value: 'volume_avg', label: 'Avg Volume' },
];

const OPERATORS = [
  { value: 'gt', label: '>' },
  { value: 'gte', label: '>=' },
  { value: 'lt', label: '<' },
  { value: 'lte', label: '<=' },
  { value: 'eq', label: '=' },
  { value: 'neq', label: '!=' },
  { value: 'between', label: 'Between' },
];

function RuleBuilder({ rules = [], onChange }) {
  const handleAdd = () => {
    onChange([...rules, { metric: '', operator: 'gt', value: '', value2: '' }]);
  };

  const handleRemove = (index) => {
    onChange(rules.filter((_, i) => i !== index));
  };

  const handleChange = (index, field, val) => {
    const updated = rules.map((rule, i) =>
      i === index ? { ...rule, [field]: val } : rule
    );
    onChange(updated);
  };

  return (
    <Paper variant="outlined" sx={{ p: 2 }}>
      <Box className="flex items-center justify-between mb-3">
        <Typography variant="subtitle1" fontWeight={600}>
          Screening Rules
        </Typography>
        <Button
          startIcon={<AddCircleOutlineIcon />}
          size="small"
          onClick={handleAdd}
        >
          Add Rule
        </Button>
      </Box>

      {rules.length === 0 && (
        <Typography variant="body2" color="text.secondary" className="text-center py-4">
          No rules defined. Click &quot;Add Rule&quot; to get started.
        </Typography>
      )}

      {rules.map((rule, i) => (
        <Box
          key={i}
          className="flex items-center gap-2 mb-2 flex-wrap"
        >
          <TextField
            select
            label="Metric"
            value={rule.metric}
            onChange={(e) => handleChange(i, 'metric', e.target.value)}
            size="small"
            sx={{ minWidth: 180 }}
          >
            {METRICS.map((m) => (
              <MenuItem key={m.value} value={m.value}>
                {m.label}
              </MenuItem>
            ))}
          </TextField>

          <TextField
            select
            label="Operator"
            value={rule.operator}
            onChange={(e) => handleChange(i, 'operator', e.target.value)}
            size="small"
            sx={{ minWidth: 100 }}
          >
            {OPERATORS.map((o) => (
              <MenuItem key={o.value} value={o.value}>
                {o.label}
              </MenuItem>
            ))}
          </TextField>

          <TextField
            label="Value"
            type="number"
            value={rule.value}
            onChange={(e) => handleChange(i, 'value', e.target.value)}
            size="small"
            sx={{ width: 120 }}
          />

          {rule.operator === 'between' && (
            <TextField
              label="Value 2"
              type="number"
              value={rule.value2 || ''}
              onChange={(e) => handleChange(i, 'value2', e.target.value)}
              size="small"
              sx={{ width: 120 }}
            />
          )}

          <IconButton
            color="error"
            size="small"
            onClick={() => handleRemove(i)}
          >
            <RemoveCircleOutlineIcon />
          </IconButton>
        </Box>
      ))}
    </Paper>
  );
}

export default memo(RuleBuilder);
