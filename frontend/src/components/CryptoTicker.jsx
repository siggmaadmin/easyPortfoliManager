import React, { memo } from 'react';
import { Box, Typography, Chip } from '@mui/material';
import TrendingUpIcon from '@mui/icons-material/TrendingUp';
import TrendingDownIcon from '@mui/icons-material/TrendingDown';

function CryptoTicker({ coins = [] }) {
  const defaultCoins = coins.length > 0 ? coins : [
    { symbol: 'BTC', name: 'Bitcoin', price: 0, change24h: 0 },
    { symbol: 'ETH', name: 'Ethereum', price: 0, change24h: 0 },
    { symbol: 'SOL', name: 'Solana', price: 0, change24h: 0 },
  ];

  const fmt = (v) => {
    if (!v) return '$0.00';
    return v >= 1 ? `$${v.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}` : `$${v.toFixed(6)}`;
  };

  return (
    <Box
      className="flex gap-3 overflow-x-auto py-2 px-1"
      sx={{ '&::-webkit-scrollbar': { display: 'none' } }}
    >
      {defaultCoins.map((coin) => {
        const isPositive = coin.change24h >= 0;
        return (
          <Box
            key={coin.symbol}
            className="flex items-center gap-2 px-3 py-1.5 rounded-lg shrink-0"
            sx={{
              bgcolor: 'background.paper',
              border: 1,
              borderColor: 'divider',
              minWidth: 160,
            }}
          >
            <Box>
              <Typography variant="caption" fontWeight={700} color="text.primary">
                {coin.symbol}
              </Typography>
              <Typography variant="body2" fontWeight={600}>
                {fmt(coin.price)}
              </Typography>
            </Box>
            <Chip
              size="small"
              icon={isPositive ? <TrendingUpIcon fontSize="small" /> : <TrendingDownIcon fontSize="small" />}
              label={`${isPositive ? '+' : ''}${(coin.change24h || 0).toFixed(2)}%`}
              color={isPositive ? 'success' : 'error'}
              variant="outlined"
              sx={{ ml: 'auto', fontWeight: 600, fontSize: '0.7rem' }}
            />
          </Box>
        );
      })}
    </Box>
  );
}

export default memo(CryptoTicker);
