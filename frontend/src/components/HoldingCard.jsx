import React, { memo } from 'react';
import { Card, CardContent, Typography, Box } from '@mui/material';
import { LineChart, Line, ResponsiveContainer } from 'recharts';
import Badge from './Badge';

function HoldingCard({
  symbol = '',
  name = '',
  quantity = 0,
  buyPrice = 0,
  currentPrice = 0,
  framework,
  sparklineData = [],
  onClick,
}) {
  const invested = quantity * buyPrice;
  const current = quantity * currentPrice;
  const gainLoss = current - invested;
  const gainPct = invested > 0 ? ((gainLoss / invested) * 100) : 0;
  const isPositive = gainLoss >= 0;

  const sparkData = sparklineData.length > 0
    ? sparklineData.map((v, i) => ({ i, v }))
    : Array.from({ length: 20 }, (_, i) => ({ i, v: currentPrice + (Math.random() - 0.5) * currentPrice * 0.05 }));

  return (
    <Card
      className="hover-card cursor-pointer"
      onClick={onClick}
      sx={{
        minWidth: 260,
        transition: 'transform 0.2s, box-shadow 0.2s',
        '&:hover': { transform: 'translateY(-2px)' },
      }}
    >
      <CardContent sx={{ pb: '12px !important' }}>
        <Box className="flex items-start justify-between mb-2">
          <Box>
            <Typography variant="h6" fontWeight={700} sx={{ lineHeight: 1.2 }}>
              {symbol}
            </Typography>
            <Typography variant="caption" color="text.secondary" noWrap sx={{ maxWidth: 140, display: 'block' }}>
              {name}
            </Typography>
          </Box>
          {framework && <Badge label={framework} />}
        </Box>

        <Box className="flex items-end justify-between">
          <Box>
            <Typography variant="body2" color="text.secondary">
              {quantity} shares @ ${buyPrice.toFixed(2)}
            </Typography>
            <Typography variant="h6" fontWeight={700}>
              ${currentPrice.toFixed(2)}
            </Typography>
            <Typography
              variant="body2"
              fontWeight={600}
              sx={{ color: isPositive ? '#4caf50' : '#f44336' }}
            >
              {isPositive ? '+' : ''}${gainLoss.toFixed(2)} ({isPositive ? '+' : ''}{gainPct.toFixed(2)}%)
            </Typography>
          </Box>

          <Box className="sparkline-container">
            <ResponsiveContainer width={100} height={40}>
              <LineChart data={sparkData}>
                <Line
                  type="monotone"
                  dataKey="v"
                  stroke={isPositive ? '#4caf50' : '#f44336'}
                  strokeWidth={1.5}
                  dot={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </Box>
        </Box>
      </CardContent>
    </Card>
  );
}

export default memo(HoldingCard);
