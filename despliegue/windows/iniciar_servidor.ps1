# Arranca UHo PlanDocente con waitress en 127.0.0.1:8000, detrás de Caddy (HTTPS).
# Lo ejecuta la tarea "PlanDocente - Servidor" al iniciar el equipo (ver instalar_tareas.ps1).
# Si waitress se detiene por un error, se vuelve a arrancar a los 5 segundos: el Programador de
# tareas solo reintenta cuando la tarea no logra arrancar, no cuando el proceso termina.
# Los errores se guardan en el archivo indicado en LOG_ARCHIVO (.env); ver docs/despliegue.md.

$Proyecto = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$Waitress = Join-Path $Proyecto '.venv\Scripts\waitress-serve.exe'

Set-Location $Proyecto
while ($true) {
    & $Waitress `
        --listen=127.0.0.1:8000 --threads=8 `
        --trusted-proxy=127.0.0.1 `
        '--trusted-proxy-headers=x-forwarded-for x-forwarded-proto' `
        --clear-untrusted-proxy-headers `
        config.wsgi:application
    Start-Sleep -Seconds 5
}
