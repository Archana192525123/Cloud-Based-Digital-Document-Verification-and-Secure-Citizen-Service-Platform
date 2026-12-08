const _rawOrigin = (import.meta.env?.VITE_API_BASE_URL || window.location.origin)
  .trim()
  .replace(/\/+$/, '')
  .replace(/\/api$/, '');
const API_BASE = _rawOrigin + '/api';

export async function apiRequest(endpoint, method = 'GET', body = null, isFormData = false) {
  const token = localStorage.getItem('securedoc_token');
  const headers = {};
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }
  if (!isFormData) {
    headers['Content-Type'] = 'application/json';
  }

  const options = { method, headers };
  if (body) {
    options.body = isFormData ? body : JSON.stringify(body);
  }

  const res = await fetch(`${API_BASE}${endpoint}`, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.message || `HTTP ${res.status}`);
  }
  return data;
}

export default {
  apiRequest
};
