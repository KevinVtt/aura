import { createContext, useContext, useState, useCallback } from 'react';
import { leerSesion, guardarSesion, borrarSesion } from '../api/session';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  // Cada pestaña tiene su propia sesión: ver api/session.js.
  const [user, setUser] = useState(() => leerSesion());

  const login = useCallback((data) => {
    guardarSesion(data);
    setUser({ token: data.token, nombre: data.nombre, rol: data.rol });
  }, []);

  const logout = useCallback(() => {
    borrarSesion();
    setUser(null);
  }, []);

  return (
    <AuthContext.Provider value={{ user, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
