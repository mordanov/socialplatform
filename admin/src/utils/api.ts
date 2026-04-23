import axios from 'axios';

const BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

export const api = axios.create({
  baseURL: BASE_URL,
  headers: { 'Content-Type': 'application/json' },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (res) => res,
  (err) => {
    if (err.response?.status === 401 || err.response?.status === 403) {
      localStorage.removeItem('access_token');
      window.location.href = '/login';
    }
    return Promise.reject(err);
  }
);

export const authApi = {
  login: (email: string, password: string) =>
    api.post('/api/v1/auth/login', { email, password }),
};

export const analyticsApi = {
  overview: () => api.get('/api/v1/analytics/overview'),
  engagement: (days = 30) => api.get('/api/v1/analytics/engagement', { params: { days } }),
  growth: (days = 30) => api.get('/api/v1/analytics/growth', { params: { days } }),
  retention: () => api.get('/api/v1/analytics/retention'),
  content: (days = 7) => api.get('/api/v1/analytics/content', { params: { days } }),
  centrality: () => api.get('/api/v1/analytics/centrality'),
};
