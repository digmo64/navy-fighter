<#
.SYNOPSIS
    Inicia Navy Fighter (Flask en el puerto 5000) y expone la partida mediante un túnel persistente de Microsoft Dev Tunnels.
#>

param(
    [int]$Port = 5000,
    [string]$TunnelId = "navy-fighter-app",
    [switch]$Private
)

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

Write-Host ""
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "    NAVY FIGHTER · LAUNCHER PERSISTENTE CON DEV TUNNELS   " -ForegroundColor Yellow
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host ""

# 1. Verificar Python
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    $pythonCmd = Get-Command py -ErrorAction SilentlyContinue
}
if (-not $pythonCmd) {
    Write-Host "[ERROR] No se encontró Python en el PATH." -ForegroundColor Red
    exit 1
}

$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    $venvPython = Join-Path $PSScriptRoot "venv\Scripts\python.exe"
}
$pyExe = if (Test-Path $venvPython) { $venvPython } else { $pythonCmd.Source }

# 2. Verificar Dev Tunnels CLI
$devtunnelCmd = Get-Command devtunnel -ErrorAction SilentlyContinue
if (-not $devtunnelCmd) {
    Write-Host "[AVISO] No se encontró el CLI 'devtunnel' instalado." -ForegroundColor Yellow
    Write-Host ""
    Write-Host "Opciones para conectar con Dev Tunnels:" -ForegroundColor White
    Write-Host "  1) Instalar Dev Tunnels CLI en Windows (no requiere abrir VS Code):" -ForegroundColor Green
    Write-Host "     winget install Microsoft.devtunnel" -ForegroundColor Gray
    Write-Host "     (Reinicia la terminal y ejecuta una sola vez: devtunnel user login)" -ForegroundColor Gray
    Write-Host ""
    Write-Host "  2) O usar VS Code (pestaña Puertos / Ports -> reenviar puerto $Port -> Visibilidad Public)." -ForegroundColor Green
    Write-Host ""
    $seguirLocal = Read-Host "¿Deseas iniciar el servidor Flask localmente ahora de todas formas? (S/N)"
    if ($seguirLocal -match "^[sS]") {
        $env:PORT = "$Port"
        & $pyExe main.py
    }
    exit 0
}

# 3. Verificar sesión de devtunnel
Write-Host "[1/4] Verificando sesión de Microsoft Dev Tunnels..." -ForegroundColor Cyan
$userOutput = & devtunnel user show 2>&1
if ($LASTEXITCODE -ne 0 -or ($userOutput -join " ") -match "Not logged in") {
    Write-Host "[INFO] Debes iniciar sesión en Dev Tunnels (GitHub o Microsoft)..." -ForegroundColor Yellow
    & devtunnel user login
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] No se completó el inicio de sesión en Dev Tunnels." -ForegroundColor Red
        exit 1
    }
}

# 4. Crear o reutilizar túnel persistente (mantiene la misma URL fija)
Write-Host "[2/4] Preparando túnel persistente '$TunnelId'..." -ForegroundColor Cyan
$usarPersistente = $true
$showOut = & devtunnel show $TunnelId 2>&1
if ($LASTEXITCODE -ne 0) {
    $createArgs = @("create", $TunnelId)
    if (-not $Private) { $createArgs += "--allow-anonymous" }
    & devtunnel @createArgs 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[AVISO] No se pudo crear el túnel nombrado '$TunnelId'. Se usará un túnel temporal." -ForegroundColor Yellow
        $usarPersistente = $false
    } else {
        & devtunnel port create $TunnelId -p $Port --protocol http 2>&1 | Out-Null
    }
} else {
    # Asegurar que el puerto y el acceso anónimo estén configurados
    & devtunnel port create $TunnelId -p $Port --protocol http 2>&1 | Out-Null
    if (-not $Private) {
        & devtunnel access create $TunnelId --anonymous 2>&1 | Out-Null
    }
}

# 5. Iniciar Flask en segundo plano
Write-Host "[3/4] Iniciando servidor Flask de Navy Fighter en el puerto $Port..." -ForegroundColor Cyan
$env:PORT = "$Port"
$flaskProc = Start-Process -FilePath $pyExe -ArgumentList "main.py" -WorkingDirectory $PSScriptRoot -PassThru -NoNewWindow

Start-Sleep -Seconds 2
if ($flaskProc.HasExited) {
    Write-Host "[ERROR] El servidor Flask se detuvo inesperadamente. Revisa las dependencias (pip install -r requirements.txt)." -ForegroundColor Red
    exit 1
}

# 6. Abrir el túnel
try {
    Write-Host "[4/4] Abriendo Dev Tunnel en el puerto $Port..." -ForegroundColor Green
    Write-Host "      Comparte la URL 'https://...devtunnels.ms' con tus amigos." -ForegroundColor Yellow
    Write-Host "      Presiona Ctrl+C para detener el túnel y el servidor." -ForegroundColor DarkGray
    Write-Host ""

    if ($usarPersistente) {
        & devtunnel host $TunnelId
    } elseif ($Private) {
        & devtunnel host -p $Port
    } else {
        & devtunnel host -p $Port --allow-anonymous
    }
} finally {
    if ($flaskProc -and -not $flaskProc.HasExited) {
        Write-Host ""
        Write-Host "Deteniendo servidor Flask (PID $($flaskProc.Id))..." -ForegroundColor Yellow
        Stop-Process -Id $flaskProc.Id -Force -ErrorAction SilentlyContinue
    }
}
