$ErrorActionPreference = 'Stop'

$envFile = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\.env'))
if (Test-Path -LiteralPath $envFile) {
    throw 'backend/.env already exists; refusing to overwrite credentials.'
}

$psql = if ($env:POSTGRES_PSQL) { $env:POSTGRES_PSQL } else { (Get-Command psql -ErrorAction SilentlyContinue)?.Source }
if (-not $psql) {
    $candidate = 'C:\Program Files\PostgreSQL\18\bin\psql.exe'
    if (Test-Path -LiteralPath $candidate) { $psql = $candidate }
}
if (-not $psql -or -not (Test-Path -LiteralPath $psql)) {
    throw 'Could not find psql.exe. Set POSTGRES_PSQL to its full path.'
}

$adminUser = Read-Host 'PostgreSQL administrator role'
if (-not $adminUser) { $adminUser = 'postgres' }
$adminSecure = Read-Host 'PostgreSQL administrator password (used only for this setup)' -AsSecureString
$adminBstr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($adminSecure)
$adminPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($adminBstr)
$envFileCreated = $false
$provisionStarted = $false
$appSecret = $null
$migrationSecret = $null
$jwtSecret = $null

try {
    $env:PGPASSWORD = $adminPassword
    $probe = & $psql -w -h 127.0.0.1 -p 5432 -U $adminUser -d postgres -tAc "SELECT CASE WHEN EXISTS (SELECT FROM pg_database WHERE datname='arabian_horse_registry') THEN 'database exists' WHEN EXISTS (SELECT FROM pg_roles WHERE rolname IN ('arabian_horse_migrator','arabian_horse_app')) THEN 'target role exists' ELSE 'clear' END"
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not authenticate to PostgreSQL. Check the selected administrator role and local server.'
    }
    if ($probe.Trim() -ne 'clear') {
        throw 'The target database or one of its roles already exists. Nothing was modified; inspect it before proceeding.'
    }

    $appSecret = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
    $migrationSecret = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))
    $jwtSecret = [Convert]::ToHexString([Security.Cryptography.RandomNumberGenerator]::GetBytes(32))

    $envText = @"
DATABASE_URL=postgresql+psycopg://arabian_horse_app:$appSecret@127.0.0.1:5432/arabian_horse_registry
MIGRATION_DATABASE_URL=postgresql+psycopg://arabian_horse_migrator:$migrationSecret@127.0.0.1:5432/arabian_horse_registry
JWT_SECRET=$jwtSecret
JWT_ISSUER=arabian-horse-api
ACCESS_TOKEN_MINUTES=15
REFRESH_TOKEN_DAYS=14
REGISTRATION_OPEN=false
FRONTEND_ORIGINS=http://127.0.0.1:5173,http://localhost:5173
STORAGE_DIR=../data/private-files
ENVIRONMENT=development
"@
    Set-Content -LiteralPath $envFile -Value $envText -Encoding utf8NoBOM -NoNewline
    $envFileCreated = $true
    $acl = Get-Acl -LiteralPath $envFile
    $acl.SetAccessRuleProtection($true, $false)
    foreach ($rule in @($acl.Access)) { [void]$acl.RemoveAccessRuleSpecific($rule) }
    $currentUser = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    $access = [Security.AccessControl.FileSystemAccessRule]::new($currentUser, 'FullControl', 'Allow')
    $acl.SetAccessRule($access)
    Set-Acl -LiteralPath $envFile -AclObject $acl

    # The generated role secrets are streamed to psql stdin. They are never written to a SQL file or command line.
    $sql = @"
CREATE ROLE arabian_horse_migrator LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD '$migrationSecret';
CREATE ROLE arabian_horse_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD '$appSecret';
CREATE DATABASE arabian_horse_registry OWNER arabian_horse_migrator ENCODING 'UTF8';
GRANT CONNECT ON DATABASE arabian_horse_registry TO arabian_horse_app;
\connect arabian_horse_registry
GRANT USAGE ON SCHEMA public TO arabian_horse_app;
ALTER DEFAULT PRIVILEGES FOR ROLE arabian_horse_migrator IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO arabian_horse_app;
ALTER DEFAULT PRIVILEGES FOR ROLE arabian_horse_migrator IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO arabian_horse_app;
"@
    $provisionStarted = $true
    $sql | & $psql -w -h 127.0.0.1 -p 5432 -U $adminUser -d postgres -v ON_ERROR_STOP=1
    if ($LASTEXITCODE -ne 0) {
        throw 'PostgreSQL provisioning did not finish. backend/.env was retained because some objects may have been created; inspect PostgreSQL before any retry.'
    }

    'PostgreSQL database and separated least-privilege roles were created. Generated secrets are in the restricted, ignored backend/.env; the administrator password was not saved.'
}
catch {
    if ($envFileCreated -and -not $provisionStarted) {
        Remove-Item -LiteralPath $envFile -Force -ErrorAction SilentlyContinue
    }
    throw
}
finally {
    Remove-Item Env:PGPASSWORD -ErrorAction SilentlyContinue
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($adminBstr)
    $adminPassword = $null
    $appSecret = $null
    $migrationSecret = $null
    $jwtSecret = $null
}
