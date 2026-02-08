import React, { useState } from 'react';
import {
  Box,
  Typography,
  Card,
  CardContent,
  Grid,
  TextField,
  Button,
  Switch,
  FormControlLabel,
  MenuItem,
  Divider,
  Alert,
  Avatar,
} from '@mui/material';
import PersonIcon from '@mui/icons-material/Person';
import NotificationsIcon from '@mui/icons-material/Notifications';
import PaletteIcon from '@mui/icons-material/Palette';
import PublicIcon from '@mui/icons-material/Public';
import { useFormik } from 'formik';
import * as Yup from 'yup';
import useAuthStore from '../stores/authStore';
import useThemeStore from '../stores/themeStore';
import usePortfolioStore from '../stores/portfolioStore';
import { monitoring } from '../api/endpoints';

const profileSchema = Yup.object({
  name: Yup.string().required('Name is required'),
  email: Yup.string().email('Invalid email').required('Email is required'),
});

const MARKETS = [
  { value: 'US', label: 'US Market' },
  { value: 'IN', label: 'India (NSE/BSE)' },
  { value: 'UK', label: 'UK (LSE)' },
  { value: 'EU', label: 'Europe' },
  { value: 'JP', label: 'Japan (TSE)' },
  { value: 'CRYPTO', label: 'Crypto' },
];

export default function Settings() {
  const user = useAuthStore((s) => s.user);
  const darkMode = useThemeStore((s) => s.darkMode);
  const toggleTheme = useThemeStore((s) => s.toggleTheme);
  const selectedMarket = usePortfolioStore((s) => s.selectedMarket);
  const setMarket = usePortfolioStore((s) => s.setMarket);

  const [saved, setSaved] = useState(false);
  const [notifPrefs, setNotifPrefs] = useState({
    email_alerts: true,
    push_alerts: false,
    price_alerts: true,
    dividend_alerts: true,
    rebalance_alerts: true,
    tax_alerts: true,
    weekly_digest: true,
  });

  const profileFormik = useFormik({
    initialValues: {
      name: user?.name || '',
      email: user?.email || '',
    },
    validationSchema: profileSchema,
    onSubmit: async (values) => {
      // would call auth.updateProfile(values)
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    },
  });

  const handleNotifChange = (key) => (e) => {
    setNotifPrefs((prev) => ({ ...prev, [key]: e.target.checked }));
  };

  const saveNotifPrefs = async () => {
    try {
      await monitoring.updatePrefs(notifPrefs);
      setSaved(true);
      setTimeout(() => setSaved(false), 3000);
    } catch {
      // handle error
    }
  };

  return (
    <Box>
      <Typography variant="h4" fontWeight={700} className="mb-2">
        Settings
      </Typography>
      <Typography variant="body2" color="text.secondary" className="mb-6">
        Manage your account, preferences, and notifications
      </Typography>

      {saved && (
        <Alert severity="success" sx={{ mb: 3 }}>
          Settings saved successfully!
        </Alert>
      )}

      <Grid container spacing={3}>
        {/* Profile */}
        <Grid item xs={12} md={6}>
          <Card>
            <CardContent>
              <Box className="flex items-center gap-2 mb-4">
                <PersonIcon color="primary" />
                <Typography variant="h6" fontWeight={600}>
                  Profile
                </Typography>
              </Box>

              <Box className="flex items-center gap-3 mb-4">
                <Avatar sx={{ width: 56, height: 56, bgcolor: 'primary.main', fontSize: '1.5rem' }}>
                  {user?.name?.[0]?.toUpperCase() || 'U'}
                </Avatar>
                <Box>
                  <Typography variant="subtitle1" fontWeight={600}>
                    {user?.name || 'User'}
                  </Typography>
                  <Typography variant="body2" color="text.secondary">
                    {user?.email || 'user@example.com'}
                  </Typography>
                </Box>
              </Box>

              <form onSubmit={profileFormik.handleSubmit}>
                <TextField
                  fullWidth
                  label="Full Name"
                  name="name"
                  value={profileFormik.values.name}
                  onChange={profileFormik.handleChange}
                  onBlur={profileFormik.handleBlur}
                  error={profileFormik.touched.name && Boolean(profileFormik.errors.name)}
                  helperText={profileFormik.touched.name && profileFormik.errors.name}
                  sx={{ mb: 2 }}
                />
                <TextField
                  fullWidth
                  label="Email"
                  name="email"
                  value={profileFormik.values.email}
                  onChange={profileFormik.handleChange}
                  onBlur={profileFormik.handleBlur}
                  error={profileFormik.touched.email && Boolean(profileFormik.errors.email)}
                  helperText={profileFormik.touched.email && profileFormik.errors.email}
                  sx={{ mb: 2 }}
                />
                <Button type="submit" variant="contained">
                  Save Profile
                </Button>
              </form>
            </CardContent>
          </Card>
        </Grid>

        {/* Appearance */}
        <Grid item xs={12} md={6}>
          <Card sx={{ mb: 3 }}>
            <CardContent>
              <Box className="flex items-center gap-2 mb-4">
                <PaletteIcon color="primary" />
                <Typography variant="h6" fontWeight={600}>
                  Appearance
                </Typography>
              </Box>

              <FormControlLabel
                control={<Switch checked={darkMode} onChange={toggleTheme} />}
                label="Dark Mode"
                sx={{ mb: 2, display: 'block' }}
              />

              <Divider sx={{ my: 2 }} />

              <Box className="flex items-center gap-2 mb-3">
                <PublicIcon color="primary" />
                <Typography variant="subtitle1" fontWeight={600}>
                  Default Market
                </Typography>
              </Box>

              <TextField
                select
                fullWidth
                value={selectedMarket}
                onChange={(e) => setMarket(e.target.value)}
                label="Market"
              >
                {MARKETS.map((m) => (
                  <MenuItem key={m.value} value={m.value}>
                    {m.label}
                  </MenuItem>
                ))}
              </TextField>
            </CardContent>
          </Card>
        </Grid>

        {/* Notifications */}
        <Grid item xs={12}>
          <Card>
            <CardContent>
              <Box className="flex items-center gap-2 mb-4">
                <NotificationsIcon color="primary" />
                <Typography variant="h6" fontWeight={600}>
                  Notification Preferences
                </Typography>
              </Box>

              <Grid container spacing={2}>
                {[
                  { key: 'email_alerts', label: 'Email Alerts' },
                  { key: 'push_alerts', label: 'Push Notifications' },
                  { key: 'price_alerts', label: 'Price Alerts' },
                  { key: 'dividend_alerts', label: 'Dividend Alerts' },
                  { key: 'rebalance_alerts', label: 'Rebalance Alerts' },
                  { key: 'tax_alerts', label: 'Tax Reminders' },
                  { key: 'weekly_digest', label: 'Weekly Digest' },
                ].map(({ key, label }) => (
                  <Grid item xs={12} sm={6} md={4} key={key}>
                    <FormControlLabel
                      control={
                        <Switch
                          checked={notifPrefs[key]}
                          onChange={handleNotifChange(key)}
                        />
                      }
                      label={label}
                    />
                  </Grid>
                ))}
              </Grid>

              <Box className="mt-4">
                <Button variant="contained" onClick={saveNotifPrefs}>
                  Save Preferences
                </Button>
              </Box>
            </CardContent>
          </Card>
        </Grid>
      </Grid>
    </Box>
  );
}
