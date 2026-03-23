#!/usr/bin/env python3
"""
Pebble Installation Script
Inspired by OpenClaw installation pattern.

Usage:
    python install.py              # Interactive mode
    python install.py --skip-deps   # Skip dependency installation
    python install.py --server      # Setup server mode with Feishu
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[0]
CONFIG_DIR = ROOT / "configs"
SKILLS_REPO = ROOT / "skills_repo"
REQUIREMENTS_TXT = ROOT / "requirements.txt"


def check_python_version() -> bool:
    """Check if Python version is 3.10+."""
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 10):
        print(f"Error: Python 3.10+ required, found {version.major}.{version.minor}")
        return False
    print(f"Python version: {version.major}.{version.minor}.{version.micro}")
    return True


def install_dependencies() -> bool:
    """Install Python dependencies from requirements.txt."""
    print("\n[1/4] Installing dependencies...")
    if not REQUIREMENTS_TXT.exists():
        print(f"Error: {REQUIREMENTS_TXT} not found")
        return False

    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", str(REQUIREMENTS_TXT)])
        print("Dependencies installed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"Error installing dependencies: {e}")
        return False


def setup_directories() -> bool:
    """Create necessary directories."""
    print("\n[2/4] Setting up directories...")
    dirs = [
        CONFIG_DIR,
        SKILLS_REPO,
        ROOT / "src" / "privilege" / "bin",
    ]

    for d in dirs:
        d.mkdir(parents=True, exist_ok=True)
        print(f"  Created: {d}")
    return True


def setup_config() -> bool:
    """Guide user through initial configuration."""
    print("\n[3/4] Configuration Setup")
    print("=" * 40)

    model_config = CONFIG_DIR / "model_config.yaml"
    if not model_config.exists() or model_config.read_text().strip() == "":
        print("\nNo model configuration found.")
        print("You can configure AI models in configs/model_config.yaml")

        default_model_config = """# Pebble Model Configuration
# Example configurations (uncomment and modify as needed):

# default_model: kimi

# models:
#   kimi:
#     provider: kimi
#     api_key: ${KIMI_API_KEY}
#     base_url: https://api.moonshot.cn/v1
#     model_name: kimi-k2.5
#
#   gpt4o:
#     provider: openai
#     api_key: ${OPENAI_API_KEY}
#     model_name: gpt-4o
#
#   llama:
#     provider: ollama
#     base_url: http://localhost:11434
#     model_name: llama3
"""
        model_config.write_text(default_model_config)
        print(f"  Created template: {model_config}")

    print("\nConfiguration files:")
    print(f"  - {CONFIG_DIR / 'default.yaml'}")
    print(f"  - {CONFIG_DIR / 'model_config.yaml'}")
    print(f"  - {CONFIG_DIR / 'agent_config.yaml'}")

    return True


def setup_escalate() -> bool:
    """Optional: Setup pebble-escalate binary."""
    print("\n[4/4] pebble-escalate (optional)")
    print("=" * 40)

    escalate_bin = ROOT / "src" / "privilege" / "bin" / "pebble-escalate.exe"
    if escalate_bin.exists():
        print(f"pebble-escalate already installed: {escalate_bin}")
        return True

    print("""
To enable privileged execution (required for root commands), you need pebble-escalate:

Option 1: Build from source (requires Rust)
  cd escalate_src
  cargo build --release
  cp target/release/pebble-escalate.exe ../src/privilege/bin/

Option 2: Download prebuilt
  Set environment variables:
    $env:PEBBLE_ESCALATE_URL="https://example.com/pebble-escalate.exe"
    $env:PEBBLE_ESCALATE_SHA256="<sha256-hex>"
  Then run: py tools/install_pebble_escalate.py

Note: Without pebble-escalate, privileged commands will fail gracefully.
""")
    return True


def run_tests() -> bool:
    """Run basic tests to verify installation."""
    print("\nRunning basic tests...")
    try:
        result = subprocess.run(
            [sys.executable, "-m", "pytest", "tests/", "-v", "--tb=short", "-q"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode == 0:
            print("All tests passed!")
            return True
        else:
            print(f"Some tests failed. Output:\n{result.stdout}\n{result.stderr}")
            return False
    except Exception as e:
        print(f"Error running tests: {e}")
        return False


def main() -> int:
    """Main installation flow."""
    print("=" * 50)
    print("  Pebble Installation")
    print("  Secure Personal AI Assistant")
    print("=" * 50)

    skip_deps = "--skip-deps" in sys.argv
    run_test = "--test" in sys.argv

    if not check_python_version():
        return 1

    if not skip_deps:
        if not install_dependencies():
            return 1

    if not setup_directories():
        return 1

    if not setup_config():
        return 1

    setup_escalate()

    print("\n" + "=" * 50)
    print("Installation complete!")
    print("=" * 50)
    print("""
Next steps:
1. Configure your AI model in configs/model_config.yaml
2. Set environment variables (e.g., PEBBLE_OPENAI_API_KEY)
3. Run: python -m src.main

For server mode with Feishu:
  python -m src.main --server

For help, see README.md
""")

    if run_test:
        if run_tests():
            return 0
        return 1

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
