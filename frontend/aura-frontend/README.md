# AURA frontend

React 18, Vite, React Router 6 y Axios. Pruebas con Jest independiente.

## Desarrollo

Usar Node 24 LTS (o Node 22.12+). Desde esta carpeta:

```sh
npm ci
npm start
npm test -- --runInBand
npm run build
npm run preview
```

Abrir http://localhost:3000. El puerto es estricto: si esta ocupado, detener el servidor anterior antes de arrancar. El backend debe estar disponible por separado.

## Configuracion y despliegue

Se conservan REACT_APP_API_URL y REACT_APP_GOOGLE_CLIENT_ID en .env.local o en el entorno. Vite solo incorpora esas dos variables publicas mediante vite.config.mjs. No colocar secretos del backend en el frontend. Reiniciar desarrollo o reconstruir produccion al cambiarlas.

REACT_APP_API_URL debe ser accesible desde el navegador: localmente http://localhost:8080, en produccion la URL HTTPS publica. El nombre interno de Docker backend no es una URL para el navegador.

La entrada HTML ahora es index.html en la raiz y el punto de entrada es src/index.jsx. La salida sigue siendo build/. Docker usa Node 24 y nginx. En Vercel seleccionar Vite, npm run build y directorio de salida build. Las rutas /login, /admin y /chat requieren fallback a index.html en el alojamiento; nginx.conf ya lo incluye.

El acceso habitual es Google con solicitud y aprobacion administrativa. El superadministrador usa las credenciales iniciales configuradas en el backend. El panel contiene Documentos, Usuarios activos, Desactivados y Solicitudes; no tiene alta manual.

## Migracion desde CRA

react-scripts fue retirado. Jest y Babel mantienen las pruebas existentes. Los comandos start y build, las URLs, las variables publicas y la salida build se conservan para minimizar cambios de despliegue. Vite usa su objetivo de navegadores moderno predeterminado; no interpreta la antigua configuracion Browserslist de CRA.

Para revertir la migracion, restaurar sus archivos y package-lock.json desde la revision previa y ejecutar npm ci. No revertir los cambios independientes del panel. La migracion no cambia bases ni contratos del backend.
