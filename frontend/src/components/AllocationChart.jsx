import React, { memo } from 'react';
import { PieChart, Pie, Cell, Tooltip, ResponsiveContainer, Legend } from 'recharts';
import { Box, Typography, useTheme } from '@mui/material';

const COLORS = [
  '#1976d2', '#4caf50', '#ff9800', '#f44336', '#9c27b0',
  '#00bcd4', '#ff5722', '#607d8b', '#e91e63', '#3f51b5',
  '#8bc34a', '#ffc107', '#795548', '#009688', '#cddc39',
];

const CustomTooltip = ({ active, payload }) => {
  if (!active || !payload?.length) return null;
  const d = payload[0];
  return (
    <Box
      className="px-3 py-2 rounded-lg shadow-lg"
      sx={{ bgcolor: 'background.paper', border: 1, borderColor: 'divider' }}
    >
      <Typography variant="body2" fontWeight={600}>
        {d.name}
      </Typography>
      <Typography variant="body2" color="text.secondary">
        {d.value.toFixed(2)}% &mdash; ${(d.payload.amount || 0).toLocaleString()}
      </Typography>
    </Box>
  );
};

function AllocationChart({
  data = [],
  title,
  innerRadius = 60,
  outerRadius = 100,
  height = 320,
  showLegend = true,
}) {
  const theme = useTheme();

  const chartData = data.map((d) => ({
    name: d.name || d.label || d.symbol || 'Unknown',
    value: d.value || d.weight || d.percentage || 0,
    amount: d.amount || d.marketValue || 0,
  }));

  if (chartData.length === 0) {
    return (
      <Box className="flex items-center justify-center" sx={{ height }}>
        <Typography color="text.secondary">No allocation data available</Typography>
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
        <PieChart>
          <Pie
            data={chartData}
            cx="50%"
            cy="50%"
            innerRadius={innerRadius}
            outerRadius={outerRadius}
            paddingAngle={2}
            dataKey="value"
            animationBegin={0}
            animationDuration={800}
          >
            {chartData.map((_, idx) => (
              <Cell
                key={`cell-${idx}`}
                fill={COLORS[idx % COLORS.length]}
                stroke={theme.palette.background.paper}
                strokeWidth={2}
              />
            ))}
          </Pie>
          <Tooltip content={<CustomTooltip />} />
          {showLegend && (
            <Legend
              formatter={(value) => (
                <span style={{ color: theme.palette.text.primary, fontSize: 12 }}>
                  {value}
                </span>
              )}
            />
          )}
        </PieChart>
      </ResponsiveContainer>
    </Box>
  );
}

export default memo(AllocationChart);
