/** @jest-environment node */
// Simula dos pestañas del mismo navegador: cada una con su sessionStorage y
// las dos compartiendo localStorage, como pasa en Chrome o Firefox.

function crearAlmacen() {
  const valores = new Map();
  return {
    getItem: (k) => (valores.has(k) ? valores.get(k) : null),
    setItem: (k, v) => valores.set(k, String(v)),
    removeItem: (k) => valores.delete(k),
    clear: () => valores.clear(),
  };
}

const localCompartido = crearAlmacen();

function abrirPestana() {
  const propio = crearAlmacen();
  let modulo;
  const usar = (fn) => {
    global.sessionStorage = propio;
    global.localStorage = localCompartido;
    return fn(modulo);
  };
  jest.isolateModules(() => {
    global.sessionStorage = propio;
    global.localStorage = localCompartido;
    modulo = require('./session');
  });
  return usar;
}

afterEach(() => {
  delete global.sessionStorage;
  delete global.localStorage;
  localCompartido.clear();
});

test('entrar con otra cuenta en otra pestaña no cambia la sesión de la primera', () => {
  const pestanaA = abrirPestana();
  const pestanaB = abrirPestana();

  pestanaA((s) => s.guardarSesion({ token: 'tok-ana', nombre: 'Ana', rol: 'ADMIN' }));
  pestanaB((s) => s.guardarSesion({ token: 'tok-beto', nombre: 'Beto', rol: 'EMPLEADO' }));

  expect(pestanaA((s) => s.leerSesion())).toEqual({ token: 'tok-ana', nombre: 'Ana', rol: 'ADMIN' });
  expect(pestanaB((s) => s.leerSesion())).toEqual({ token: 'tok-beto', nombre: 'Beto', rol: 'EMPLEADO' });
  expect(pestanaA((s) => s.obtenerToken())).toBe('tok-ana');
});

test('cerrar sesión en una pestaña no saca a la otra', () => {
  const pestanaA = abrirPestana();
  const pestanaB = abrirPestana();
  pestanaA((s) => s.guardarSesion({ token: 'tok-ana', nombre: 'Ana', rol: 'ADMIN' }));
  pestanaB((s) => s.guardarSesion({ token: 'tok-beto', nombre: 'Beto', rol: 'ADMIN' }));

  pestanaB((s) => s.borrarSesion());

  expect(pestanaB((s) => s.leerSesion())).toBeNull();
  expect(pestanaA((s) => s.obtenerToken())).toBe('tok-ana');
});

test('no deja nada de la sesión en localStorage', () => {
  const pestana = abrirPestana();
  pestana((s) => s.guardarSesion({ token: 'tok', nombre: 'Ana', rol: 'ADMIN' }));
  expect(localCompartido.getItem('token')).toBeNull();
});

test('borra el token viejo compartido de localStorage al cargar', () => {
  localCompartido.setItem('token', 'tok-viejo');
  localCompartido.setItem('rol', 'ADMIN');
  localCompartido.setItem('otra-cosa', 'se queda');

  const pestana = abrirPestana();

  expect(pestana((s) => s.leerSesion())).toBeNull();
  expect(localCompartido.getItem('token')).toBeNull();
  expect(localCompartido.getItem('rol')).toBeNull();
  expect(localCompartido.getItem('otra-cosa')).toBe('se queda');
});

test('sin sesión guardada devuelve null', () => {
  const pestana = abrirPestana();
  expect(pestana((s) => s.leerSesion())).toBeNull();
  expect(pestana((s) => s.obtenerToken())).toBeNull();
});
