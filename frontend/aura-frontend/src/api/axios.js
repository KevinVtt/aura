import axios from 'axios';
import { obtenerToken, borrarSesion } from './session';

const api = axios.create({
  baseURL: process.env.REACT_APP_API_URL || 'http://localhost:8080',
  headers: { 'Content-Type': 'application/json' },
});

// Agrega el token JWT automáticamente en cada request
api.interceptors.request.use((config) => {
  const token = obtenerToken();
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

// Si el token expiró redirige al login
api.interceptors.response.use(
  (res) => res,
  (err) => {
    // Un 401 en /auth/login son credenciales incorrectas: Login.jsx muestra el error.
    const isLogin = err.config?.url?.includes('/auth/login');
    if (err.response?.status === 401 && !isLogin) {
      // Solo esta pestaña: las otras pueden tener otra cuenta con su token vigente.
      borrarSesion();
      window.location.href = '/login';
    }
    return Promise.reject(err);
  }
);

export default api;