import React, { memo } from 'react';
import {
  Box,
  Typography,
  LinearProgress,
  Card,
  CardContent,
} from '@mui/material';
import FlagIcon from '@mui/icons-material/Flag';

function GoalProgressBar({
  name = 'Goal',
  currentValue = 0,
  targetValue = 100,
  deadline,
  color = 'primary',
}) {
  const pct = targetValue > 0 ? Math.min((currentValue / targetValue) * 100, 100) : 0;
  const remaining = Math.max(targetValue - currentValue, 0);

  const getColor = () => {
    if (pct >= 100) return 'success';
    if (pct >= 70) return 'primary';
    if (pct >= 40) return 'warning';
    return 'error';
  };

  const fmt = (v) =>
    v >= 1_000_000
      ? `$${(v / 1_000_000).toFixed(1)}M`
      : v >= 1_000
        ? `$${(v / 1_000).toFixed(1)}K`
        : `$${v.toFixed(0)}`;

  return (
    <Card variant="outlined" sx={{ mb: 2 }}>
      <CardContent sx={{ py: 2, '&:last-child': { pb: 2 } }}>
        <Box className="flex items-center justify-between mb-1">
          <Box className="flex items-center gap-2">
            <FlagIcon color={getColor()} fontSize="small" />
            <Typography variant="subtitle2" fontWeight={600}>
              {name}
            </Typography>
          </Box>
          <Typography variant="caption" color="text.secondary">
            {pct.toFixed(0)}%
          </Typography>
        </Box>

        <LinearProgress
          variant="determinate"
          value={pct}
          color={getColor()}
          sx={{ height: 8, borderRadius: 4, mb: 1 }}
        />

        <Box className="flex justify-between">
          <Typography variant="caption" color="text.secondary">
            {fmt(currentValue)} / {fmt(targetValue)}
          </Typography>
          {deadline && (
            <Typography variant="caption" color="text.secondary">
              Deadline: {deadline}
            </Typography>
          )}
        </Box>

        {remaining > 0 && (
          <Typography variant="caption" color="text.secondary" sx={{ mt: 0.5, display: 'block' }}>
            {fmt(remaining)} remaining
          </Typography>
        )}
      </CardContent>
    </Card>
  );
}

export default memo(GoalProgressBar);
