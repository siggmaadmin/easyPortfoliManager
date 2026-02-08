import React, { memo, useState } from 'react';
import {
  AppBar,
  Toolbar,
  IconButton,
  Typography,
  Box,
  MenuItem,
  Menu,
  Avatar,
  Select,
  FormControl,
  Tooltip,
} from '@mui/material';
import MenuIcon from '@mui/icons-material/Menu';
import DarkModeIcon from '@mui/icons-material/DarkMode';
import LightModeIcon from '@mui/icons-material/LightMode';
import PersonIcon from '@mui/icons-material/Person';
import LogoutIcon from '@mui/icons-material/Logout';
import SettingsIcon from '@mui/icons-material/Settings';
import { useNavigate } from 'react-router-dom';
import useAuthStore from '../stores/authStore';
import useThemeStore from '../stores/themeStore';
import usePortfolioStore from '../stores/portfolioStore';
import NotificationBell from './NotificationBell';

const MARKETS = [
  { value: 'US', label: 'US Market' },
  { value: 'IN', label: 'India (NSE/BSE)' },
  { value: 'UK', label: 'UK (LSE)' },
  { value: 'EU', label: 'Europe' },
  { value: 'JP', label: 'Japan (TSE)' },
  { value: 'CRYPTO', label: 'Crypto' },
];

function TopBar({ onMenuToggle }) {
  const navigate = useNavigate();
  const user = useAuthStore((s) => s.user);
  const logout = useAuthStore((s) => s.logout);
  const darkMode = useThemeStore((s) => s.darkMode);
  const toggleTheme = useThemeStore((s) => s.toggleTheme);
  const selectedMarket = usePortfolioStore((s) => s.selectedMarket);
  const setMarket = usePortfolioStore((s) => s.setMarket);

  const [userMenuAnchor, setUserMenuAnchor] = useState(null);

  const handleUserMenuOpen = (e) => setUserMenuAnchor(e.currentTarget);
  const handleUserMenuClose = () => setUserMenuAnchor(null);

  const handleLogout = () => {
    handleUserMenuClose();
    logout();
    navigate('/login');
  };

  const handleSettings = () => {
    handleUserMenuClose();
    navigate('/settings');
  };

  return (
    <AppBar
      position="sticky"
      elevation={0}
      sx={{
        bgcolor: 'background.paper',
        color: 'text.primary',
        borderBottom: 1,
        borderColor: 'divider',
        zIndex: (theme) => theme.zIndex.drawer - 1,
      }}
    >
      <Toolbar sx={{ gap: 1 }}>
        {/* Mobile menu toggle */}
        <IconButton
          edge="start"
          color="inherit"
          onClick={onMenuToggle}
          sx={{ display: { md: 'none' } }}
        >
          <MenuIcon />
        </IconButton>

        <Box sx={{ flex: 1 }} />

        {/* Market selector */}
        <FormControl size="small" sx={{ minWidth: 140 }}>
          <Select
            value={selectedMarket}
            onChange={(e) => setMarket(e.target.value)}
            variant="outlined"
            sx={{ fontSize: '0.85rem', fontWeight: 500 }}
          >
            {MARKETS.map((m) => (
              <MenuItem key={m.value} value={m.value}>
                {m.label}
              </MenuItem>
            ))}
          </Select>
        </FormControl>

        {/* Notification bell */}
        <NotificationBell />

        {/* Theme toggle */}
        <Tooltip title={darkMode ? 'Light mode' : 'Dark mode'}>
          <IconButton color="inherit" onClick={toggleTheme}>
            {darkMode ? <LightModeIcon /> : <DarkModeIcon />}
          </IconButton>
        </Tooltip>

        {/* User menu */}
        <Tooltip title="Account">
          <IconButton onClick={handleUserMenuOpen} sx={{ ml: 0.5 }}>
            <Avatar
              sx={{ width: 34, height: 34, bgcolor: 'primary.main', fontSize: '0.9rem' }}
            >
              {user?.name?.[0]?.toUpperCase() || <PersonIcon fontSize="small" />}
            </Avatar>
          </IconButton>
        </Tooltip>

        <Menu
          anchorEl={userMenuAnchor}
          open={Boolean(userMenuAnchor)}
          onClose={handleUserMenuClose}
          anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }}
          transformOrigin={{ vertical: 'top', horizontal: 'right' }}
        >
          <Box className="px-4 py-2">
            <Typography variant="subtitle2" fontWeight={600}>
              {user?.name || 'User'}
            </Typography>
            <Typography variant="caption" color="text.secondary">
              {user?.email || ''}
            </Typography>
          </Box>
          <MenuItem onClick={handleSettings}>
            <SettingsIcon fontSize="small" sx={{ mr: 1.5 }} />
            Settings
          </MenuItem>
          <MenuItem onClick={handleLogout}>
            <LogoutIcon fontSize="small" sx={{ mr: 1.5 }} />
            Logout
          </MenuItem>
        </Menu>
      </Toolbar>
    </AppBar>
  );
}

export default memo(TopBar);
