import { useState, useEffect, useCallback, useRef } from 'react';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Checkbox,
  Chip,
  CircularProgress,
  Dialog,
  DialogActions,
  DialogContent,
  DialogTitle,
  Divider,
  FormControl,
  FormControlLabel,
  FormGroup,
  FormLabel,
  Grid,
  IconButton,
  LinearProgress,
  Paper,
  Radio,
  RadioGroup,
  Step,
  StepLabel,
  Stepper,
  Switch,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  Tooltip,
  Typography,
} from '@mui/material';
import {
  PlayArrow,
  Stop,
  Refresh,
  Article,
  CheckCircle,
  Cancel,
  HourglassEmpty,
  RadioButtonUnchecked,
  ExpandMore,
  ExpandLess,
} from '@mui/icons-material';
import {
  clustersAPI,
  testsAPI,
  testRunsAPI,
  pluginDiscoveryAPI,
  DiscoveredStorageSystem,
} from '../services/api';
import CaseConfigForm, { parseYamlContent } from '../components/CaseConfigForm';
import { LiveLogViewer } from '../components/LiveLogViewer';
import { useSearchParams } from 'react-router-dom';

// ─── Types ────────────────────────────────────────────────────────────────────

interface Cluster {
  id: string;
  name: string;
  cluster_type: string;
  deployment_status: string;
}

interface Test {
  id: string;
  name: string;
  display_name: string;
  description: string;
  category: string;
  test_type: string;
  estimated_duration: string;
  tags: { tags: string[]; groups?: string[]; yaml_content?: string } | null;
}

interface TestResult {
  id: string;
  test_run_id: string;
  test_id: string;
  status: string;
  duration_seconds: number | null;
  error_message: string | null;
  log_file_path: string | null;
  test?: { display_name: string; name: string; category: string };
}

interface TestRun {
  id: string;
  cluster_id: string;
  status: string;
  browser: string;
  headless: boolean;
  selected_tests: { test_ids?: string[]; marker?: string | null };
  total_tests: number;
  completed_tests: number;
  passed_tests: number;
  failed_tests: number;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
}

const BROWSERS = ['chrome', 'firefox', 'edge'];

const CATEGORY_LABELS: Record<string, string> = {
  plugin: 'Plugin Tests',
  sra_mirroring: 'SRA Mirroring Tests',
  sra_stretch: 'SRA Stretch Cluster Tests',
};

const STEPS = ['Select Cluster', 'Select Tests', 'Configure & Run'];

// ─── Helpers ──────────────────────────────────────────────────────────────────

const statusIcon = (status: string) => {
  switch (status) {
    case 'passed':
    case 'completed': return <CheckCircle color="success" fontSize="small" />;
    case 'failed': return <Cancel color="error" fontSize="small" />;
    case 'running': return <CircularProgress size={14} />;
    case 'pending':
    case 'queued': return <HourglassEmpty color="disabled" fontSize="small" />;
    default: return <RadioButtonUnchecked fontSize="small" />;
  }
};

const statusColor = (status: string): 'success' | 'error' | 'info' | 'warning' | 'default' => {
  switch (status) {
    case 'passed': case 'completed': return 'success';
    case 'failed': return 'error';
    case 'running': return 'info';
    case 'queued': case 'pending': return 'warning';
    default: return 'default';
  }
};

const fmtDuration = (seconds: number | null) =>
  seconds == null ? '—' : seconds < 60 ? `${seconds}s` : `${Math.floor(seconds / 60)}m ${seconds % 60}s`;

// ─── Component ────────────────────────────────────────────────────────────────

export default function TestRuns() {
  const [searchParams] = useSearchParams();

  // Wizard state
  const [activeStep, setActiveStep] = useState(0);
  const [selectedCluster, setSelectedCluster] = useState<Cluster | null>(null);
  const [selectedTestIds, setSelectedTestIds] = useState<string[]>([]);
  const [marker, setMarker] = useState('');
  const [selectedBrowsers, setSelectedBrowsers] = useState<string[]>(['chrome']);
  const [headless, setHeadless] = useState(false);
  const [overridesByTestId, setOverridesByTestId] = useState<Record<string, Record<string, unknown>>>({});

  // Data
  const [clusters, setClusters] = useState<Cluster[]>([]);
  const [tests, setTests] = useState<Test[]>([]);
  const [testRuns, setTestRuns] = useState<TestRun[]>([]);

  // UI state
  const [loading, setLoading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [expandedCategories, setExpandedCategories] = useState<Record<string, boolean>>({
    plugin: true, sra_mirroring: true, sra_stretch: true,
  });

  // Results dialog
  const [resultsDialogOpen, setResultsDialogOpen] = useState(false);
  const [selectedRunResults, setSelectedRunResults] = useState<TestResult[]>([]);
  const [selectedRunForResults, setSelectedRunForResults] = useState<TestRun | null>(null);
  const [loadingResults, setLoadingResults] = useState(false);

  // Log viewer
  const [logViewerOpen, setLogViewerOpen] = useState(false);
  const [logViewerRun, setLogViewerRun] = useState<TestRun | null>(null);

  // Mode 2 — plugin lifecycle
  const [storageSystems, setStorageSystems] = useState<DiscoveredStorageSystem[]>([]);
  const [selectedLifecycleAliases, setSelectedLifecycleAliases] = useState<string[]>([]);
  const [datastoreCount, setDatastoreCount] = useState(1);
  const [discoveringSystems, setDiscoveringSystems] = useState(false);
  const [lifecycleSubmitting, setLifecycleSubmitting] = useState(false);
  const [lifecycleBrowser, setLifecycleBrowser] = useState('chrome');
  const [lifecycleHeadless, setLifecycleHeadless] = useState(false);

  // ─── Load data ──────────────────────────────────────────────────────────────

  const loadClusters = useCallback(async () => {
    try {
      const res = await clustersAPI.list();
      setClusters(res.data.filter((c: Cluster) => c.deployment_status === 'ready'));
    } catch {
      setError('Failed to load clusters');
    }
  }, []);

  const loadTests = useCallback(async () => {
    try {
      const res = await testsAPI.list();
      setTests(res.data);
    } catch {
      setError('Failed to load tests');
    }
  }, []);

  const loadTestRuns = useCallback(async () => {
    try {
      setLoading(true);
      const res = await testRunsAPI.list();
      setTestRuns(res.data);
    } catch {
      setError('Failed to load test runs');
    } finally {
      setLoading(false);
    }
  }, []);

  // Pre-select a test if ?test_id=<id> is present (navigated from Tests page)
  const preSelectHandled = useRef(false);
  useEffect(() => {
    if (preSelectHandled.current) return;
    const testId = searchParams.get('test_id');
    const many = searchParams.get('test_ids');
    const markerParam = searchParams.get('marker');
    if (!testId && !many && !markerParam) return;
    preSelectHandled.current = true;
    const ids = [
      ...(testId ? [testId] : []),
      ...(many ? many.split(',').filter(Boolean) : []),
    ];
    if (ids.length) setSelectedTestIds(ids);
    if (markerParam) setMarker(markerParam);
  }, [searchParams]);

  useEffect(() => {
    loadClusters();
    loadTests();
    loadTestRuns();
  }, [loadClusters, loadTests, loadTestRuns]);

  // Clear Mode 2 discovery when cluster changes
  useEffect(() => {
    setStorageSystems([]);
    setSelectedLifecycleAliases([]);
    setDatastoreCount(1);
  }, [selectedCluster?.id]);

  // Auto-refresh active runs
  useEffect(() => {
    const hasActive = testRuns.some(r => r.status === 'running' || r.status === 'queued');
    if (!hasActive) return;
    const timer = setInterval(loadTestRuns, 3000);
    return () => clearInterval(timer);
  }, [testRuns, loadTestRuns]);

  // Mode 1: seed overrides from sibling YAML when exactly one test is selected
  const singleSelectedTestId = selectedTestIds.length === 1 ? selectedTestIds[0] : null;
  useEffect(() => {
    if (!singleSelectedTestId) {
      setOverridesByTestId({});
      return;
    }
    const test = tests.find((t) => t.id === singleSelectedTestId);
    const parsed = parseYamlContent(test?.tags?.yaml_content);
    setOverridesByTestId(parsed ? { [singleSelectedTestId]: parsed } : {});
  }, [singleSelectedTestId, tests]);

  // ─── Wizard navigation ──────────────────────────────────────────────────────

  const handleNext = () => setActiveStep(s => s + 1);
  const handleBack = () => setActiveStep(s => s - 1);

  const canProceedStep0 = selectedCluster !== null;
  const canProceedStep1 = selectedTestIds.length > 0 || marker.trim().length > 0;
  const canProceedStep2 = selectedBrowsers.length > 0;

  // ─── Test selection helpers ──────────────────────────────────────────────────

  const clusterTopology = (value: string) => (value === 'single' ? 'standalone' : value);
  const runnable = tests.filter((test) => {
    if (!selectedCluster) return true;
    const tag = (test.tags?.tags || []).find((item) => item.startsWith('topology:'));
    const required = tag ? tag.split(':')[1] : null;
    return !required || required === clusterTopology(selectedCluster.cluster_type);
  });

  const testsByCategory = runnable.reduce<Record<string, Test[]>>((acc, t) => {
    if (!acc[t.category]) acc[t.category] = [];
    acc[t.category].push(t);
    return acc;
  }, {});

  const compatibleCategories = Object.keys(testsByCategory);

  const toggleTest = (id: string) => {
    setSelectedTestIds(prev =>
      prev.includes(id) ? prev.filter(x => x !== id) : [...prev, id]
    );
  };

  const toggleCategory = (category: string) => {
    const categoryIds = (testsByCategory[category] || []).map(t => t.id);
    const allSelected = categoryIds.every(id => selectedTestIds.includes(id));
    if (allSelected) {
      setSelectedTestIds(prev => prev.filter(id => !categoryIds.includes(id)));
    } else {
      setSelectedTestIds(prev => [...new Set([...prev, ...categoryIds])]);
    }
  };

  const toggleBrowser = (browser: string) => {
    setSelectedBrowsers(prev =>
      prev.includes(browser) ? prev.filter(b => b !== browser) : [...prev, browser]
    );
  };

  // ─── Submit ──────────────────────────────────────────────────────────────────

  const handleSubmit = async () => {
    if (!selectedCluster) return;
    setSubmitting(true);
    setError(null);
    try {
      const runnableIds = new Set(runnable.map((test) => test.id));
      const testIds = selectedTestIds.filter((id) => runnableIds.has(id));
      const mode1Overrides =
        testIds.length === 1 && Object.keys(overridesByTestId).length
          ? overridesByTestId
          : undefined;
      await testRunsAPI.create({
        cluster_id: selectedCluster.id,
        browser: selectedBrowsers.join(','),
        headless,
        marker: marker.trim() || null,
        selected_tests: {
          test_ids: testIds,
          marker: marker.trim() || null,
          overrides: mode1Overrides,
        },
      });
      // Reset wizard
      setActiveStep(0);
      setSelectedCluster(null);
      setSelectedTestIds([]);
      setMarker('');
      setSelectedBrowsers(['chrome']);
      setHeadless(false);
      setOverridesByTestId({});
      await loadTestRuns();
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to start test run');
    } finally {
      setSubmitting(false);
    }
  };

  // ─── Results dialog ──────────────────────────────────────────────────────────

  const openResults = async (run: TestRun) => {
    setSelectedRunForResults(run);
    setResultsDialogOpen(true);
    setLoadingResults(true);
    try {
      const res = await testRunsAPI.results(run.id);
      setSelectedRunResults(res.data);
    } catch {
      setError('Failed to load test results');
    } finally {
      setLoadingResults(false);
    }
  };

  const openLogs = (run: TestRun) => {
    setLogViewerRun(run);
    setLogViewerOpen(true);
  };

  const handleStop = async (runId: string) => {
    try {
      await testRunsAPI.stop(runId);
      await loadTestRuns();
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to stop test run');
    }
  };

  // ─── Mode 2 lifecycle ────────────────────────────────────────────────────────

  const resetLifecyclePanel = () => {
    setStorageSystems([]);
    setSelectedLifecycleAliases([]);
    setDatastoreCount(1);
    setLifecycleBrowser('chrome');
    setLifecycleHeadless(false);
  };

  const refreshStorageSystems = async () => {
    setDiscoveringSystems(true);
    setError(null);
    try {
      const res = await pluginDiscoveryAPI.storageSystems();
      const systems: DiscoveredStorageSystem[] = res.data || [];
      setStorageSystems(systems);
      setSelectedLifecycleAliases((prev) =>
        prev.filter((alias) => {
          const sys = systems.find((s) => s.alias === alias);
          return Boolean(sys && (sys.replica_pools?.length || 0) > 0);
        })
      );
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to discover storage systems');
      setStorageSystems([]);
      setSelectedLifecycleAliases([]);
    } finally {
      setDiscoveringSystems(false);
    }
  };

  const toggleLifecycleSystem = (alias: string) => {
    setSelectedLifecycleAliases((prev) => {
      const next = prev.includes(alias)
        ? prev.filter((a) => a !== alias)
        : [...prev, alias];
      setDatastoreCount((n) => Math.max(n, next.length || 1));
      return next;
    });
  };

  const selectedLifecycleSystems = storageSystems.filter(
    (s) => selectedLifecycleAliases.includes(s.alias)
  );
  const canRunLifecycle =
    storageSystems.length > 0 &&
    selectedLifecycleSystems.length > 0 &&
    datastoreCount >= selectedLifecycleSystems.length &&
    !lifecycleSubmitting &&
    !discoveringSystems;

  const handleLifecycleSubmit = async () => {
    if (!selectedCluster || !canRunLifecycle) return;
    setLifecycleSubmitting(true);
    setError(null);
    try {
      await testRunsAPI.createLifecycle({
        cluster_id: selectedCluster.id,
        browser: lifecycleBrowser,
        headless: lifecycleHeadless,
        datastore_count: datastoreCount,
        systems: selectedLifecycleSystems.map((s) => ({
          alias: s.alias,
          replica_pools: s.replica_pools || [],
        })),
      });
      setActiveStep(0);
      setSelectedCluster(null);
      setSelectedTestIds([]);
      setMarker('');
      setSelectedBrowsers(['chrome']);
      setHeadless(false);
      setOverridesByTestId({});
      resetLifecyclePanel();
      await loadTestRuns();
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to start lifecycle run');
    } finally {
      setLifecycleSubmitting(false);
    }
  };

  // ─── Render ──────────────────────────────────────────────────────────────────

  return (
    <Box>
      {/* Header */}
      <Box display="flex" justifyContent="space-between" alignItems="center" mb={3}>
        <Typography variant="h4">Test Runs</Typography>
        <Button variant="outlined" startIcon={<Refresh />} onClick={loadTestRuns}>
          Refresh
        </Button>
      </Box>

      {error && (
        <Alert severity="error" sx={{ mb: 2 }} onClose={() => setError(null)}>
          {error}
        </Alert>
      )}

      {/* ── Wizard ── */}
      <Card sx={{ mb: 4 }}>
        <CardContent>
          <Typography variant="h6" gutterBottom>New Test Run</Typography>
          <Stepper activeStep={activeStep} sx={{ mb: 3 }}>
            {STEPS.map(label => (
              <Step key={label}><StepLabel>{label}</StepLabel></Step>
            ))}
          </Stepper>

          {/* Step 0 — Select Cluster */}
          {activeStep === 0 && (
            <Box>
              <Typography variant="body2" color="text.secondary" mb={2}>
                Select a <strong>ready</strong> CEPH cluster to run tests against.
              </Typography>
              {clusters.length === 0 ? (
                <Alert severity="info">
                  No ready clusters available. Deploy a cluster first.
                </Alert>
              ) : (
                <Grid container spacing={2}>
                  {clusters.map(cluster => (
                    <Grid item xs={12} sm={6} md={4} key={cluster.id}>
                      <Paper
                        variant="outlined"
                        onClick={() => setSelectedCluster(cluster)}
                        sx={{
                          p: 2,
                          cursor: 'pointer',
                          borderWidth: 2,
                          borderColor: selectedCluster?.id === cluster.id ? 'primary.main' : 'divider',
                          bgcolor: selectedCluster?.id === cluster.id ? 'primary.50' : 'background.paper',
                          '&:hover': { borderColor: 'primary.light' },
                        }}
                      >
                        <Typography variant="subtitle1" fontWeight="medium">{cluster.name}</Typography>
                        <Chip
                          label={cluster.cluster_type}
                          size="small"
                          color={
                            cluster.cluster_type === 'single' ? 'primary'
                            : cluster.cluster_type === 'mirrored' ? 'secondary'
                            : 'default'
                          }
                          sx={{ mt: 1 }}
                        />
                      </Paper>
                    </Grid>
                  ))}
                </Grid>
              )}
              <Box display="flex" justifyContent="flex-end" mt={3}>
                <Button variant="contained" onClick={handleNext} disabled={!canProceedStep0}>
                  Next
                </Button>
              </Box>
            </Box>
          )}

          {/* Step 1 — Select Tests */}
          {activeStep === 1 && (
            <Box>
              <Typography variant="body2" color="text.secondary" mb={2}>
                Select tests, or enter a marker expression, for <strong>{selectedCluster?.name}</strong>.
                Tests whose topology mark does not match this cluster are hidden.
              </Typography>
              <TextField
                fullWidth
                size="small"
                label="Marker expression"
                value={marker}
                onChange={(e) => setMarker(e.target.value)}
                placeholder="plugin and snapshot"
                helperText="Examples: plugin, sra_mirroring, scale, plugin and not scale"
                sx={{ mb: 2 }}
              />
              {compatibleCategories.map(category => {
                const catTests = testsByCategory[category] || [];
                const categoryIds = catTests.map(t => t.id);
                const selectedCount = categoryIds.filter(id => selectedTestIds.includes(id)).length;
                const allSelected = selectedCount === categoryIds.length && categoryIds.length > 0;
                const expanded = expandedCategories[category] ?? true;

                return (
                  <Paper key={category} variant="outlined" sx={{ mb: 2 }}>
                    <Box
                      display="flex"
                      alignItems="center"
                      px={2}
                      py={1}
                      sx={{ cursor: 'pointer', bgcolor: 'grey.50' }}
                      onClick={() => setExpandedCategories(p => ({ ...p, [category]: !p[category] }))}
                    >
                      <Checkbox
                        checked={allSelected}
                        indeterminate={selectedCount > 0 && !allSelected}
                        onClick={e => { e.stopPropagation(); toggleCategory(category); }}
                        size="small"
                      />
                      <Typography variant="subtitle1" fontWeight="medium" flex={1}>
                        {CATEGORY_LABELS[category] || category}
                      </Typography>
                      <Chip label={`${selectedCount}/${catTests.length}`} size="small" sx={{ mr: 1 }} />
                      {expanded ? <ExpandLess /> : <ExpandMore />}
                    </Box>
                    {expanded && (
                      <Box px={2} pb={1}>
                        {catTests.map(test => (
                          <Box
                            key={test.id}
                            display="flex"
                            alignItems="flex-start"
                            py={0.5}
                            sx={{ borderTop: '1px solid', borderColor: 'divider' }}
                          >
                            <Checkbox
                              checked={selectedTestIds.includes(test.id)}
                              onChange={() => toggleTest(test.id)}
                              size="small"
                            />
                            <Box flex={1} ml={1}>
                              <Typography variant="body2" fontWeight="medium">
                                {test.display_name || test.name}
                              </Typography>
                              <Typography variant="caption" color="text.secondary">
                                {test.description}
                              </Typography>
                            </Box>
                            {test.estimated_duration && (
                              <Chip
                                label={`~${test.estimated_duration}`}
                                size="small"
                                variant="outlined"
                                sx={{ ml: 1, alignSelf: 'center' }}
                              />
                            )}
                          </Box>
                        ))}
                      </Box>
                    )}
                  </Paper>
                );
              })}
              <Box display="flex" justifyContent="space-between" mt={3}>
                <Button onClick={handleBack}>Back</Button>
                <Button variant="contained" onClick={handleNext} disabled={!canProceedStep1}>
                  Next ({selectedTestIds.length} selected)
                </Button>
              </Box>
            </Box>
          )}

          {/* Step 2 — Configure & Run */}
          {activeStep === 2 && (
            <Box>
              <Grid container spacing={4}>
                <Grid item xs={12} md={6}>
                  <FormControl component="fieldset">
                    <FormLabel component="legend">Browser(s)</FormLabel>
                    <FormGroup row>
                      {BROWSERS.map(browser => (
                        <FormControlLabel
                          key={browser}
                          control={
                            <Checkbox
                              checked={selectedBrowsers.includes(browser)}
                              onChange={() => toggleBrowser(browser)}
                            />
                          }
                          label={browser.charAt(0).toUpperCase() + browser.slice(1)}
                        />
                      ))}
                    </FormGroup>
                    <Typography variant="caption" color="text.secondary">
                      One test run will be created per selected browser.
                    </Typography>
                  </FormControl>
                </Grid>

                <Grid item xs={12} md={6}>
                  <FormLabel>Execution Mode</FormLabel>
                  <Box display="flex" alignItems="center" gap={2} mt={1}>
                    <Typography>Regular</Typography>
                    <Switch checked={headless} onChange={e => setHeadless(e.target.checked)} />
                    <Typography>Headless</Typography>
                  </Box>
                </Grid>

                <Grid item xs={12}>
                  <Divider sx={{ my: 1 }} />
                  <Typography variant="subtitle2" gutterBottom>Summary</Typography>
                  <Typography variant="body2">
                    Cluster: <strong>{selectedCluster?.name}</strong> ({selectedCluster?.cluster_type})
                  </Typography>
                  <Typography variant="body2">
                    Tests: <strong>{selectedTestIds.length}</strong>
                    {marker.trim() ? ` · marker ${marker.trim()}` : ''}
                  </Typography>
                  <Typography variant="body2">
                    Browsers: <strong>{selectedBrowsers.join(', ')}</strong>
                  </Typography>
                  <Typography variant="body2">
                    Mode: <strong>{headless ? 'Headless' : 'Regular'}</strong>
                  </Typography>
                </Grid>

                {singleSelectedTestId && (() => {
                  const test = tests.find((t) => t.id === singleSelectedTestId);
                  const cfg = overridesByTestId[singleSelectedTestId];
                  if (!test || !cfg) return null;
                  return (
                    <Grid item xs={12}>
                      <Divider sx={{ my: 1 }} />
                      <CaseConfigForm
                        testLabel={test.display_name || test.name}
                        value={cfg}
                        onChange={(next) =>
                          setOverridesByTestId({ [singleSelectedTestId]: next })
                        }
                      />
                    </Grid>
                  );
                })()}
              </Grid>

              <Box display="flex" justifyContent="space-between" mt={3}>
                <Button onClick={handleBack}>Back</Button>
                <Button
                  variant="contained"
                  color="primary"
                  startIcon={submitting ? <CircularProgress size={18} /> : <PlayArrow />}
                  onClick={handleSubmit}
                  disabled={!canProceedStep2 || submitting}
                >
                  {submitting ? 'Starting...' : 'Start Test Run'}
                </Button>
              </Box>
            </Box>
          )}
        </CardContent>
      </Card>

      {/* ── Mode 2 — Run plugin lifecycle (after cluster selected) ── */}
      {selectedCluster && (
        <Card sx={{ mb: 4 }}>
          <CardContent>
            <Typography variant="h6" gutterBottom>
              Run plugin lifecycle
            </Typography>
            <Typography variant="body2" color="text.secondary" mb={2}>
              Mode 2 for <strong>{selectedCluster.name}</strong>: discover storage systems,
              select systems with replica pools, then queue create → snapshot → protect → clone.
            </Typography>

            <Box display="flex" alignItems="center" gap={2} mb={2} flexWrap="wrap">
              <Button
                variant="outlined"
                startIcon={
                  discoveringSystems ? <CircularProgress size={16} /> : <Refresh />
                }
                onClick={refreshStorageSystems}
                disabled={discoveringSystems}
              >
                {discoveringSystems ? 'Discovering…' : 'Refresh storage systems'}
              </Button>
              {storageSystems.length > 0 && (
                <Typography variant="caption" color="text.secondary">
                  {storageSystems.length} system(s) discovered
                </Typography>
              )}
            </Box>

            {storageSystems.length === 0 && !discoveringSystems ? (
              <Alert severity="info" sx={{ mb: 2 }}>
                No storage systems loaded. Click Refresh storage systems to discover from the live plugin.
              </Alert>
            ) : (
              <FormControl component="fieldset" sx={{ mb: 2, display: 'block' }}>
                <FormLabel component="legend">Storage systems</FormLabel>
                <FormGroup>
                  {storageSystems.map((sys) => {
                    const hasPools = (sys.replica_pools?.length || 0) > 0;
                    return (
                      <FormControlLabel
                        key={sys.alias}
                        control={
                          <Checkbox
                            checked={selectedLifecycleAliases.includes(sys.alias)}
                            onChange={() => toggleLifecycleSystem(sys.alias)}
                            disabled={!hasPools || discoveringSystems}
                            size="small"
                          />
                        }
                        label={
                          <Box>
                            <Typography variant="body2" component="span">
                              {sys.alias}
                            </Typography>
                            <Typography
                              variant="caption"
                              color="text.secondary"
                              display="block"
                            >
                              {hasPools
                                ? `Replica pools: ${sys.replica_pools.join(', ')}`
                                : 'No replica pools — cannot select'}
                            </Typography>
                          </Box>
                        }
                      />
                    );
                  })}
                </FormGroup>
              </FormControl>
            )}

            <Grid container spacing={3} alignItems="center" mb={2}>
              <Grid item xs={12} sm={4}>
                <TextField
                  type="number"
                  label="Datastore count"
                  size="small"
                  fullWidth
                  value={datastoreCount}
                  onChange={(e) => {
                    const n = Number(e.target.value);
                    if (Number.isNaN(n)) return;
                    setDatastoreCount(
                      Math.max(selectedLifecycleSystems.length || 1, Math.floor(n))
                    );
                  }}
                  inputProps={{
                    min: Math.max(1, selectedLifecycleSystems.length),
                    step: 1,
                  }}
                  helperText={
                    selectedLifecycleSystems.length > 0
                      ? `Minimum ${selectedLifecycleSystems.length} (one per selected system)`
                      : 'Select at least one system'
                  }
                />
              </Grid>
              <Grid item xs={12} sm={4}>
                <FormControl component="fieldset">
                  <FormLabel component="legend">Browser</FormLabel>
                  <RadioGroup
                    row
                    value={lifecycleBrowser}
                    onChange={(e) => setLifecycleBrowser(e.target.value)}
                  >
                    {BROWSERS.map((browser) => (
                      <FormControlLabel
                        key={browser}
                        value={browser}
                        control={<Radio size="small" />}
                        label={browser.charAt(0).toUpperCase() + browser.slice(1)}
                      />
                    ))}
                  </RadioGroup>
                </FormControl>
              </Grid>
              <Grid item xs={12} sm={4}>
                <FormLabel>Execution Mode</FormLabel>
                <Box display="flex" alignItems="center" gap={2} mt={0.5}>
                  <Typography variant="body2">Regular</Typography>
                  <Switch
                    checked={lifecycleHeadless}
                    onChange={(e) => setLifecycleHeadless(e.target.checked)}
                    size="small"
                  />
                  <Typography variant="body2">Headless</Typography>
                </Box>
              </Grid>
            </Grid>

            <Button
              variant="contained"
              color="primary"
              startIcon={
                lifecycleSubmitting ? <CircularProgress size={18} /> : <PlayArrow />
              }
              onClick={handleLifecycleSubmit}
              disabled={!canRunLifecycle}
            >
              {lifecycleSubmitting ? 'Starting…' : 'Run lifecycle'}
            </Button>
          </CardContent>
        </Card>
      )}

      {/* ── Test Runs Table ── */}
      <Typography variant="h6" gutterBottom>Run History</Typography>
      {loading ? (
        <Box display="flex" justifyContent="center" p={4}><CircularProgress /></Box>
      ) : testRuns.length === 0 ? (
        <Paper sx={{ p: 4, textAlign: 'center' }}>
          <Typography color="text.secondary">No test runs yet. Start one above.</Typography>
        </Paper>
      ) : (
        <TableContainer component={Paper}>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>Cluster</TableCell>
                <TableCell>Browser</TableCell>
                <TableCell>Mode</TableCell>
                <TableCell>Status</TableCell>
                <TableCell>Progress</TableCell>
                <TableCell>Results</TableCell>
                <TableCell>Started</TableCell>
                <TableCell align="right">Actions</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {testRuns.map(run => {
                const clusterName = clusters.find(c => c.id === run.cluster_id)?.name || run.cluster_id;
                const progress = run.total_tests > 0 ? (run.completed_tests / run.total_tests) * 100 : 0;
                return (
                  <TableRow key={run.id} hover>
                    <TableCell>{clusterName}</TableCell>
                    <TableCell>
                      <Chip label={run.browser} size="small" variant="outlined" />
                    </TableCell>
                    <TableCell>
                      <Chip label={run.headless ? 'Headless' : 'Regular'} size="small" />
                    </TableCell>
                    <TableCell>
                      <Box display="flex" alignItems="center" gap={1}>
                        {statusIcon(run.status)}
                        <Chip label={run.status} size="small" color={statusColor(run.status)} />
                      </Box>
                    </TableCell>
                    <TableCell sx={{ minWidth: 140 }}>
                      <Box>
                        <LinearProgress
                          variant="determinate"
                          value={progress}
                          color={run.failed_tests > 0 ? 'error' : 'primary'}
                          sx={{ mb: 0.5, borderRadius: 1 }}
                        />
                        <Typography variant="caption" color="text.secondary">
                          {run.completed_tests}/{run.total_tests}
                        </Typography>
                      </Box>
                    </TableCell>
                    <TableCell>
                      <Typography variant="caption">
                        <span style={{ color: '#2e7d32' }}>✓{run.passed_tests}</span>
                        {' / '}
                        <span style={{ color: '#c62828' }}>✗{run.failed_tests}</span>
                      </Typography>
                    </TableCell>
                    <TableCell>
                      {run.started_at
                        ? new Date(run.started_at).toLocaleString()
                        : '—'}
                    </TableCell>
                    <TableCell align="right">
                      <Tooltip title="View Logs">
                        <IconButton size="small" color="info" onClick={() => openLogs(run)}>
                          <Article />
                        </IconButton>
                      </Tooltip>
                      <Tooltip title="View Results">
                        <IconButton size="small" onClick={() => openResults(run)}>
                          <CheckCircle />
                        </IconButton>
                      </Tooltip>
                      {(run.status === 'running' || run.status === 'queued') && (
                        <Tooltip title="Stop">
                          <IconButton size="small" color="error" onClick={() => handleStop(run.id)}>
                            <Stop />
                          </IconButton>
                        </Tooltip>
                      )}
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </TableContainer>
      )}

      {/* ── Results Dialog ── */}
      <Dialog
        open={resultsDialogOpen}
        onClose={() => setResultsDialogOpen(false)}
        maxWidth="md"
        fullWidth
      >
        <DialogTitle>
          Test Results
          {selectedRunForResults && (
            <Chip
              label={selectedRunForResults.browser}
              size="small"
              sx={{ ml: 1 }}
              variant="outlined"
            />
          )}
        </DialogTitle>
        <DialogContent dividers>
          {loadingResults ? (
            <Box display="flex" justifyContent="center" p={4}><CircularProgress /></Box>
          ) : selectedRunResults.length === 0 ? (
            <Typography color="text.secondary">No results yet.</Typography>
          ) : (
            <Table size="small">
              <TableHead>
                <TableRow>
                  <TableCell>Test</TableCell>
                  <TableCell>Status</TableCell>
                  <TableCell>Duration</TableCell>
                  <TableCell>Error</TableCell>
                </TableRow>
              </TableHead>
              <TableBody>
                {selectedRunResults.map(result => (
                  <TableRow key={result.id}>
                    <TableCell>
                      {result.test?.display_name || result.test?.name || result.test_id}
                    </TableCell>
                    <TableCell>
                      <Box display="flex" alignItems="center" gap={0.5}>
                        {statusIcon(result.status)}
                        <Chip
                          label={result.status}
                          size="small"
                          color={statusColor(result.status)}
                        />
                      </Box>
                    </TableCell>
                    <TableCell>{fmtDuration(result.duration_seconds)}</TableCell>
                    <TableCell>
                      <Typography
                        variant="caption"
                        color="error"
                        sx={{ maxWidth: 300, display: 'block', overflow: 'hidden', textOverflow: 'ellipsis' }}
                      >
                        {result.error_message || '—'}
                      </Typography>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setResultsDialogOpen(false)}>Close</Button>
        </DialogActions>
      </Dialog>

      {/* ── Live Log Viewer ── */}
      {logViewerRun && (
        <LiveLogViewer
          open={logViewerOpen}
          onClose={() => setLogViewerOpen(false)}
          clusterId={logViewerRun.id}
          clusterName={`Test Run — ${clusters.find(c => c.id === logViewerRun.cluster_id)?.name || ''} / ${logViewerRun.browser}`}
          wsPath={`/ws/test-run-logs/${logViewerRun.id}`}
        />
      )}
    </Box>
  );
}
