import React, { memo, useMemo } from 'react';
import {
  Card,
  CardContent,
  Typography,
  Box,
  Chip,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
} from '@mui/material';
import CalendarMonthIcon from '@mui/icons-material/CalendarMonth';
import { format, parseISO, isAfter } from 'date-fns';

function DividendCalendar({ payments = [] }) {
  const sorted = useMemo(
    () =>
      [...payments]
        .sort((a, b) => new Date(a.date) - new Date(b.date))
        .slice(0, 20),
    [payments]
  );

  const now = new Date();

  return (
    <Card sx={{ height: '100%' }}>
      <CardContent>
        <Box className="flex items-center gap-2 mb-3">
          <CalendarMonthIcon color="primary" />
          <Typography variant="h6">Upcoming Dividends</Typography>
        </Box>

        {sorted.length === 0 ? (
          <Typography variant="body2" color="text.secondary" className="text-center py-8">
            No upcoming dividend payments found.
          </Typography>
        ) : (
          <TableContainer sx={{ maxHeight: 400 }}>
            <Table size="small" stickyHeader>
              <TableHead>
                <TableRow>
                  <TableCell sx={{ fontWeight: 700 }}>Date</TableCell>
                  <TableCell sx={{ fontWeight: 700 }}>Symbol</TableCell>
                  <TableCell align="right" sx={{ fontWeight: 700 }}>Amount</TableCell>
                  <TableCell sx={{ fontWeight: 700 }}>Status</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {sorted.map((p, i) => {
                  const dt = typeof p.date === 'string' ? parseISO(p.date) : p.date;
                  const upcoming = isAfter(dt, now);
                  return (
                    <TableRow key={`${p.symbol}-${p.date}-${i}`} hover>
                      <TableCell>
                        <Typography variant="body2">
                          {format(dt, 'MMM dd, yyyy')}
                        </Typography>
                      </TableCell>
                      <TableCell>
                        <Typography variant="body2" fontWeight={600}>
                          {p.symbol}
                        </Typography>
                      </TableCell>
                      <TableCell align="right">
                        <Typography variant="body2" fontWeight={600} className="text-gain">
                          ${(p.amount || 0).toFixed(2)}
                        </Typography>
                      </TableCell>
                      <TableCell>
                        <Chip
                          label={upcoming ? 'Upcoming' : 'Paid'}
                          size="small"
                          color={upcoming ? 'warning' : 'success'}
                          variant="outlined"
                          sx={{ fontWeight: 600, fontSize: '0.7rem' }}
                        />
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </TableContainer>
        )}
      </CardContent>
    </Card>
  );
}

export default memo(DividendCalendar);
