<#
.SYNOPSIS
  Secure local PostgreSQL 14 (port 5434) setup script for FinRecon AI.
.DESCRIPTION
  Prompts for the PostgreSQL password locally using Read-Host -AsSecureString
  (never echoed, never hardcoded, never committed). Creates finrecon_db only if
  it does not already exist, preserves all other databases, writes .env (UTF-8
  without BOM, gitignored), applies Alembic migrations, verifies all 10 tables
  and the Alembic version, and runs the PostgreSQL integration verification.
#>
param(
    [string]$PgHost = "127.0.0.1",
    [int]$PgPort = 5434,
    [string]$PgUser = "postgres",
    [string]$DbName = "finrecon_db",
    [string]$PsqlPath = "C:\Program Files\PostgreSQL\14\bin\psql.exe"
)

$ErrorActionPreference = "Stop"
$RepoRoot = "D:\FinRecon-AI"
Set-Location $RepoRoot

function Invoke-Native {
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [Parameter(Mandatory = $true)][string[]]$Arguments,
        [Parameter(Mandatory = $true)][string]$StepName
    )
    $Output = & $FilePath @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Step failed ($StepName): '$FilePath' exited with code $LASTEXITCODE."
    }
    return $Output
}

if (-not (Test-Path $PsqlPath)) {
    throw "psql.exe not found at '$PsqlPath'. Pass -PsqlPath to override."
}

$AlembicExe = Join-Path $RepoRoot ".venv\Scripts\alembic.exe"
$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $AlembicExe)) { throw "alembic.exe not found at '$AlembicExe'." }
if (-not (Test-Path $PythonExe)) { throw "python.exe not found at '$PythonExe'." }

Write-Host "=== FinRecon AI Secure PostgreSQL 14 Setup ===" -ForegroundColor Cyan
Write-Host "Target: $PgUser@${PgHost}:$PgPort/$DbName"
Write-Host "Existing databases (e.g., ScaleFlow) will NOT be modified or deleted." -ForegroundColor Yellow

$SecurePwd = Read-Host "Enter password for PostgreSQL user '$PgUser'" -AsSecureString
$Bstr = [IntPtr]::Zero
$PlainPwd = $null
$HadPgPassword = Test-Path Env:PGPASSWORD
$PrevPgPassword = $env:PGPASSWORD

try {
    $Bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($SecurePwd)
    $PlainPwd = [System.Runtime.InteropServices.Marshal]::PtrToStringBSTR($Bstr)
    if ([string]::IsNullOrEmpty($PlainPwd)) {
        throw "Password cannot be empty."
    }

    # Scope PGPASSWORD strictly to PostgreSQL connectivity & DB creation commands
    $env:PGPASSWORD = $PlainPwd

    Write-Host "1. Verifying PostgreSQL connectivity..."
    Invoke-Native -FilePath $PsqlPath -Arguments @(
        "-h", $PgHost, "-p", "$PgPort", "-U", $PgUser, "-d", "postgres",
        "-v", "ON_ERROR_STOP=1", "-tAc", "SELECT 1;"
    ) -StepName "Connectivity check" | Out-Null
    Write-Host "   Connected to PostgreSQL at ${PgHost}:${PgPort}." -ForegroundColor Green

    Write-Host "2. Ensuring database '$DbName' exists (without modifying other databases)..."
    $ExistsRaw = Invoke-Native -FilePath $PsqlPath -Arguments @(
        "-h", $PgHost, "-p", "$PgPort", "-U", $PgUser, "-d", "postgres",
        "-v", "ON_ERROR_STOP=1", "-tAc", "SELECT 1 FROM pg_database WHERE datname='$DbName';"
    ) -StepName "Check database existence"
    $Exists = ("$ExistsRaw").Trim()

    if ($Exists -ne "1") {
        Write-Host "   Creating '$DbName'..."
        Invoke-Native -FilePath $PsqlPath -Arguments @(
            "-h", $PgHost, "-p", "$PgPort", "-U", $PgUser, "-d", "postgres",
            "-v", "ON_ERROR_STOP=1", "-c", "CREATE DATABASE $DbName;"
        ) -StepName "Create database $DbName" | Out-Null
        Write-Host "   Database '$DbName' created." -ForegroundColor Green
    } else {
        Write-Host "   Database '$DbName' already exists; preserving it." -ForegroundColor Yellow
    }

    Write-Host "3. Generating .env (UTF-8 without BOM, gitignored)..."
    $Bytes = New-Object byte[] 32
    $Rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $Rng.GetBytes($Bytes)
    } finally {
        $Rng.Dispose()
    }
    $SecretKey = ([System.BitConverter]::ToString($Bytes) -replace "-", "").ToLower()
    $EncodedPwd = [System.Uri]::EscapeDataString($PlainPwd)
    $DbUrl = "postgresql+psycopg://${PgUser}:${EncodedPwd}@${PgHost}:${PgPort}/${DbName}"

    $EnvContent = @(
        "APP_NAME=FinRecon AI",
        "APP_ENV=development",
        "DEBUG=false",
        "API_V1_PREFIX=/api/v1",
        "SECRET_KEY=$SecretKey",
        "ALGORITHM=HS256",
        "ACCESS_TOKEN_EXPIRE_MINUTES=60",
        "CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174",
        "DATABASE_URL=$DbUrl",
        "DATA_DIR=D:/FinRecon-AI/data",
        "UPLOAD_DIR=D:/FinRecon-AI/data/raw",
        "PROCESSED_DIR=D:/FinRecon-AI/data/processed",
        "SYNTHETIC_DIR=D:/FinRecon-AI/data/synthetic",
        "REPORT_DIR=D:/FinRecon-AI/data/reports",
        "MODEL_DIR=D:/FinRecon-AI/data/models",
        "MAX_UPLOAD_SIZE_MB=25",
        "DEFAULT_AMOUNT_TOLERANCE=0.05",
        "DEFAULT_DATE_TOLERANCE_DAYS=3",
        "DEFAULT_FUZZY_THRESHOLD=0.78",
        "OLLAMA_BASE_URL=http://localhost:11434",
        "OLLAMA_MODEL=llama3.2:3b",
        "OLLAMA_TIMEOUT_SECONDS=60"
    ) -join "`n"
    $EnvContent += "`n"

    $Utf8NoBom = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText((Join-Path $RepoRoot ".env"), $EnvContent, $Utf8NoBom)
    Write-Host "   .env written (credentials never printed)." -ForegroundColor Green

    # Clear PGPASSWORD before running non-psql tools (Alembic reads .env DATABASE_URL)
    Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue

    Write-Host "4. Applying Alembic migrations..."
    Invoke-Native -FilePath $AlembicExe -Arguments @("upgrade", "head") -StepName "Alembic upgrade head" | ForEach-Object { Write-Host "   $_" }

    Write-Host "5. Verifying PostgreSQL tables, Alembic version, SQLAlchemy & API health..."
    Invoke-Native -FilePath $PythonExe -Arguments @((Join-Path $RepoRoot "scripts\verify_postgres.py")) -StepName "PostgreSQL integration check" | ForEach-Object { Write-Host "   $_" }

    Write-Host "=== PostgreSQL 14 Setup & Verification Complete! ===" -ForegroundColor Green
}
finally {
    if ($Bstr -ne [IntPtr]::Zero) {
        [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Bstr)
    }
    if ($HadPgPassword) {
        $env:PGPASSWORD = $PrevPgPassword
    } else {
        Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue
    }
    $PlainPwd = $null
    $EncodedPwd = $null
    $DbUrl = $null
    $PrevPgPassword = $null
    if ($null -ne $SecurePwd) {
        $SecurePwd.Dispose()
    }
}
