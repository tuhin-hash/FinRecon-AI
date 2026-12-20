<#
.SYNOPSIS
  Secure local PostgreSQL 14 (port 5434) setup script for FinRecon AI.
.DESCRIPTION
  Prompts for the PostgreSQL password locally using Read-Host -AsSecureString
  (never echoed, never hardcoded, never committed). Writes .env, creates the
  finrecon_db database if missing, applies Alembic migrations, and verifies
  all 10 tables.
#>
param(
    [string]$PgHost = "127.0.0.1",
    [int]$PgPort = 5434,
    [string]$PgUser = "postgres",
    [string]$DbName = "finrecon_db"
)

$ErrorActionPreference = "Stop"
$RepoRoot = "D:\FinRecon-AI"
Set-Location $RepoRoot

Write-Host "=== FinRecon AI Secure PostgreSQL 14 Setup ===" -ForegroundColor Cyan
Write-Host "Target: $PgUser@${PgHost}:$PgPort/$DbName"

$SecurePwd = Read-Host "Enter password for PostgreSQL user '$PgUser'" -AsSecureString
$Bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($SecurePwd)
try {
    $PlainPwd = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto($Bstr)
} finally {
    [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($Bstr)
}

$env:PGPASSWORD = $PlainPwd
$PsqlPath = "C:\Program Files\PostgreSQL\14\bin\psql.exe"

Write-Host "1. Verifying PostgreSQL connectivity..."
& $PsqlPath -h $PgHost -p $PgPort -U $PgUser -d postgres -c "SELECT version();" | Out-Null

Write-Host "2. Creating database '$DbName' if it does not exist..."
$Exists = & $PsqlPath -h $PgHost -p $PgPort -U $PgUser -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname='$DbName';"
if ($Exists -ne "1") {
    & $PsqlPath -h $PgHost -p $PgPort -U $PgUser -d postgres -c "CREATE DATABASE $DbName;"
}

Write-Host "3. Generating .env (gitignored)..."
$Bytes = New-Object byte[] 32
[System.Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($Bytes)
$SecretKey = ([System.BitConverter]::ToString($Bytes) -replace "-", "").ToLower()
$EncodedPwd = [System.Uri]::EscapeDataString($PlainPwd)
$DbUrl = "postgresql+psycopg://${PgUser}:${EncodedPwd}@${PgHost}:${PgPort}/${DbName}"

$EnvContent = @"
APP_NAME=FinRecon AI
APP_ENV=development
DEBUG=false
API_V1_PREFIX=/api/v1
SECRET_KEY=$SecretKey
ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
DATABASE_URL=$DbUrl
DATA_DIR=D:/FinRecon-AI/data
UPLOAD_DIR=D:/FinRecon-AI/data/raw
PROCESSED_DIR=D:/FinRecon-AI/data/processed
SYNTHETIC_DIR=D:/FinRecon-AI/data/synthetic
REPORT_DIR=D:/FinRecon-AI/data/reports
MODEL_DIR=D:/FinRecon-AI/data/models
MAX_UPLOAD_SIZE_MB=25
DEFAULT_AMOUNT_TOLERANCE=0.05
DEFAULT_DATE_TOLERANCE_DAYS=3
DEFAULT_FUZZY_THRESHOLD=0.78
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2:3b
OLLAMA_TIMEOUT_SECONDS=60
"@

Set-Content -Path "$RepoRoot\.env" -Value $EnvContent -Encoding UTF8

Write-Host "4. Applying Alembic migrations..."
& "$RepoRoot\.venv\Scripts\alembic.exe" upgrade head

Write-Host "5. Verifying all 10 tables..."
& $PsqlPath -h $PgHost -p $PgPort -U $PgUser -d $DbName -c "\dt"

# Clear sensitive variable from session
Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue
$PlainPwd = $null

Write-Host "=== Setup Complete! Run 'pytest' or start the backend server. ===" -ForegroundColor Green
