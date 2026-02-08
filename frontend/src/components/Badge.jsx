import React, { memo } from 'react';
import { Chip } from '@mui/material';

const FRAMEWORK_COLORS = {
  value: { bg: '#e3f2fd', color: '#0d47a1' },
  growth: { bg: '#e8f5e9', color: '#1b5e20' },
  momentum: { bg: '#fff3e0', color: '#e65100' },
  dividend: { bg: '#f3e5f5', color: '#6a1b9a' },
  quality: { bg: '#e0f7fa', color: '#006064' },
  canslim: { bg: '#fce4ec', color: '#880e4f' },
  default: { bg: '#f5f5f5', color: '#616161' },
};

function Badge({ label, framework, size = 'small', onClick }) {
  const key = (framework || label || '').toLowerCase();
  const colors =
    Object.entries(FRAMEWORK_COLORS).find(([k]) => key.includes(k))?.[1] ||
    FRAMEWORK_COLORS.default;

  return (
    <Chip
      label={label || framework || 'N/A'}
      size={size}
      onClick={onClick}
      sx={{
        backgroundColor: colors.bg,
        color: colors.color,
        fontWeight: 600,
        fontSize: size === 'small' ? '0.7rem' : '0.8rem',
        cursor: onClick ? 'pointer' : 'default',
        '&:hover': onClick
          ? { opacity: 0.85 }
          : {},
      }}
    />
  );
}

export default memo(Badge);
