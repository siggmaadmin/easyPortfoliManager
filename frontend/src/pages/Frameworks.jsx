import React, { useState, useMemo } from 'react';
import {
  Box,
  Typography,
  Card,
  CardContent,
  Button,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  TextField,
  Grid,
  IconButton,
  Chip,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Skeleton,
  Alert,
  Tooltip,
  MenuItem,
} from '@mui/material';
import AddIcon from '@mui/icons-material/Add';
import EditIcon from '@mui/icons-material/Edit';
import DeleteIcon from '@mui/icons-material/Delete';
import PlayArrowIcon from '@mui/icons-material/PlayArrow';
import HistoryIcon from '@mui/icons-material/History';
import { useFormik } from 'formik';
import * as Yup from 'yup';
import {
  useFrameworks,
  useCreateFramework,
  useUpdateFramework,
  useDeleteFramework,
  useMatchFramework,
} from '../hooks/useAPI';
import RuleBuilder from '../components/RuleBuilder';
import Badge from '../components/Badge';

const frameworkSchema = Yup.object({
  name: Yup.string().required('Name is required'),
  description: Yup.string(),
  category: Yup.string().required('Category is required'),
});

const CATEGORIES = ['value', 'growth', 'momentum', 'dividend', 'quality', 'canslim', 'custom'];

export default function Frameworks() {
  const { data: frameworksData, isLoading } = useFrameworks();
  const createMutation = useCreateFramework();
  const updateMutation = useUpdateFramework();
  const deleteMutation = useDeleteFramework();
  const matchMutation = useMatchFramework();

  const [dialogOpen, setDialogOpen] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [rules, setRules] = useState([]);
  const [matchResults, setMatchResults] = useState(null);
  const [historyDialog, setHistoryDialog] = useState(null);

  const frameworksList = frameworksData?.frameworks || frameworksData || [];

  const formik = useFormik({
    initialValues: { name: '', description: '', category: 'value' },
    validationSchema: frameworkSchema,
    onSubmit: async (values, { resetForm }) => {
      const payload = { ...values, rules };
      try {
        if (editingId) {
          await updateMutation.mutateAsync({ id: editingId, data: payload });
        } else {
          await createMutation.mutateAsync(payload);
        }
        resetForm();
        setRules([]);
        setEditingId(null);
        setDialogOpen(false);
      } catch {
        // error handled by mutation
      }
    },
  });

  const handleEdit = (fw) => {
    setEditingId(fw.id);
    formik.setValues({
      name: fw.name || '',
      description: fw.description || '',
      category: fw.category || 'custom',
    });
    setRules(fw.rules || []);
    setDialogOpen(true);
  };

  const handleDelete = async (id) => {
    if (window.confirm('Delete this framework?')) {
      deleteMutation.mutate(id);
    }
  };

  const handleMatch = async (id) => {
    try {
      const result = await matchMutation.mutateAsync({ id, params: {} });
      setMatchResults(result.data);
    } catch {
      // error handled
    }
  };

  const handleNew = () => {
    setEditingId(null);
    formik.resetForm();
    setRules([]);
    setDialogOpen(true);
  };

  return (
    <Box>
      {/* Header */}
      <Box className="flex flex-wrap items-center justify-between gap-3 mb-6">
        <Box>
          <Typography variant="h4" fontWeight={700}>
            Investment Frameworks
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Create and manage stock screening frameworks
          </Typography>
        </Box>
        <Button variant="contained" startIcon={<AddIcon />} onClick={handleNew}>
          New Framework
        </Button>
      </Box>

      {/* Frameworks table */}
      <Card sx={{ mb: 3 }}>
        <CardContent>
          {isLoading ? (
            <Box>
              {[1, 2, 3].map((i) => (
                <Skeleton key={i} variant="rectangular" height={56} sx={{ mb: 1 }} />
              ))}
            </Box>
          ) : frameworksList.length === 0 ? (
            <Box className="text-center py-12">
              <Typography color="text.secondary" className="mb-2">
                No frameworks created yet.
              </Typography>
              <Button variant="outlined" startIcon={<AddIcon />} onClick={handleNew}>
                Create Your First Framework
              </Button>
            </Box>
          ) : (
            <TableContainer>
              <Table>
                <TableHead>
                  <TableRow>
                    <TableCell sx={{ fontWeight: 700 }}>Name</TableCell>
                    <TableCell sx={{ fontWeight: 700 }}>Category</TableCell>
                    <TableCell sx={{ fontWeight: 700 }}>Rules</TableCell>
                    <TableCell sx={{ fontWeight: 700 }}>Description</TableCell>
                    <TableCell sx={{ fontWeight: 700 }} align="right">Actions</TableCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {frameworksList.map((fw) => (
                    <TableRow key={fw.id} hover>
                      <TableCell>
                        <Typography variant="body2" fontWeight={600}>
                          {fw.name}
                        </Typography>
                      </TableCell>
                      <TableCell>
                        <Badge label={fw.category || 'custom'} />
                      </TableCell>
                      <TableCell>
                        <Chip
                          label={`${(fw.rules || []).length} rules`}
                          size="small"
                          variant="outlined"
                        />
                      </TableCell>
                      <TableCell>
                        <Typography variant="body2" color="text.secondary" noWrap sx={{ maxWidth: 200 }}>
                          {fw.description || '--'}
                        </Typography>
                      </TableCell>
                      <TableCell align="right">
                        <Box className="flex items-center justify-end gap-1">
                          <Tooltip title="Run Screener">
                            <IconButton
                              size="small"
                              color="primary"
                              onClick={() => handleMatch(fw.id)}
                            >
                              <PlayArrowIcon fontSize="small" />
                            </IconButton>
                          </Tooltip>
                          <Tooltip title="History">
                            <IconButton
                              size="small"
                              onClick={() => setHistoryDialog(fw.id)}
                            >
                              <HistoryIcon fontSize="small" />
                            </IconButton>
                          </Tooltip>
                          <Tooltip title="Edit">
                            <IconButton size="small" onClick={() => handleEdit(fw)}>
                              <EditIcon fontSize="small" />
                            </IconButton>
                          </Tooltip>
                          <Tooltip title="Delete">
                            <IconButton
                              size="small"
                              color="error"
                              onClick={() => handleDelete(fw.id)}
                            >
                              <DeleteIcon fontSize="small" />
                            </IconButton>
                          </Tooltip>
                        </Box>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          )}
        </CardContent>
      </Card>

      {/* Match results */}
      {matchResults && (
        <Card sx={{ mb: 3 }}>
          <CardContent>
            <Box className="flex items-center justify-between mb-3">
              <Typography variant="h6" fontWeight={600}>
                Match Results
              </Typography>
              <Button size="small" onClick={() => setMatchResults(null)}>
                Clear
              </Button>
            </Box>
            {(matchResults.matches || matchResults || []).length === 0 ? (
              <Typography color="text.secondary">No stocks matched this framework.</Typography>
            ) : (
              <Grid container spacing={2}>
                {(matchResults.matches || matchResults || []).map((m, i) => (
                  <Grid item xs={12} sm={6} md={4} key={m.symbol || i}>
                    <Card variant="outlined">
                      <CardContent sx={{ py: 2, '&:last-child': { pb: 2 } }}>
                        <Box className="flex items-center justify-between">
                          <Typography variant="subtitle2" fontWeight={700}>
                            {m.symbol}
                          </Typography>
                          <Chip
                            label={`${m.score || m.match_pct || 0}% match`}
                            size="small"
                            color={
                              (m.score || m.match_pct || 0) >= 70
                                ? 'success'
                                : 'warning'
                            }
                          />
                        </Box>
                        <Typography variant="caption" color="text.secondary">
                          {m.name || ''}
                        </Typography>
                      </CardContent>
                    </Card>
                  </Grid>
                ))}
              </Grid>
            )}
          </CardContent>
        </Card>
      )}

      {/* Create / Edit dialog */}
      <Dialog
        open={dialogOpen}
        onClose={() => setDialogOpen(false)}
        maxWidth="md"
        fullWidth
      >
        <form onSubmit={formik.handleSubmit}>
          <DialogTitle>
            {editingId ? 'Edit Framework' : 'New Framework'}
          </DialogTitle>
          <DialogContent>
            <Grid container spacing={2} sx={{ mt: 0.5 }}>
              <Grid item xs={12} sm={6}>
                <TextField
                  fullWidth
                  label="Framework Name"
                  name="name"
                  value={formik.values.name}
                  onChange={formik.handleChange}
                  onBlur={formik.handleBlur}
                  error={formik.touched.name && Boolean(formik.errors.name)}
                  helperText={formik.touched.name && formik.errors.name}
                />
              </Grid>
              <Grid item xs={12} sm={6}>
                <TextField
                  fullWidth
                  select
                  label="Category"
                  name="category"
                  value={formik.values.category}
                  onChange={formik.handleChange}
                >
                  {CATEGORIES.map((c) => (
                    <MenuItem key={c} value={c}>
                      {c.charAt(0).toUpperCase() + c.slice(1)}
                    </MenuItem>
                  ))}
                </TextField>
              </Grid>
              <Grid item xs={12}>
                <TextField
                  fullWidth
                  label="Description"
                  name="description"
                  multiline
                  rows={2}
                  value={formik.values.description}
                  onChange={formik.handleChange}
                />
              </Grid>
              <Grid item xs={12}>
                <RuleBuilder rules={rules} onChange={setRules} />
              </Grid>
            </Grid>
          </DialogContent>
          <DialogActions sx={{ px: 3, pb: 2 }}>
            <Button onClick={() => setDialogOpen(false)}>Cancel</Button>
            <Button
              type="submit"
              variant="contained"
              disabled={createMutation.isPending || updateMutation.isPending}
            >
              {editingId ? 'Update' : 'Create'}
            </Button>
          </DialogActions>
        </form>
      </Dialog>

      {/* History dialog */}
      <Dialog
        open={Boolean(historyDialog)}
        onClose={() => setHistoryDialog(null)}
        maxWidth="sm"
        fullWidth
      >
        <DialogTitle>Framework History</DialogTitle>
        <DialogContent>
          <Typography variant="body2" color="text.secondary">
            History of screening runs and matched results will appear here once the framework has been executed.
          </Typography>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setHistoryDialog(null)}>Close</Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}
