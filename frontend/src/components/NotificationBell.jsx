import React, { memo, useState } from 'react';
import {
  IconButton,
  Badge as MuiBadge,
  Popover,
  Box,
  Typography,
  List,
  ListItem,
  ListItemText,
  ListItemIcon,
  Divider,
  Button,
  Chip,
} from '@mui/material';
import NotificationsIcon from '@mui/icons-material/Notifications';
import ErrorOutlineIcon from '@mui/icons-material/ErrorOutline';
import InfoOutlinedIcon from '@mui/icons-material/InfoOutlined';
import WarningAmberIcon from '@mui/icons-material/WarningAmber';
import CheckCircleOutlineIcon from '@mui/icons-material/CheckCircleOutline';
import { useAlerts, useMarkAlertRead } from '../hooks/useAPI';
import { formatDistanceToNow } from 'date-fns';

const SEVERITY_ICON = {
  error: <ErrorOutlineIcon color="error" fontSize="small" />,
  warning: <WarningAmberIcon color="warning" fontSize="small" />,
  info: <InfoOutlinedIcon color="info" fontSize="small" />,
  success: <CheckCircleOutlineIcon color="success" fontSize="small" />,
};

function NotificationBell() {
  const [anchorEl, setAnchorEl] = useState(null);
  const { data: alertsData } = useAlerts({ limit: 20 });
  const markRead = useMarkAlertRead();

  const alerts = alertsData?.alerts || alertsData || [];
  const unreadCount = alerts.filter((a) => !a.read).length;

  const handleOpen = (e) => setAnchorEl(e.currentTarget);
  const handleClose = () => setAnchorEl(null);

  const handleMarkRead = (id) => {
    markRead.mutate(id);
  };

  return (
    <>
      <IconButton color="inherit" onClick={handleOpen}>
        <MuiBadge badgeContent={unreadCount} color="error" max={99}>
          <NotificationsIcon />
        </MuiBadge>
      </IconButton>

      <Popover
        open={Boolean(anchorEl)}
        anchorEl={anchorEl}
        onClose={handleClose}
        anchorOrigin={{ vertical: 'bottom', horizontal: 'right' }}
        transformOrigin={{ vertical: 'top', horizontal: 'right' }}
        slotProps={{
          paper: {
            sx: { width: 380, maxHeight: 480, overflow: 'hidden' },
          },
        }}
      >
        <Box className="flex items-center justify-between p-3">
          <Typography variant="subtitle1" fontWeight={700}>
            Notifications
          </Typography>
          {unreadCount > 0 && (
            <Chip label={`${unreadCount} new`} color="primary" size="small" />
          )}
        </Box>
        <Divider />

        {alerts.length === 0 ? (
          <Box className="flex items-center justify-center py-8">
            <Typography variant="body2" color="text.secondary">
              No notifications yet
            </Typography>
          </Box>
        ) : (
          <List sx={{ maxHeight: 360, overflow: 'auto', py: 0 }}>
            {alerts.map((alert, i) => (
              <React.Fragment key={alert.id || i}>
                <ListItem
                  alignItems="flex-start"
                  sx={{
                    bgcolor: alert.read ? 'transparent' : 'action.hover',
                    cursor: 'pointer',
                    '&:hover': { bgcolor: 'action.selected' },
                  }}
                  onClick={() => !alert.read && handleMarkRead(alert.id)}
                >
                  <ListItemIcon sx={{ minWidth: 36, mt: 0.5 }}>
                    {SEVERITY_ICON[alert.severity] || SEVERITY_ICON.info}
                  </ListItemIcon>
                  <ListItemText
                    primary={
                      <Typography variant="body2" fontWeight={alert.read ? 400 : 600}>
                        {alert.title || alert.message}
                      </Typography>
                    }
                    secondary={
                      <Typography variant="caption" color="text.secondary">
                        {alert.created_at
                          ? formatDistanceToNow(new Date(alert.created_at), { addSuffix: true })
                          : ''}
                      </Typography>
                    }
                  />
                </ListItem>
                {i < alerts.length - 1 && <Divider component="li" />}
              </React.Fragment>
            ))}
          </List>
        )}

        <Divider />
        <Box className="p-2 flex justify-center">
          <Button size="small" onClick={handleClose}>
            View All
          </Button>
        </Box>
      </Popover>
    </>
  );
}

export default memo(NotificationBell);
