// La sesión se guarda por pestaña (sessionStorage), no en localStorage.
//
// localStorage es uno solo para todas las pestañas del mismo sitio: si en una
// pestaña entraba otra cuenta, pisaba el token y la primera pestaña pasaba a
// actuar como ese otro usuario; y un logout o un 401 en cualquier pestaña
// sacaba a todas. El backend ya era stateless (JWT), así que el límite de
// "una sesión" estaba solo acá.
//
// Con sessionStorage cada pestaña tiene su propia cuenta. Además se recuerda
// el último login en localStorage solo como punto de partida: una pestaña
// nueva arranca con esa cuenta (para no pedir entrar en cada link) y desde
// ahí sigue por su lado. Mismo comportamiento que MailAutomation.

const CLAVES = ['token', 'nombre', 'rol'];
const ULTIMA = 'aura.ultimaSesion';

function porPestana() {
  return typeof sessionStorage !== 'undefined' ? sessionStorage : null;
}

function compartido() {
  try {
    return typeof localStorage !== 'undefined' ? localStorage : null;
  } catch {
    return null; // modo privado estricto
  }
}

// Restos de la versión anterior: el token compartido de antes no se reutiliza.
compartido() && CLAVES.forEach((k) => compartido().removeItem(k));

function leerUltima() {
  try {
    const datos = JSON.parse(compartido()?.getItem(ULTIMA) ?? 'null');
    return datos?.token ? datos : null;
  } catch {
    return null;
  }
}

function escribirPestana(s, { token, nombre, rol }) {
  s.setItem('token', token);
  s.setItem('nombre', nombre ?? '');
  s.setItem('rol', rol ?? '');
}

export function leerSesion() {
  const s = porPestana();
  if (!s) return null;
  const token = s.getItem('token');
  if (token) return { token, nombre: s.getItem('nombre'), rol: s.getItem('rol') };

  // Pestaña nueva: arranca con el último login y se lo queda como propio.
  const ultima = leerUltima();
  if (!ultima) return null;
  escribirPestana(s, ultima);
  return { token: ultima.token, nombre: ultima.nombre ?? '', rol: ultima.rol ?? '' };
}

export function obtenerToken() {
  return leerSesion()?.token ?? null;
}

export function guardarSesion(datos) {
  const s = porPestana();
  if (!s) return;
  escribirPestana(s, datos);
  compartido()?.setItem(ULTIMA, JSON.stringify({ token: datos.token, nombre: datos.nombre, rol: datos.rol }));
}

export function borrarSesion() {
  const s = porPestana();
  if (!s) return;
  const token = s.getItem('token');
  CLAVES.forEach((k) => s.removeItem(k));
  // Si esta pestaña era la del último login, que una pestaña nueva no la
  // reviva. Si otra pestaña entró después, su sesión queda como está.
  if (token && leerUltima()?.token === token) compartido()?.removeItem(ULTIMA);
}
