"""
Pebble Installer - 产品级安装向导

功能：
1. 环境检查 (Python 版本、依赖)
2. 配置向导 (交互式)
3. 多平台安装 (Windows/macOS/Linux)
4. 服务注册 (开机自启)
"""
from __future__ import annotations

import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

PEBBLE_VERSION = "0.1.0"


@dataclass
class InstallConfig:
    """安装配置"""
    install_dir: Path = field(default_factory=lambda: Path("C:/Pebble"))
    data_dir: Path = field(default_factory=lambda: Path("C:/Pebble/data"))
    log_dir: Path = field(default_factory=lambda: Path("C:/Pebble/logs"))
    
    # 账户
    vault_password: str = ""
    
    # 飞书
    feishu_enabled: bool = False
    feishu_app_id: str = ""
    feishu_app_secret: str = ""
    feishu_connection_mode: str = "websocket"
    
    # 模型
    default_model: str = "ollama"
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "llama3"
    openai_api_key: str = ""
    kimi_api_key: str = ""
    
    # 服务
    auto_start: bool = False
    run_as_service: bool = False
    
    # 安全
    require_approval: bool = True
    allow_unsigned_skills: bool = True


class Colors:
    """终端颜色"""
    RESET = "\033[0m"
    BOLD = "\033[1m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    RED = "\033[91m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"


def print_header(text: str) -> None:
    print(f"\n{Colors.CYAN}{Colors.BOLD}{'='*60}")
    print(f"  {text}")
    print(f"{'='*60}{Colors.RESET}\n")


def print_step(step: int, total: int, text: str) -> None:
    print(f"{Colors.BLUE}[{step}/{total}]{Colors.RESET} {text}")


def print_success(text: str) -> None:
    print(f"{Colors.GREEN}✓ {text}{Colors.RESET}")


def print_warning(text: str) -> None:
    print(f"{Colors.YELLOW}⚠ {text}{Colors.RESET}")


def print_error(text: str) -> None:
    print(f"{Colors.RED}✗ {text}{Colors.RESET}")


def prompt(text: str, default: str = "") -> str:
    """交互式输入"""
    if default:
        prompt_text = f"{text} [{default}]: "
    else:
        prompt_text = f"{text}: "
    
    value = input(f"{Colors.CYAN}{prompt_text}{Colors.RESET}").strip()
    return value or default


def prompt_password(text: str) -> str:
    """密码输入 (带确认)"""
    while True:
        p1 = getpass(f"{Colors.CYAN}{text}: {Colors.RESET}")
        if not p1:
            print_error("密码不能为空")
            continue
        p2 = getpass(f"{Colors.CYAN}确认密码: {Colors.RESET}")
        if p1 == p2:
            return p1
        print_error("密码不匹配，请重试")


def prompt_bool(text: str, default: bool = False) -> bool:
    """布尔值输入"""
    default_str = "Y/n" if default else "y/N"
    while True:
        value = input(f"{Colors.CYAN}{text} [{default_str}]: {Colors.RESET}").strip().lower()
        if not value:
            return default
        if value in ("y", "yes", "是"):
            return True
        if value in ("n", "no", "否"):
            return False


def getpass(prompt: str) -> str:
    """跨平台密码输入"""
    if platform.system() == "Windows":
        import msvcrt
        import os
        
        print(prompt, end="", flush=True)
        password = ""
        while True:
            ch = msvcrt.getch()
            if ch == b'\r':
                print()
                break
            elif ch == b'\x08':
                if password:
                    password = password[:-1]
                    print('\b \b', end='', flush=True)
            else:
                password += ch.decode('utf-8')
                print('*', end='', flush=True)
        return password
    else:
        import getpass
        return getpass.getpass(prompt)


class EnvironmentChecker:
    """环境检查器"""
    
    @staticmethod
    def check_python() -> bool:
        """检查 Python 版本"""
        version = sys.version_info
        if version.major < 3 or (version.major == 3 and version.minor < 10):
            print_error(f"Python 3.10+ required, found {version.major}.{version.minor}")
            return False
        print_success(f"Python {version.major}.{version.minor}.{version.micro}")
        return True
    
    @staticmethod
    def check_pip() -> bool:
        """检查 pip"""
        try:
            result = subprocess.run(
                [sys.executable, "-m", "pip", "--version"],
                capture_output=True,
                text=True
            )
            if result.returncode == 0:
                print_success(f"pip {result.stdout.split()[1]}")
                return True
        except Exception:
            pass
        print_error("pip not found")
        return False
    
    @staticmethod
    def check_ollama() -> bool:
        """检查 Ollama"""
        try:
            result = subprocess.run(
                ["ollama", "--version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                version = result.stdout.strip()
                print_success(f"Ollama {version}")
                return True
        except Exception:
            pass
        print_warning("Ollama not installed (可选)")
        return False
    
    @staticmethod
    def check_git() -> bool:
        """检查 Git"""
        try:
            result = subprocess.run(
                ["git", "--version"],
                capture_output=True,
                text=True,
                timeout=5
            )
            if result.returncode == 0:
                print_success(result.stdout.strip())
                return True
        except Exception:
            pass
        print_warning("Git not found (可选)")
        return False
    
    @staticmethod
    def check_port(port: int) -> bool:
        """检查端口是否可用"""
        import socket
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.bind(('127.0.0.1', port))
            sock.close()
            print_success(f"Port {port} available")
            return True
        except OSError:
            print_warning(f"Port {port} in use")
            return False
    
    @classmethod
    def run_all_checks(cls) -> bool:
        """运行所有检查"""
        print_header("环境检查")
        
        checks = [
            ("Python", cls.check_python),
            ("pip", cls.check_pip),
            ("Ollama (可选)", cls.check_ollama),
            ("Git (可选)", cls.check_git),
        ]
        
        all_passed = True
        for name, check_fn in checks:
            print(f"检查 {name}...", end=" ")
            if not check_fn():
                all_passed = False
        
        return all_passed


class ConfigWizard:
    """配置向导"""
    
    def __init__(self, config: InstallConfig):
        self.config = config
    
    def run(self) -> InstallConfig:
        """运行配置向导"""
        print_header("Pebble 配置向导")
        
        print("让我们一步步配置 Pebble...\n")
        
        self._config_install_location()
        self._config_vault()
        self._config_feishu()
        self._config_model()
        self._config_service()
        
        return self.config
    
    def _config_install_location(self) -> None:
        """配置安装位置"""
        print("\n--- 安装位置 ---")
        default_dir = str(Path.home() / "Pebble")
        install_dir = prompt("安装目录", default_dir)
        self.config.install_dir = Path(install_dir).expanduser().resolve()
        
        self.config.data_dir = self.config.install_dir / "data"
        self.config.log_dir = self.config.install_dir / "logs"
    
    def _config_vault(self) -> None:
        """配置加密金库"""
        print("\n--- 安全设置 ---")
        print("Vault 密码用于加密存储敏感数据 (API Keys、飞书凭证等)")
        self.config.vault_password = prompt_password("设置 Vault 密码")
    
    def _config_feishu(self) -> None:
        """配置飞书"""
        print("\n--- 飞书配置 (可选) ---")
        
        self.config.feishu_enabled = prompt_bool("是否启用飞书?")
        
        if self.config.feishu_enabled:
            self.config.feishu_app_id = prompt("飞书 App ID", "cli_")
            self.config.feishu_app_secret = prompt("飞书 App Secret")
            
            mode = prompt("连接模式 (websocket/webhook)", "websocket")
            self.config.feishu_connection_mode = mode.lower()
    
    def _config_model(self) -> None:
        """配置 AI 模型"""
        print("\n--- AI 模型配置 ---")
        
        print("可用的模型供应商:")
        print("  1. Ollama (本地) - 免费，需要安装 ollama")
        print("  2. OpenAI - 需要 API Key")
        print("  3. Kimi - 需要 API Key")
        
        choice = prompt("选择默认模型 [1]", "1")
        
        if choice == "1":
            self.config.default_model = "ollama"
            self.config.ollama_url = prompt("Ollama URL", "http://localhost:11434")
            self.config.ollama_model = prompt("模型名称", "llama3")
        elif choice == "2":
            self.config.default_model = "openai"
            self.config.openai_api_key = prompt("OpenAI API Key")
        elif choice == "3":
            self.config.default_model = "kimi"
            self.config.kimi_api_key = prompt("Kimi API Key")
    
    def _config_service(self) -> None:
        """配置服务"""
        print("\n--- 服务设置 ---")
        
        self.config.auto_start = prompt_bool("开机自动启动?")
        
        if self.config.auto_start and platform.system() == "Windows":
            self.config.run_as_service = prompt_bool("作为 Windows 服务运行?")


class Installer:
    """安装器"""
    
    def __init__(self, config: InstallConfig):
        self.config = config
    
    def install(self) -> bool:
        """执行安装"""
        print_header("开始安装")
        
        steps = [
            ("创建目录结构", self._create_directories),
            ("安装 Python 依赖", self._install_dependencies),
            ("创建配置文件", self._create_config_files),
            ("设置权限", self._set_permissions),
            ("创建启动脚本", self._create_launch_scripts),
            ("注册服务", self._register_service),
        ]
        
        for i, (name, fn) in enumerate(steps, 1):
            print_step(i, len(steps), name)
            try:
                fn()
                print_success(f"{name} 完成")
            except Exception as e:
                print_error(f"{name} 失败: {e}")
                return False
        
        print_header("安装完成!")
        self._print_next_steps()
        
        return True
    
    def _create_directories(self) -> None:
        """创建目录结构"""
        dirs = [
            self.config.install_dir,
            self.config.data_dir,
            self.config.log_dir,
            self.config.install_dir / "configs",
            self.config.install_dir / "skills_repo",
            self.config.install_dir / "logs",
        ]
        
        for d in dirs:
            d.mkdir(parents=True, exist_ok=True)
    
    def _install_dependencies(self) -> None:
        """安装 Python 依赖"""
        print("安装依赖...")
        
        req_file = Path(__file__).parent.parent / "requirements.txt"
        if req_file.exists():
            subprocess.run(
                [sys.executable, "-m", "pip", "install", "-r", str(req_file)],
                check=True
            )
            print_success("依赖安装完成")
        else:
            print_warning("requirements.txt not found")
    
    def _create_config_files(self) -> None:
        """创建配置文件"""
        configs_dir = self.config.install_dir / "configs"
        
        # 用户配置
        user_config = {
            "vault": {
                "enabled": True,
                "path": str(self.config.data_dir / "vault.db")
            },
            "channels": {
                "feishu_enabled": self.config.feishu_enabled,
                "feishu_app_id": self.config.feishu_app_id,
                "feishu_app_secret": self.config.feishu_app_secret,
                "feishu_connection_mode": self.config.feishu_connection_mode,
            },
            "skills": {
                "repo_path": str(self.config.install_dir / "skills_repo"),
                "require_signature": not self.config.allow_unsigned_skills,
            },
            "security": {
                "require_approval": self.config.require_approval,
            }
        }
        
        with open(configs_dir / "user_config.yaml", "w", encoding="utf-8") as f:
            import yaml
            yaml.dump(user_config, f, allow_unicode=True, default_flow_style=False)
        
        # 模型配置
        model_config = {
            "default_model": self.config.default_model,
            "models": {}
        }
        
        if self.config.default_model == "ollama":
            model_config["models"]["ollama"] = {
                "provider": "ollama",
                "base_url": self.config.ollama_url,
                "model_name": self.config.ollama_model,
            }
        elif self.config.default_model == "openai":
            model_config["models"]["openai"] = {
                "provider": "openai",
                "api_key": self.config.openai_api_key,
                "model_name": "gpt-4o",
            }
        elif self.config.default_model == "kimi":
            model_config["models"]["kimi"] = {
                "provider": "kimi",
                "api_key": self.config.kimi_api_key,
                "base_url": "https://api.moonshot.cn/v1",
                "model_name": "kimi-k2.5",
            }
        
        with open(configs_dir / "model_config.yaml", "w", encoding="utf-8") as f:
            import yaml
            yaml.dump(model_config, f, allow_unicode=True, default_flow_style=False)
        
        print_success("配置文件创建完成")
    
    def _set_permissions(self) -> None:
        """设置权限"""
        # 在 Windows 上设置只读属性保护配置文件
        # 在生产环境中应该设置更严格的权限
        pass
    
    def _create_launch_scripts(self) -> None:
        """创建启动脚本"""
        
        # Windows 启动脚本
        if platform.system() == "Windows":
            launch_bat = self.config.install_dir / "pebble.bat"
            launch_bat.write_text(
                f"""@echo off
set PEBBLE_HOME={self.config.install_dir}
set PEBBLE_VAULT_PASSWORD={self.config.vault_password}
cd /d {self.config.install_dir}
python -m src.main --server
""",
                encoding="utf-8"
            )
        
        # 启动脚本 (跨平台)
        launch_sh = self.config.install_dir / "start.sh"
        launch_sh.write_text(
            f"""#!/bin/bash
export PEBBLE_HOME="{self.config.install_dir}"
export PEBBLE_VAULT_PASSWORD="{self.config.vault_password}"
cd "{self.config.install_dir}"
python -m src.main --server
""",
            encoding="utf-8"
        )
    
    def _register_service(self) -> None:
        """注册服务"""
        if not self.config.auto_start:
            return
        
        if platform.system() == "Windows":
            self._register_windows_service()
        else:
            self._register_systemd_service()
    
    def _register_windows_service(self) -> None:
        """注册 Windows 服务"""
        try:
            # 使用 schtasks 创建计划任务
            task_name = "PebbleServer"
            
            cmd = [
                "schtasks",
                "/create",
                "/tn", task_name,
                "/tr", f'"{self.config.install_dir / "pebble.bat"}"',
                "/sc", "onlogon",
                "/rl", "limited",
                "/f"
            ]
            
            subprocess.run(cmd, check=True, capture_output=True)
            print_success("Windows 计划任务已注册")
        except Exception as e:
            print_warning(f"注册服务失败: {e}")
    
    def _register_systemd_service(self) -> None:
        """注册 systemd 服务"""
        service_content = f"""[Unit]
Description=Pebble AI Assistant
After=network.target

[Service]
Type=simple
User={os.environ.get('USER', 'root')}
WorkingDirectory={self.config.install_dir}
Environment=PEBBLE_HOME={self.config.install_dir}
Environment=PEBBLE_VAULT_PASSWORD={self.config.vault_password}
ExecStart={sys.executable} -m src.main --server
Restart=always

[Install]
WantedBy=multi-user.target
"""
        
        service_file = Path("/etc/systemd/system/pebble.service")
        try:
            service_file.write_text(service_content)
            subprocess.run(["systemctl", "daemon-reload"], check=True)
            subprocess.run(["systemctl", "enable", "pebble"], check=True)
            print_success("systemd 服务已注册")
        except Exception as e:
            print_warning(f"注册服务失败: {e}")
    
    def _print_next_steps(self) -> None:
        """打印下一步"""
        print("\n" + "="*60)
        print("下一步:")
        print("="*60)
        
        if not EnvironmentChecker.check_ollama():
            print("\n1. 安装 Ollama (可选):")
            print("   macOS: brew install ollama")
            print("   Windows: https://ollama.ai/download")
        
        print(f"\n2. 启动 Pebble:")
        print(f"   {self.config.install_dir / 'pebble.bat'}")
        
        print("\n3. 访问 Web 界面:")
        print("   http://localhost:8000")
        
        print("\n" + "="*60)


def main():
    """主入口"""
    parser = argparse.ArgumentParser(description="Pebble Installer")
    parser.add_argument("--non-interactive", "-y", action="store_true",
                        help="非交互模式，使用默认配置")
    parser.add_argument("--install-dir", "-d", default="C:/Pebble",
                        help="安装目录")
    parser.add_argument("--skip-checks", action="store_true",
                        help="跳过环境检查")
    
    args = parser.parse_args()
    
    print(f"\n{Colors.CYAN}{Colors.BOLD}")
    print("="*60)
    print("  Pebble Installer v" + PEBBLE_VERSION)
    print("  高能效·流式认知架构 AI 助手")
    print("="*60)
    print(Colors.RESET)
    
    # 环境检查
    if not args.skip_checks:
        if not EnvironmentChecker.run_all_checks():
            print_error("环境检查未通过，继续安装可能失败")
            if not prompt_bool("继续?"):
                return 1
    
    # 配置
    config = InstallConfig()
    config.install_dir = Path(args.install_dir).expanduser().resolve()
    config.data_dir = config.install_dir / "data"
    config.log_dir = config.install_dir / "logs"
    
    if not args.non_interactive:
        wizard = ConfigWizard(config)
        config = wizard.run()
    
    # 安装
    installer = Installer(config)
    if installer.install():
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
