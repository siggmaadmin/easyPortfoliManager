import React, { memo } from 'react';
import { Card, CardContent, Typography, Box, Divider } from '@mui/material';
import AccountBalanceIcon from '@mui/icons-material/AccountBalance';

function TaxSummaryCard({
  stcg = 0,
  ltcg = 0,
  totalTax = 0,
  harvestable = 0,
}) {
  const fmt = (v) => {
    const abs = Math.abs(v);
    const prefix = v < 0 ? '-' : '';
    if (abs >= 1_000_000) return `${prefix}$${(abs / 1_000_000).toFixed(1)}M`;
    if (abs >= 1_000) return `${prefix}$${(abs / 1_000).toFixed(1)}K`;
    return `${prefix}$${abs.toFixed(2)}`;
  };

  const items = [
    { label: 'Short-Term Gains (STCG)', value: stcg, color: stcg >= 0 ? '#4caf50' : '#f44336' },
    { label: 'Long-Term Gains (LTCG)', value: ltcg, color: ltcg >= 0 ? '#4caf50' : '#f44336' },
    { label: 'Estimated Tax', value: totalTax, color: '#ff9800' },
    { label: 'Harvestable Losses', value: harvestable, color: '#2196f3' },
  ];

  return (
    <Card sx={{ height: '100%' }}>
      <CardContent>
        <Box className="flex items-center gap-2 mb-3">
          <AccountBalanceIcon color="primary" />
          <Typography variant="h6">Tax Summary</Typography>
        </Box>

        {items.map((item, i) => (
          <React.Fragment key={item.label}>
            <Box className="flex justify-between items-center py-2">
              <Typography variant="body2" color="text.secondary">
                {item.label}
              </Typography>
              <Typography variant="subtitle1" fontWeight={700} sx={{ color: item.color }}>
                {fmt(item.value)}
              </Typography>
            </Box>
            {i < items.length - 1 && <Divider />}
          </React.Fragment>
        ))}
      </CardContent>
    </Card>
  );
}

export default memo(TaxSummaryCard);
