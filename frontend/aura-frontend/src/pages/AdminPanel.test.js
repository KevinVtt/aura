import { act } from 'react';
import { createRoot } from 'react-dom/client';
import AdminPanel from './AdminPanel';

jest.mock('../api/axios', () => ({
  get: jest.fn(),
  post: jest.fn(),
  patch: jest.fn(),
  delete: jest.fn(),
}));
jest.mock('../components/Navbar', () => () => <nav data-testid="navbar" />);

import api from '../api/axios';

function renderPanel() {
  const container = document.createElement('div');
  document.body.appendChild(container);
  const root = createRoot(container);
  act(() => {
    root.render(<AdminPanel />);
  });
  return { container, root };
}

function unmount(root) {
  act(() => root.unmount());
  document.body.innerHTML = '';
}

// El panel abre en la pestaña Documentos: hay que ir a la pestaña pedida.
// Se busca por texto y no por posición: el panel tiene 3 pestañas.
async function irAPestania(container, texto) {
  const boton = [...container.querySelectorAll('.tab')]
    .find((b) => b.textContent.includes(texto));
  act(() => {
    boton.dispatchEvent(new MouseEvent('click', { bubbles: true }));
  });
  await act(async () => {});
}

function clickBoton(container, texto) {
  const boton = [...container.querySelectorAll('button')]
    .find((b) => b.textContent.trim() === texto);
  act(() => {
    boton.dispatchEvent(new MouseEvent('click', { bubbles: true }));
  });
}

function empleado(extra = {}) {
  return {
    id: 2, nombre: 'Juan', rol: 'EMPLEADO', activo: true,
    contacto: { email: 'juan@aura.com' }, esSuperAdmin: false, ...extra,
  };
}

beforeEach(() => {
  api.get.mockReset();
  api.post.mockReset();
  api.patch.mockReset();
  api.delete.mockReset();
  api.get.mockImplementation((url) => {
    if (url === '/usuarios') return Promise.resolve({ data: [empleado()] });
    return Promise.resolve({ data: [] });
  });
});

describe('AdminPanel - cambio de rol', () => {
  test('el rol de un usuario se elige de una lista', async () => {
    const { container, root } = renderPanel();
    await act(async () => {});
    await irAPestania(container, 'Usuarios');

    const select = container.querySelector('.role-select');
    expect(select).not.toBeNull();
    expect([...select.options].map((o) => o.value)).toEqual(['EMPLEADO', 'ADMIN']);
    expect(select.value).toBe('EMPLEADO');
    unmount(root);
  });

  test('elegir otro rol lo manda al backend', async () => {
    api.patch.mockResolvedValue({ data: {} });
    const { container, root } = renderPanel();
    await act(async () => {});
    await irAPestania(container, 'Usuarios');

    const select = container.querySelector('.role-select');
    const setter = Object.getOwnPropertyDescriptor(
      window.HTMLSelectElement.prototype, 'value'
    ).set;
    act(() => {
      setter.call(select, 'ADMIN');
      select.dispatchEvent(new Event('change', { bubbles: true }));
    });
    await act(async () => {});

    expect(api.patch).toHaveBeenCalledWith('/usuarios/2/rol', { rol: 'ADMIN' });
    unmount(root);
  });

  test('al super administrador no se le ofrece cambiar el rol ni desactivarlo', async () => {
    api.get.mockImplementation((url) => {
      if (url === '/usuarios') {
        return Promise.resolve({
          data: [empleado({ id: 1, nombre: 'Admin', rol: 'ADMIN', esSuperAdmin: true })],
        });
      }
      return Promise.resolve({ data: [] });
    });

    const { container, root } = renderPanel();
    await act(async () => {});
    await irAPestania(container, 'Usuarios');

    const fila = container.querySelector('.user-item');
    expect(fila.querySelector('.role-select')).toBeNull();
    expect(fila.querySelector('.role-badge').textContent).toBe('ADMIN');
    expect(fila.querySelector('.btn-danger')).toBeNull();
    unmount(root);
  });
});

describe('AdminPanel - subida de documentos', () => {
  test('terminar la subida con el panel desmontado no rompe', async () => {
    let resolver;
    api.post.mockImplementation(() => new Promise((r) => { resolver = r; }));

    const { container, root } = renderPanel();
    await act(async () => {});

    const input = container.querySelector('input[type="file"]');
    const archivo = new File(['x'], 'ley.pdf', { type: 'application/pdf' });
    Object.defineProperty(input, 'files', { value: [archivo] });

    act(() => {
      input.dispatchEvent(new Event('change', { bubbles: true }));
    });

    // El usuario cambia de pestaña mientras sube: el selector desaparece.
    unmount(root);
    await act(async () => {
      resolver({ data: {} });
    });
  });
});

describe('AdminPanel - alta de usuarios', () => {
  test('el panel no permite crear usuarios manualmente', async () => {
    const { container, root } = renderPanel();
    await act(async () => {});
    await irAPestania(container, 'Usuarios');

    expect(container.querySelector('.user-form')).toBeNull();
    expect(container.textContent).not.toContain('Crear usuario');
    unmount(root);
  });
});

describe('AdminPanel - solicitudes pendientes', () => {
  const pendiente = {
    id: 7, nombre: 'Ana', rol: 'EMPLEADO', activo: false, requestMessage: 'Soy del equipo de ventas',
    contacto: { email: 'ana@aura.com', telefono: '1111111111' },
  };

  function conPendiente() {
    api.get.mockImplementation((url) => {
      if (url === '/usuarios/pendientes') return Promise.resolve({ data: [pendiente] });
      return Promise.resolve({ data: [] });
    });
  }

  test('la pestaña muestra las solicitudes y las aprueba', async () => {
    conPendiente();
    api.patch.mockResolvedValue({ data: {} });
    const { container, root } = renderPanel();
    await act(async () => {});
    await irAPestania(container, 'Solicitudes');

    expect(container.textContent).toContain('ana@aura.com');
    expect(container.querySelector('.request-message').textContent).toContain('Soy del equipo de ventas');
    clickBoton(container, 'Aprobar');
    await act(async () => {});

    expect(api.patch).toHaveBeenCalledWith('/usuarios/7/aprobar');
    unmount(root);
  });

  test('rechazar una solicitud manda el pedido', async () => {
    conPendiente();
    api.patch.mockResolvedValue({ data: {} });
    const { container, root } = renderPanel();
    await act(async () => {});
    await irAPestania(container, 'Solicitudes');

    clickBoton(container, 'Rechazar');
    await act(async () => {});

    expect(api.patch).toHaveBeenCalledWith('/usuarios/7/rechazar');
    unmount(root);
  });
});

 test('separa activos, desactivados y pendientes y permite reactivar', async () => {
   let users = [empleado(), empleado({ id: 3, nombre: 'Inactivo', activo: false }), empleado({ id: 4, nombre: 'Pendiente', activo: false, estado: 'PENDIENTE' })];
   api.get.mockImplementation((url) => Promise.resolve({ data: url === '/usuarios' ? users : [] }));
   api.patch.mockImplementation(() => { users = users.map(u => u.id === 3 ? { ...u, activo: true } : u); return Promise.resolve({ data: {} }); });
   const { container, root } = renderPanel();
   await act(async () => {});
   await irAPestania(container, 'Usuarios');
   expect(container.querySelectorAll('.user-item')).toHaveLength(1);
   expect(container.querySelector('.user-item').textContent).toContain('Juan');
   await irAPestania(container, 'Desactivados');
   expect(container.querySelectorAll('.user-item')).toHaveLength(1);
   expect(container.querySelector('.user-item').textContent).toContain('Inactivo');
   clickBoton(container, 'Activar');
   await act(async () => {});
   expect(api.patch).toHaveBeenCalledWith('/usuarios/3/activar');
   expect(container.querySelectorAll('.user-item')).toHaveLength(0);
   await irAPestania(container, 'Usuarios');
   expect(container.querySelectorAll('.user-item')).toHaveLength(2);
   unmount(root);
 });
