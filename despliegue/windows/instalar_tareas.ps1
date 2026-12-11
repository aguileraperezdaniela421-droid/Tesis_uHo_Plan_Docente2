<#
.SYNOPSIS
Registra en el Programador de tareas de Windows las tres tareas de UHo PlanDocente.

.DESCRIPTION
- "PlanDocente - Servidor": arranca el sistema al iniciar el equipo y lo reinicia si se detiene.
- "PlanDocente - Avisos": avisos de plazos y atrasos, cada día a las 7:00.
- "PlanDocente - Respaldo": copia de seguridad, cada día a las 23:30.

Ejecutar en PowerShell como administrador. Volver a ejecutarlo actualiza las tareas.
Ver docs/despliegue.md, sección "Windows".

.EXAMPLE
powershell -ExecutionPolicy Bypass -File despliegue\windows\instalar_tareas.ps1

.EXAMPLE
powershell -ExecutionPolicy Bypass -File despliegue\windows\instalar_tareas.ps1 -Desinstalar
#>
param(
    # Carpeta del proyecto (por defecto, la que contiene este script).
    [string]$Proyecto = (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)),
    [string]$HoraAvisos = '07:00',
    [string]$HoraRespaldo = '23:30',
    [switch]$Desinstalar
)

$ErrorActionPreference = 'Stop'
$Nombres = 'PlanDocente - Servidor', 'PlanDocente - Avisos', 'PlanDocente - Respaldo'

if ($Desinstalar) {
    foreach ($Nombre in $Nombres) {
        if (Get-ScheduledTask -TaskName $Nombre -ErrorAction SilentlyContinue) {
            Unregister-ScheduledTask -TaskName $Nombre -Confirm:$false
            Write-Host "Eliminada: $Nombre"
        }
    }
    return
}

$Python = Join-Path $Proyecto '.venv\Scripts\python.exe'
if (-not (Test-Path $Python)) {
    throw "No se encontró $Python. Cree primero el entorno virtual (docs/despliegue.md)."
}

# Las tareas corren como SYSTEM: no dependen de que alguien inicie sesión.
$Cuenta = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -LogonType ServiceAccount -RunLevel Highest

function Register-Tarea($Nombre, $Accion, $Disparador, $Ajustes, $Descripcion) {
    Register-ScheduledTask -TaskName $Nombre -Action $Accion -Trigger $Disparador `
        -Principal $Cuenta -Settings $Ajustes -Description $Descripcion -Force | Out-Null
    Write-Host "Registrada: $Nombre"
}

$Servidor = New-ScheduledTaskAction -Execute 'powershell.exe' -WorkingDirectory $Proyecto `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$Proyecto\despliegue\windows\iniciar_servidor.ps1`""
$SiempreActivo = New-ScheduledTaskSettingsSet -StartWhenAvailable -RestartCount 999 `
    -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-Tarea 'PlanDocente - Servidor' $Servidor (New-ScheduledTaskTrigger -AtStartup) $SiempreActivo `
    'Servidor de UHo PlanDocente (waitress en 127.0.0.1:8000).'

$Diaria = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 2)
$Avisos = New-ScheduledTaskAction -Execute $Python -Argument 'manage.py enviar_avisos' -WorkingDirectory $Proyecto
Register-Tarea 'PlanDocente - Avisos' $Avisos (New-ScheduledTaskTrigger -Daily -At $HoraAvisos) $Diaria `
    'Avisos diarios de plazos de evaluación y actividades atrasadas.'

$Respaldo = New-ScheduledTaskAction -Execute $Python -Argument 'manage.py respaldar' -WorkingDirectory $Proyecto
Register-Tarea 'PlanDocente - Respaldo' $Respaldo (New-ScheduledTaskTrigger -Daily -At $HoraRespaldo) $Diaria `
    'Copia de seguridad diaria de la base de datos y los archivos subidos.'

Write-Host ''
Write-Host 'Para arrancar el servidor ahora sin reiniciar el equipo:'
Write-Host "  Start-ScheduledTask -TaskName 'PlanDocente - Servidor'"
