// La sesión se guarda por pestaña (sessionStorage), no en localStorage.
//
// localStorage es uno solo para todas las pestañas del mismo sitio: si en una
// pestaña entraba otra cuenta, pisaba el token y la primera pestaña pasaba a
// actuar como ese otro usuario; y un logout o un 401 en cualquier pestaña
// sacaba a todas. El backend ya era stateless (JWT), así que el límite de
// "una sesión" estaba solo acá.
//
// Con sessionStorage cada pestaña tiene su propia cuenta. Recargar mantiene
// la sesión; "Duplicar pestaña" copia la sesión y desde ahí cada una sigue
// por su lado. Una pestaña nueva arranca sin sesión y pide entrar.

const CLAVES = ['token', 'nombre', 'rol'];

function almacen() {
  return typeof sessionStorage !== 'undefined' ? sessionStorage : null;
}

// Restos de la versión anterior: un token compartido en localStorage haría
// que todas las pestañas arranquen con la misma cuenta.
try {
  if (typeof localStorage !== 'undefined') {
    CLAVES.forEach((k) => localStorage.removeItem(k));
  }
} catch {
  // Navegador sin acceso a localStorage (modo privado estricto): nada que limpiar.
}

export function leerSesion() {
  const s = almacen();
  const token = s?.getItem('token');
  if (!token) return null;
  return { token, nombre: s.getItem('nombre'), rol: s.getItem('rol') };
}

export function obtenerToken() {
  return almacen()?.getItem('token') ?? null;
}

export function guardarSesion({ token, nombre, rol }) {
  const s = almacen();
  if (!s) return;
  s.setItem('token', token);
  s.setItem('nombre', nombre ?? '');
  s.setItem('rol', rol ?? '');
}

export function borrarSesion() {
  const s = almacen();
  if (!s) return;
  CLAVES.forEach((k) => s.removeItem(k));
}
