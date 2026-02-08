import React, { memo } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  Drawer,
  List,
  ListItem,
  ListItemButton,
  ListItemIcon,
  ListItemText,
  Typography,
  Box,
  Divider,
  useTheme,
} from '@mui/material';
import DashboardIcon from '@mui/icons-material/Dashboard';
import ShowChartIcon from '@mui/icons-material/ShowChart';
import AccountTreeIcon from '@mui/icons-material/AccountTree';
import AccountBalanceIcon from '@mui/icons-material/AccountBalance';
import PaymentsIcon from '@mui/icons-material/Payments';
import CompareArrowsIcon from '@mui/icons-material/CompareArrows';
import BalanceIcon from '@mui/icons-material/Balance';
import AccountBalanceWalletIcon from '@mui/icons-material/AccountBalanceWallet';
import PieChartIcon from '@mui/icons-material/PieChart';
import CurrencyBitcoinIcon from '@mui/icons-material/CurrencyBitcoin';
import InsightsIcon from '@mui/icons-material/Insights';
import SettingsIcon from '@mui/icons-material/Settings';

const DRAWER_WIDTH = 260;

const NAV_ITEMS = [
  { label: 'Dashboard', path: '/', icon: <DashboardIcon /> },
  { label: 'Stocks', path: '/stocks', icon: <ShowChartIcon /> },
  { label: 'Frameworks', path: '/frameworks', icon: <AccountTreeIcon /> },
  { label: 'Tax Center', path: '/tax', icon: <AccountBalanceIcon /> },
  { label: 'Dividends', path: '/dividends', icon: <PaymentsIcon /> },
  { label: 'Benchmarks', path: '/benchmarks', icon: <CompareArrowsIcon /> },
  { label: 'Rebalancing', path: '/rebalancing', icon: <BalanceIcon /> },
  { label: 'Net Worth', path: '/net-worth', icon: <AccountBalanceWalletIcon /> },
  { label: 'ETF Analytics', path: '/etf', icon: <PieChartIcon /> },
  { label: 'Crypto', path: '/crypto', icon: <CurrencyBitcoinIcon /> },
  { label: 'Simulation', path: '/simulation', icon: <InsightsIcon /> },
];

const BOTTOM_ITEMS = [
  { label: 'Settings', path: '/settings', icon: <SettingsIcon /> },
];

function Sidebar({ open = true, onClose }) {
  const location = useLocation();
  const navigate = useNavigate();
  const theme = useTheme();

  const isActive = (path) => {
    if (path === '/') return location.pathname === '/';
    return location.pathname.startsWith(path);
  };

  const handleNav = (path) => {
    navigate(path);
    if (onClose) onClose();
  };

  const renderItem = (item) => (
    <ListItem key={item.path} disablePadding sx={{ mb: 0.5 }}>
      <ListItemButton
        selected={isActive(item.path)}
        onClick={() => handleNav(item.path)}
        sx={{
          borderRadius: 2,
          mx: 1,
          '&.Mui-selected': {
            bgcolor: 'primary.main',
            color: '#fff',
            '&:hover': { bgcolor: 'primary.dark' },
            '& .MuiListItemIcon-root': { color: '#fff' },
          },
        }}
      >
        <ListItemIcon
          sx={{
            minWidth: 40,
            color: isActive(item.path) ? '#fff' : 'text.secondary',
          }}
        >
          {item.icon}
        </ListItemIcon>
        <ListItemText
          primary={item.label}
          primaryTypographyProps={{
            fontSize: '0.875rem',
            fontWeight: isActive(item.path) ? 600 : 500,
          }}
        />
      </ListItemButton>
    </ListItem>
  );

  const drawerContent = (
    <Box className="flex flex-col h-full">
      {/* Logo */}
      <Box className="flex items-center gap-2 px-4 py-4">
        <ShowChartIcon sx={{ color: 'primary.main', fontSize: 32 }} />
        <Typography variant="h6" fontWeight={700} noWrap>
          easyPortfolio
        </Typography>
      </Box>

      <Divider sx={{ mx: 2 }} />

      {/* Main nav */}
      <List sx={{ flex: 1, pt: 2 }}>
        {NAV_ITEMS.map(renderItem)}
      </List>

      {/* Bottom nav */}
      <Divider sx={{ mx: 2 }} />
      <List sx={{ pb: 2, pt: 1 }}>
        {BOTTOM_ITEMS.map(renderItem)}
      </List>
    </Box>
  );

  return (
    <>
      {/* Desktop drawer */}
      <Drawer
        variant="permanent"
        sx={{
          display: { xs: 'none', md: 'block' },
          width: DRAWER_WIDTH,
          flexShrink: 0,
          '& .MuiDrawer-paper': {
            width: DRAWER_WIDTH,
            boxSizing: 'border-box',
            borderRight: `1px solid ${theme.palette.divider}`,
            bgcolor: 'background.paper',
          },
        }}
      >
        {drawerContent}
      </Drawer>

      {/* Mobile drawer */}
      <Drawer
        variant="temporary"
        open={open}
        onClose={onClose}
        ModalProps={{ keepMounted: true }}
        sx={{
          display: { xs: 'block', md: 'none' },
          '& .MuiDrawer-paper': {
            width: DRAWER_WIDTH,
            boxSizing: 'border-box',
            bgcolor: 'background.paper',
          },
        }}
      >
        {drawerContent}
      </Drawer>
    </>
  );
}

export default memo(Sidebar);
