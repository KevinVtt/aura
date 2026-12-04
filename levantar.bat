@echo off
REM Levanta FastAPI, Spring Boot y Vite, uno por ventana.
REM Las claves salen de .env (que esta gitignoreado): aca no hay secretos.
setlocal
cd /d "%~dp0"

REM Comprobar el frontend antes de abrir los otros servicios.
where node >nul 2>&1
if errorlevel 1 (
  echo   Falta Node.js. Instala Node 24 LTS y vuelve a abrir esta consola.
  pause
  exit /b 1
)
node -e "const [major, minor] = process.versions.node.split('.').map(Number); process.exit((major === 22 && minor >= 12) || major >= 24 ? 0 : 1)"
if errorlevel 1 (
  echo   Vite requiere Node 22.12+ de la rama 22, o Node 24 o superior.
  echo   Version instalada:
  node --version
  pause
  exit /b 1
)
where npm >nul 2>&1
if errorlevel 1 (
  echo   Falta npm en PATH. Revisa la instalacion de Node.js.
  pause
  exit /b 1
)
if not exist "frontend\aura-frontend\node_modules\vite\bin\vite.js" (
  echo   Faltan las dependencias del frontend.
  echo   Ejecuta npm ci desde frontend\aura-frontend y vuelve a iniciar.
  pause
  exit /b 1
)

if not exist ".env" (
  echo.
  echo   FALTA el archivo .env en la raiz de deploy.
  echo   Copia .env.example a .env y completa las claves.
  echo.
  pause
  exit /b 1
)

REM Cada linea del .env pasa a ser variable de entorno de esta consola,
REM y las ventanas que se abren abajo las heredan. eol=# salta comentarios.
for /f "usebackq eol=# tokens=1,* delims==" %%a in (".env") do set "%%a=%%b"

if not defined DB_PASS (
  echo   .env no define DB_PASS.
  pause
  exit /b 1
)
if not defined JWT_SECRET (
  echo   .env no define JWT_SECRET: el backend no arranca sin eso.
  pause
  exit /b 1
)

echo Levantando IA (8000)...
start "AURA IA :8000" /D "%~dp0aura_chatbot" cmd /k "py -3 -m uvicorn main:app --host 127.0.0.1 --port 8000"

echo Levantando Backend (8080)...
start "AURA Backend :8080" /D "%~dp0backend\project-aura" cmd /k "mvnw.cmd spring-boot:run"

echo Levantando Frontend con Vite (3000)...
start "AURA Frontend Vite :3000" /D "%~dp0frontend\aura-frontend" cmd /k "npm start"

echo.
echo   Listo: se abrieron 3 ventanas.
echo   Espera a que Spring Boot y Vite indiquen que estan disponibles.
echo   Abre http://localhost:3000 e ingresa con Google o Acceso administrador.
echo   Si el puerto 3000 esta ocupado, detene el frontend anterior y reintenta.
echo.
echo   PostgreSQL y Ollama (11434) deben estar corriendo por separado.
echo.
