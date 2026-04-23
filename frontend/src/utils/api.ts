import axios from 'axios';

const BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8001';

export const api = axios.create({
  baseURL: BASE_URL,
  headers: { 'Content-Type': 'application/json' },
});

// Attach JWT from localStorage on every request
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token');
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// Auto-refresh on 401
api.interceptors.response.use(
  (r) => r,
  async (error) => {
    if (error.response?.status === 401) {
      const refresh = localStorage.getItem('refresh_token');
      if (refresh) {
        try {
          const { data } = await axios.post(`${BASE_URL}/api/v1/auth/refresh`, {
            refresh_token: refresh,
          });
          localStorage.setItem('access_token', data.access_token);
          error.config.headers.Authorization = `Bearer ${data.access_token}`;
          return api.request(error.config);
        } catch {
          localStorage.clear();
          window.location.href = '/login';
        }
      }
    }
    return Promise.reject(error);
  }
);

// ── Auth ──
export const authApi = {
  register: (data: { email: string; username: string; password: string; given_name: string; family_name: string }) =>
    api.post('/api/v1/auth/register', data),
  login: (email: string, password: string) =>
    api.post<{ access_token: string; refresh_token: string; id_token: string }>('/api/v1/auth/login', { email, password }),
  logout: () => api.post('/api/v1/auth/logout'),
  me: () => api.get('/api/v1/auth/me'),
};

// ── Feed ──
export const feedApi = {
  getFeed: (cursor?: string) =>
    api.get('/api/v1/feed', { params: { cursor, limit: 20 } }),
};

// ── Posts ──
export const postsApi = {
  create: (data: object) => api.post('/api/v1/posts', data),
  get: (postId: string) => api.get(`/api/v1/posts/${postId}`),
  update: (postId: string, data: object) => api.patch(`/api/v1/posts/${postId}`, data),
  delete: (postId: string) => api.delete(`/api/v1/posts/${postId}`),
  react: (postId: string, emoji: string) => api.post(`/api/v1/posts/${postId}/react`, { emoji }),
  getReactions: (postId: string) => api.get(`/api/v1/posts/${postId}/reactions`),
  presignMedia: (content_type: string, filename: string) =>
    api.post('/api/v1/media/presign', { content_type, filename }),
};

// ── Likes ──
export const likesApi = {
  like: (postId: string) => api.post(`/api/v1/posts/${postId}/like`),
  unlike: (postId: string) => api.delete(`/api/v1/posts/${postId}/like`),
  count: (postId: string) => api.get(`/api/v1/posts/${postId}/likes/count`),
  didILike: (postId: string) => api.get(`/api/v1/posts/${postId}/likes/me`),
};

// ── Profile ──
export const profileApi = {
  me: () => api.get('/api/v1/profiles/me'),
  get: (userId: string) => api.get(`/api/v1/profiles/${userId}`),
  update: (data: object) => api.patch('/api/v1/profiles/me', data),
  updatePrivacy: (data: object) => api.patch('/api/v1/profiles/me/privacy', data),
  follow: (userId: string) => api.post(`/api/v1/profiles/${userId}/follow`),
  unfollow: (userId: string) => api.delete(`/api/v1/profiles/${userId}/follow`),
  followers: (page = 1) => api.get('/api/v1/profiles/me/followers', { params: { page } }),
  following: (page = 1) => api.get('/api/v1/profiles/me/following', { params: { page } }),
};

// ── Comments ──
export const commentsApi = {
  list: (postId: string) => api.get(`/api/v1/posts/${postId}/comments`),
  create: (postId: string, body: string) => api.post(`/api/v1/posts/${postId}/comments`, { body }),
  delete: (commentId: string) => api.delete(`/api/v1/comments/${commentId}`),
};

// ── Search ──
export const searchApi = {
  search: (q: string, type = 'posts', page = 1) =>
    api.get('/api/v1/search', { params: { q, type, page } }),
  trending: () => api.get('/api/v1/search/trending'),
};

// ── Notifications ──
export const notificationsApi = {
  list: () => api.get('/api/v1/notifications'),
  readAll: () => api.patch('/api/v1/notifications/read-all'),
};
