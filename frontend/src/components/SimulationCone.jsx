import React, { memo } from 'react';
import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Line,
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
      <Typography variant="caption" color="text.secondary" gutterBottom>
        Year {label}
      </Typography>
      {payload
        .filter((p) => p.value != null)
        .map((p) => (
          <Typography key={p.dataKey} variant="body2" sx={{ color: p.stroke || p.fill }}>
            {p.name}: ${(p.value || 0).toLocaleString()}
          </Typography>
        ))}
    </Box>
  );
};

function SimulationCone({
  data = [],
  height = 400,
  title,
}) {
  const theme = useTheme();

  if (data.length === 0) {
    return (
      <Box className="flex items-center justify-center" sx={{ height }}>
        <Typography color="text.secondary">
          Run a simulation to see results
        </Typography>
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
        <AreaChart data={data} margin={{ top: 10, right: 20, left: 10, bottom: 5 }}>
          <CartesianGrid strokeDasharray="3 3" stroke={theme.palette.divider} />
          <XAxis
            dataKey="year"
            tick={{ fontSize: 11, fill: theme.palette.text.secondary }}
            tickLine={false}
          />
          <YAxis
            tick={{ fontSize: 11, fill: theme.palette.text.secondary }}
            tickLine={false}
            tickFormatter={(v) =>
              v >= 1_000_000 ? `$${(v / 1_000_000).toFixed(1)}M` : `$${(v / 1_000).toFixed(0)}K`
            }
          />
          <Tooltip content={<CustomTooltip />} />
          <Legend />

          {/* 5th - 95th percentile band */}
          <Area
            type="monotone"
            dataKey="p95"
            name="95th Percentile"
            stroke="transparent"
            fill="#1976d2"
            fillOpacity={0.08}
            stackId="band1"
          />
          <Area
            type="monotone"
            dataKey="p5"
            name="5th Percentile"
            stroke="transparent"
            fill="#ffffff"
            fillOpacity={1}
            stackId="band1"
          />

          {/* 25th - 75th percentile band */}
          <Area
            type="monotone"
            dataKey="p75"
            name="75th Percentile"
            stroke="transparent"
            fill="#1976d2"
            fillOpacity={0.15}
          />
          <Area
            type="monotone"
            dataKey="p25"
            name="25th Percentile"
            stroke="transparent"
            fill={theme.palette.background.paper}
            fillOpacity={1}
          />

          {/* Median line */}
          <Line
            type="monotone"
            dataKey="median"
            name="Median"
            stroke="#1976d2"
            strokeWidth={2.5}
            dot={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </Box>
  );
}

export default memo(SimulationCone);
