# Arranca UHo PlanDocente con waitress en 127.0.0.1:8000, detrás de Caddy (HTTPS).
# Lo ejecuta la tarea "PlanDocente - Servidor" al iniciar el equipo (ver instalar_tareas.ps1).
# Los errores se guardan en el archivo indicado en LOG_ARCHIVO (.env); ver docs/despliegue.md.

$Proyecto = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$Waitress = Join-Path $Proyecto '.venv\Scripts\waitress-serve.exe'

Set-Location $Proyecto
& $Waitress `
    --listen=127.0.0.1:8000 --threads=8 `
    --trusted-proxy=127.0.0.1 `
    '--trusted-proxy-headers=x-forwarded-for x-forwarded-proto' `
    --clear-untrusted-proxy-headers `
    config.wsgi:application
exit $LASTEXITCODE
