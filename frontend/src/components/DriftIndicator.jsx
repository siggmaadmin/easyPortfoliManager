import React, { memo } from 'react';
import { Chip, Tooltip } from '@mui/material';
import TrendingUpIcon from '@mui/icons-material/TrendingUp';
import TrendingDownIcon from '@mui/icons-material/TrendingDown';
import RemoveIcon from '@mui/icons-material/Remove';

function getDriftSeverity(driftPct) {
  const abs = Math.abs(driftPct);
  if (abs <= 2) return { color: 'success', label: 'On Target', icon: <RemoveIcon /> };
  if (abs <= 5) return { color: 'warning', label: 'Minor Drift', icon: driftPct > 0 ? <TrendingUpIcon /> : <TrendingDownIcon /> };
  return { color: 'error', label: 'Major Drift', icon: driftPct > 0 ? <TrendingUpIcon /> : <TrendingDownIcon /> };
}

function DriftIndicator({ driftPct = 0, assetName }) {
  const { color, label, icon } = getDriftSeverity(driftPct);
  const sign = driftPct > 0 ? '+' : '';

  return (
    <Tooltip title={`${assetName || 'Asset'}: ${sign}${driftPct.toFixed(2)}% drift from target`}>
      <Chip
        icon={icon}
        label={`${sign}${driftPct.toFixed(1)}%`}
        color={color}
        size="small"
        variant="outlined"
        sx={{ fontWeight: 600, minWidth: 90 }}
      />
    </Tooltip>
  );
}

export default memo(DriftIndicator);
