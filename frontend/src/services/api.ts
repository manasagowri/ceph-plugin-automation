import axios from 'axios';

const api = axios.create({
  baseURL: '/api',
  headers: {
    'Content-Type': 'application/json',
  },
});

export const clustersAPI = {
  list: () => api.get('/clusters'),
  get: (id: string) => api.get(`/clusters/${id}`),
  create: (data: any) => api.post('/clusters', data),
  register: (data: any) => api.post('/clusters/register', data),
  update: (id: string, data: any) => api.put(`/clusters/${id}`, data),
  delete: (id: string) => api.delete(`/clusters/${id}`),
  deploy: (id: string) => api.post(`/clusters/${id}/deploy`),
  status: (id: string) => api.get(`/clusters/${id}/status`),
};

export const vmsAPI = {
  list: (vcenter?: string) => api.get('/vms', { params: vcenter ? { vcenter } : {} }),
  datastores: (vcenter: string) => api.get('/vms/datastores', { params: { vcenter } }),
  createBatch: (data: any) => api.post('/vms/batches', data),
  getBatch: (id: string) => api.get(`/vms/batches/${id}`),
};

export const deploymentsAPI = {
  start: (data: any) => api.post('/deployments', data),
};

export const testsAPI = {
  list: (params?: any) => api.get('/tests', { params }),
  get: (id: string) => api.get(`/tests/${id}`),
  categories: () => api.get('/tests/categories'),
  discover: () => api.post('/tests/discover'),
};

/** Mode 1 create payload — selected_tests.overrides is { [testId]: caseConfigDict }. */
export interface TestRunCreatePayload {
  cluster_id: string;
  browser: string;
  headless: boolean;
  marker?: string | null;
  selected_tests: {
    test_ids: string[];
    marker?: string | null;
    overrides?: Record<string, Record<string, unknown>>;
  };
}

/** One storage system from live plugin discovery. */
export interface DiscoveredStorageSystem {
  alias: string;
  replica_pools: string[];
}

/** Mode 2 create payload for plugin lifecycle runs. */
export interface LifecycleRunCreatePayload {
  cluster_id: string;
  browser: string;
  headless: boolean;
  datastore_count: number;
  systems: DiscoveredStorageSystem[];
}

export const pluginDiscoveryAPI = {
  storageSystems: () =>
    api.post<DiscoveredStorageSystem[]>('/plugin-discovery/storage-systems'),
};

export const testRunsAPI = {
  list: (params?: any) => api.get('/test-runs', { params }),
  get: (id: string) => api.get(`/test-runs/${id}`),
  create: (data: TestRunCreatePayload) => api.post('/test-runs', data),
  createLifecycle: (data: LifecycleRunCreatePayload) =>
    api.post('/test-runs/lifecycle', data),
  stop: (id: string) => api.post(`/test-runs/${id}/stop`),
  results: (id: string) => api.get(`/test-runs/${id}/results`),
  log: (runId: string, resultId: string) =>
    api.get(`/test-runs/${runId}/results/${resultId}/log`, { responseType: 'text' }),
};

export default api;
