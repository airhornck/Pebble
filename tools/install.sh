#!/bin/bash
#
# Pebble Installer for Linux/macOS
# 高能效·流式认知架构 AI 助手
#

set -e

INSTALL_DIR="${INSTALL_DIR:-$HOME/Pebble}"
SKIP_CHECKS="${SKIP_CHECKS:-false}"
AUTO_START="${AUTO_START:-false}"
ENABLE_FEISHU="${ENABLE_FEISHU:-false}"

# 颜色
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m'

print_header() {
    echo -e "\n${CYAN}========================================"
    echo -e "  Pebble Installer"
    echo -e "  高能效·流式认知架构 AI 助手"
    echo -e "========================================${NC}\n"
}

print_step() {
    echo -e "${CYAN}[+] $1${NC}"
}

print_success() {
    echo -e "${GREEN}[✓] $1${NC}"
}

print_warn() {
    echo -e "${YELLOW}[!] $1${NC}"
}

print_fail() {
    echo -e "${RED}[✗] $1${NC}"
}

# 检查系统
if [[ "$OSTYPE" == "darwin"* ]]; then
    SYSTEM="macOS"
elif [[ "$OSTYPE" == "linux-gnu"* ]]; then
    SYSTEM="Linux"
else
    print_fail "不支持的操作系统: $OSTYPE"
    exit 1
fi

print_header

# 检查 Python
print_step "检查 Python..."
if command -v python3 &> /dev/null; then
    PYTHON_CMD="python3"
elif command -v python &> /dev/null; then
    PYTHON_CMD="python"
else
    print_fail "Python 未安装"
    exit 1
fi

PYTHON_VERSION=$($PYTHON_CMD --version 2>&1)
print_success "Python: $PYTHON_VERSION"

# 检查 pip
print_step "检查 pip..."
if ! $PYTHON_CMD -m pip --version &> /dev/null; then
    print_fail "pip 未安装"
    exit 1
fi
print_success "pip 已安装"

# 检查安装目录
print_step "创建安装目录: $INSTALL_DIR"
mkdir -p "$INSTALL_DIR"/{configs,skills_repo,data,logs}
print_success "目录创建完成"

# 复制文件
print_step "复制 Pebble 文件..."
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"

rsync -av --exclude='__pycache__' --exclude='*.pyc' --exclude='.git' "$PROJECT_ROOT/" "$INSTALL_DIR/" 2>/dev/null || cp -r "$PROJECT_ROOT/"* "$INSTALL_DIR/"
print_success "文件复制完成"

# 安装依赖
print_step "安装 Python 依赖..."
cd "$INSTALL_DIR"
$PYTHON_CMD -m pip install -r requirements.txt --quiet
print_success "依赖安装完成"

# 提示设置 Vault 密码
if [[ -z "$PEBBLE_VAULT_PASSWORD" ]]; then
    echo -e "${YELLOW}请设置 Vault 密码 (用于加密敏感数据):${NC}"
    read -s -p "Vault 密码: " VAULT_PASSWORD
    echo ""
    if [[ -z "$VAULT_PASSWORD" ]]; then
        print_fail "密码不能为空"
        exit 1
    fi
else
    VAULT_PASSWORD="$PEBBLE_VAULT_PASSWORD"
fi

# 创建配置文件
print_step "创建配置文件..."

cat > "$INSTALL_DIR/configs/user_config.yaml" << EOF
# Pebble User Configuration
vault:
  enabled: true
  path: "$INSTALL_DIR/data/vault.db"

channels:
  feishu_enabled: $ENABLE_FEISHU
  feishu_app_id: "${FEISHU_APP_ID:-}"
  feishu_app_secret: "${FEISHU_APP_SECRET:-}"
  feishu_connection_mode: "websocket"

skills:
  repo_path: "$INSTALL_DIR/skills_repo"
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
EOF

print_success "配置文件创建完成"

# 创建启动脚本
print_step "创建启动脚本..."

cat > "$INSTALL_DIR/pebble.sh" << EOF
#!/bin/bash
export PEBBLE_HOME="$INSTALL_DIR"
export PEBBLE_VAULT_PASSWORD="$VAULT_PASSWORD"
cd "$INSTALL_DIR"
$PYTHON_CMD -m src.main --server
EOF

chmod +x "$INSTALL_DIR/pebble.sh"

# 注册服务 (如果需要自动启动)
if [[ "$AUTO_START" == "true" ]]; then
    print_step "注册 systemd 服务..."
    
    SERVICE_FILE="/etc/systemd/system/pebble.service"
    
    # 检查是否有 systemd
    if command -v systemctl &> /dev/null; then
        sudo tee "$SERVICE_FILE" > /dev/null << EOF
[Unit]
Description=Pebble AI Assistant
After=network.target

[Service]
Type=simple
User=$USER
WorkingDirectory=$INSTALL_DIR
Environment=PEBBLE_HOME=$INSTALL_DIR
Environment=PEBBLE_VAULT_PASSWORD=$VAULT_PASSWORD
ExecStart=$PYTHON_CMD -m src.main --server
Restart=always

[Install]
WantedBy=multi-user.target
EOF
        
        sudo systemctl daemon-reload
        sudo systemctl enable pebble
        print_success "systemd 服务已注册"
    else
        print_warn "systemd 未安装，跳过服务注册"
    fi
fi

# 检查 Ollama
if ! command -v ollama &> /dev/null; then
    print_warn "Ollama 未安装 (可选)"
    echo -e "  安装命令: ${CYAN}brew install ollama${NC} (macOS)"
    echo -e "  或访问: ${CYAN}https://ollama.ai/download${NC}"
fi

echo ""
echo -e "${GREEN}========================================"
echo -e "  安装完成!"
echo -e "========================================${NC}"
echo ""
echo -e "启动 Pebble: ${CYAN}$INSTALL_DIR/pebble.sh${NC}"
echo -e "Web 界面: ${CYAN}http://localhost:8000${NC}"
echo ""
