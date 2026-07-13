$ErrorActionPreference = "Stop"

Write-Host "This creates/updates the hcp_crm database and hcp_user MySQL user."
Write-Host "Enter your MySQL root/admin password when prompted by mysql."

if (-not (Get-Command mysql -ErrorAction SilentlyContinue)) {
    Write-Error "mysql command was not found. Install MySQL Server or add MySQL bin directory to PATH."
}

$scriptPath = Join-Path $PSScriptRoot "sql\init_mysql.sql"
cmd /c "mysql -u root -p < `"$scriptPath`""

Write-Host "MySQL setup complete. Use DATABASE_URL=mysql+pymysql://hcp_user:hcp_password@localhost:3306/hcp_crm"

