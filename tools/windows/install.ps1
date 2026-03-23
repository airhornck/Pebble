# Pebble Windows Installer Script
# PowerShell - 执行策略需要允许运行脚本

param(
    [string]$InstallDir = "C:\Pebble",
    [string]$VaultPassword = "",
    [switch]$SkipChecks,
    [switch]$AutoStart,
    [switch]$EnableFeishu,
    [string]$FeishuAppId = "",
    [string]$FeishuAppSecret = ""
)

$ErrorActionPreference = "Stop"

# 颜色定义
function Write-Step { param($Text) Write-Host "[+] $Text" -ForegroundColor Cyan }
function Write-Success { param($Text) Write-Host "[✓] $Text" -ForegroundColor Green }
function Write-Warn { param($Text) Write-Host "[!] $Text" -ForegroundColor Yellow }
function Write-Fail { param($Text) Write-Host "[✗] $Text" -ForegroundColor Red }

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Pebble Installer for Windows" -ForegroundColor Cyan
Write-Host "  高能效·流式认知架构 AI 助手" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 检查管理员权限
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

# 检查 Python
Write-Step "检查 Python..."
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    $pythonCmd = Get-Command py -ErrorAction SilentlyContinue
}
if (-not $pythonCmd) {
    Write-Fail "Python 未安装。请先安装 Python 3.10+"
    exit 1
}
$pythonVersion = & $pythonCmd.Source --version 2>&1
Write-Success "Python: $pythonVersion"

# 检查 pip
Write-Step "检查 pip..."
& $pythonCmd.Source -m pip --version | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Fail "pip 未安装"
    exit 1
}
Write-Success "pip 已安装"

# 创建安装目录
Write-Step "创建安装目录: $InstallDir"
New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
New-Item -ItemType Directory -Force -Path "$InstallDir\configs" | Out-Null
New-Item -ItemType Directory -Force -Path "$InstallDir\skills_repo" | Out-Null
New-Item -ItemType Directory -Force -Path "$InstallDir\data" | Out-Null
New-Item -ItemType Directory -Force -Path "$InstallDir\logs" | Out-Null
Write-Success "目录创建完成"

# 复制文件
Write-Step "复制 Pebble 文件..."
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$projectRoot = Split-Path -Parent $scriptDir

Copy-Item -Path "$projectRoot\*" -Destination $InstallDir -Recurse -Force -Exclude @("__pycache__", "*.pyc", ".git")
Write-Success "文件复制完成"

# 安装依赖
Write-Step "安装 Python 依赖..."
Set-Location $InstallDir
& $pythonCmd.Source -m pip install -r requirements.txt --quiet
Write-Success "依赖安装完成"

# 配置 Vault 密码
if (-not $VaultPassword) {
    Write-Host "请设置 Vault 密码 (用于加密敏感数据):" -ForegroundColor Yellow
    $VaultPassword = Read-Host -AsSecureString
    $VaultPassword = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($VaultPassword))
}

# 创建配置文件
Write-Step "创建配置文件..."

$configContent = @"
# Pebble User Configuration
vault:
  enabled: true
  path: "$InstallDir\data\vault.db"

channels:
  feishu_enabled: $EnableFeishu
  feishu_app_id: "$FeishuAppId"
  feishu_app_secret: "$FeishuAppSecret"
  feishu_connection_mode: "websocket"

skills:
  repo_path: "$InstallDir\skills_repo"
  require_signature: false
  allow_unsigned: true

security:
  require_approval: true

model:
  default_model: "ollama"
  models:
    ollama:
      provider: "ollama"
      base_url: "http://localhost:11434"
      model_name: "llama3"
"@

Set-Content -Path "$InstallDir\configs\user_config.yaml" -Value $configContent -Encoding UTF8

# 创建启动脚本
Write-Step "创建启动脚本..."

$startScript = @"
@echo off
set PEBBLE_HOME=$InstallDir
set PEBBLE_VAULT_PASSWORD=$VaultPassword
cd /d $InstallDir
python -m src.main --server
"@

Set-Content -Path "$InstallDir\pebble.bat" -Value $startScript -Encoding ASCII

# 注册计划任务 (如果需要自动启动)
if ($AutoStart) {
    Write-Step "注册开机自启任务..."
    
    $taskName = "PebbleServer"
    $action = New-ScheduledTaskAction -Execute "cmd.exe" -Argument "/c `"$InstallDir\pebble.bat`""
    $trigger = New-ScheduledTaskTrigger -AtLogOn
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    
    Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
    Write-Success "已注册开机自启任务: $taskName"
}

Write-Host ""
Write-Host "========================================" -ForegroundColor Green
Write-Host "  安装完成!" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Green
Write-Host ""
Write-Host "启动 Pebble: $InstallDir\pebble.bat" -ForegroundColor Cyan
Write-Host "Web 界面: http://localhost:8000" -ForegroundColor Cyan
Write-Host ""
