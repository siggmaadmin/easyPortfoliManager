import React, { memo } from 'react';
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
import { Box, Typography, useTheme } from '@mui/material';

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null;
  return (
    <Box
      className="px-3 py-2 rounded-lg shadow-lg"
      sx={{ bgcolor: 'background.paper', border: 1, borderColor: 'divider' }}
    >
      <Typography variant="caption" color="text.secondary">
        {label}
      </Typography>
      {payload.map((p) => (
        <Box key={p.dataKey} className="flex items-center gap-2">
          <Box
            sx={{
              width: 10,
              height: 10,
              borderRadius: '50%',
              bgcolor: p.stroke,
            }}
          />
          <Typography variant="body2" fontWeight={600}>
            {p.name}: {p.value?.toFixed(2)}%
          </Typography>
        </Box>
      ))}
    </Box>
  );
};

function BenchmarkOverlay({
  data = [],
  portfolioKey = 'portfolio',
  benchmarkKey = 'benchmark',
  portfolioLabel = 'My Portfolio',
  benchmarkLabel = 'Benchmark',
  title,
  height = 360,
}) {
  const theme = useTheme();

  if (data.length === 0) {
    return (
      <Box className="flex items-center justify-center" sx={{ height }}>
        <Typography color="text.secondary">No comparison data available</Typography>
      </Box>
    );
  }

  return (
    <Box>
      {title && (
        <Typography variant="h6" className="mb-2">
          {title}
        </Typography>
      )}
      <ResponsiveContainer width="100%" height={height}>
        <LineChart data={data} margin={{ top: 5, right: 20, left: 10, bottom: 5 }}>
          <CartesianGrid
            strokeDasharray="3 3"
            stroke={theme.palette.divider}
          />
          <XAxis
            dataKey="date"
            tick={{ fontSize: 11, fill: theme.palette.text.secondary }}
            tickLine={false}
          />
          <YAxis
            tick={{ fontSize: 11, fill: theme.palette.text.secondary }}
            tickLine={false}
            tickFormatter={(v) => `${v}%`}
          />
          <Tooltip content={<CustomTooltip />} />
          <Legend
            formatter={(value) => (
              <span style={{ color: theme.palette.text.primary, fontSize: 12 }}>
                {value}
              </span>
            )}
          />
          <Line
            type="monotone"
            dataKey={portfolioKey}
            name={portfolioLabel}
            stroke="#1976d2"
            strokeWidth={2.5}
            dot={false}
            activeDot={{ r: 4 }}
          />
          <Line
            type="monotone"
            dataKey={benchmarkKey}
            name={benchmarkLabel}
            stroke="#ff9800"
            strokeWidth={2}
            strokeDasharray="5 5"
            dot={false}
            activeDot={{ r: 4 }}
          />
        </LineChart>
      </ResponsiveContainer>
    </Box>
  );
}

export default memo(BenchmarkOverlay);
