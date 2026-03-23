🦦 Pebble: The Secure Evolution of OpenClaw
Final Architectural Blueprint & Implementation Plan

Executive Summary
Project Name: Pebble  
Core Vision: To build a personal AI assistant that inherits the robust engineering architecture of OpenClaw (configuration, skill lifecycle, channels) while enforcing a Zero-Trust Security Model.  
Key Differentiators:
Architectural Reuse: Leverages OpenClaw's proven config system, skill registry, and channel abstractions to ensure stability and extensibility.
Security Overlay: Every inherited component is wrapped in a security layer (AST Analysis, Dependency Hijacking, Encrypted Storage).
Dynamic Privilege: Full system access is possible but strictly controlled via a separate, signed Rust binary (pebble-escalate) requiring per-command OS authentication.
Universal Access: Seamless integration with CLI and IM (Feishu/Lark) with hybrid authentication flows.

Architectural Philosophy: "OpenClaw Engine, Pebble Armor"
The Engine (OpenClaw): Handleshow to load configs,how to manage skill lifecycles,how to route messages from different channels. We reuse these patterns to avoid reinventing the wheel.
The Armor (Pebble): Handleswhat is allowed to run,where it runs (sandbox), andwho authorized it.
The Rule: No code from OpenClaw (or any third-party skill) is ever imported directly. All external code passes through the Skill Security Gateway (SSG) before execution.

System Architecture Diagram

graph TD
    User[User (CLI / Feishu)] --> ChannelLayer[Pebble Channel Adapter]
    ChannelLayer -->|Normalized Event| Brain[Brain: Router & Planner]
    
    subgraph "Pebble Security Core"
        Brain -->|Request Tool | SSG[Skill Security Gateway]
        SSG -->|1. AST Scan | PolicyEngine[Policy Engine]
        PolicyEngine -->|2. Sig Check | ExecutorFactory
    end
    
    subgraph "OpenClaw Legacy (Wrapped & Sanitized)"
        OC_Config[OC Config Logic] --> SafeConfig[Encrypted Config Loader]
        OC_SkillReg[OC Skill Registry] --> SecureLoader[Pebble Secure Loader]
        OC_ChannelBase[OC Channel Base] --> ChannelLayer
    end
    
    ExecutorFactory -->|Low Risk | Sandbox[Sandboxed Executor]
    ExecutorFactory -->|High Risk | EscalatorClient[Escalator Client]
    
    Sandbox -->|Injected Mocks | SafeContext[SafeContext Module]
    EscalatorClient -->|IPC + Signature| EscalateBin[pebble-escalate (Rust)]
    
    EscalateBin -->|OS Auth (TouchID/UAC)| OS[Operating System]
    OS -->|Exec & Exit| EscalateBin
    EscalateBin -->|Result| ExecutorFactory
    
    SafeContext --> Memory[Vault (SQLCipher)]
    SafeContext --> Browser[Ephemeral Browser]
    
    style SSG fill:#ff9900,stroke:#333,stroke-width:2px
    style EscalateBin fill:#ff9900,stroke:#333,stroke-width:2px
    style Vault fill:#99cc99,stroke:#333,stroke-width:2px
    style SecureLoader fill:#ffcccc,stroke:#333,stroke-width:2px

Component Integration Strategy
Component   OpenClaw Reference (To Reuse/Optimize)   Pebble Enhancement (To Implement)
Configuration   Hierarchical YAML/JSON loading, env var substitution.   Encrypted Secrets: Auto-detect & encrypt sensitive fields (API keys) at rest. Strict Schema: Pydantic models to prevent config injection attacks.

Skill Lifecycle   Dynamic discovery, import, and hot-reloading.   Secure Loader: 1. AST Static Analysis (Block eval, exec).2. Signature Verification (GPG/Ed25519).3. Dependency Hijacking: Inject SafeContext mocks for os, subprocess.

Execution   Direct function call or subprocess.   Dual-Mode Executor: 1. Sandbox: Restricted FS/Net for normal tasks.2. Escalator: Spawns pebble-escalate for root tasks (One-shot execution).

Channels   Abstract base class for Slack, CLI, etc.   Async + Identity Binding: 1. Feishu async callback support.2. Bind IM User ID to Local Profile.3. Hybrid Auth: Remote trigger -> Local OS Auth -> Execution.

Memory   Simple file or DB storage.   Encrypted Vault: SQLCipher backend. Atomic fact extraction. PII masking before storage.

Updates   Git-based or manual folder drop.   Signed Updates: Skills must be signed. Auto-reject unsigned or tampered skills.

Final Directory Structure

Pebble/
├── src/
│   ├── main.py                # Entry point (CLI & Server modes)
│   ├── config/
│   │   ├── loader.py          # Reuses OC logic + Encryption + Validation
│   │   ├── schema.py          # Pydantic models for strict config
│   │   └── secrets_manager.py # Handles encryption/decryption of secrets
│   ├── security/
│   │   ├── ssg.py             # Skill Security Gateway (AST + Signature)
│   │   ├── capability_inject.py # Dependency Hijacking (Mocking os/subprocess)
│   │   └── audit_logger.py    # Immutable audit logs
│   ├── sandbox/
│   │   ├── executor.py        # Restricted subprocess wrapper
│   │   └── context.py         # SafeContext definition (mock modules)
│   ├── privilege/
│   │   ├── client.py          # Python IPC client for sudo
│   │   └── [bin]/pebble-escalate # Rust binary (Compiled, handles OS auth)
│   ├── brain/
│   │   ├── router.py          # Intent classification
│   │   └── planner.py         # Task planning (ReAct pattern)
│   ├── memory/
│   │   ├── vault.py           # Encrypted SQLite (SQLCipher)
│   │   └── extractor.py       # Fact extraction with PII masking
│   ├── skills/
│   │   ├── loader.py          # The Secure Loader (wraps OC skills)
│   │   ├── registry.py        # Skill registry (OC based)
│   │   └── base.py            # Base Skill Class (enforces SafeContext)
│   ├── channels/
│   │   ├── base.py            # Reuses OC Channel Base
│   │   ├── cli.py             # Rich TUI
│   │   └── feishu.py          # Feishu Adapter (Async + Interactive Cards)
│   └── utils/
│       └── crypto.py          # Shared crypto utilities
├── vendor/
│   └── openclaw/              # Read-only reference for logic reuse
├── configs/
│   ├── default.yaml           # Default safe config
│   └── user_config.enc        # Encrypted user config
├── skills_repo/               # User installed skills (Verified & Signed)
├── tests/
├── Cargo.toml                 # For pebble-escalate (Rust)
├── requirements.txt
├── Plan.md
└── README.md

Detailed Implementation Phases

Phase 1: Foundation & Secure ConfigurationGoal: Establish the project using OpenClaw's config patterns but enforce encryption.
[ ] Task 1.1: Initialize repo structure. Clone OpenClaw to vendor/ for reference.
[ ] Task 1.2: Implement src/utils/crypto.py: AES-256-GCM for data, Argon2 for passwords.
[ ] Task 1.3: Build src/config/loader.py:
    Mimic OpenClaw's hierarchical loading.
    Add logic to detect sensitive keys (regex: _key, _secret).
    Auto-encrypt these values before writing to disk; auto-decrypt on load.
    Enforce Pydantic schema validation.
[ ] Task 1.4: Setup pebble-escalate (Rust) project skeleton in src/privilege/.

Phase 2: The Security Gateway & SandboxGoal: Create the immune system that prevents malicious code execution.
[ ] Task 2.1: Implement src/security/ssg.py:
    AST Analyzer: Parse skill source code. Block dangerous nodes (eval, exec, import, os.system).
    Secret Scanner: Detect hardcoded credentials.
    Signature Verifier: Check digital signatures of skill files.
[ ] Task 2.2: Implement src/sandbox/context.py (SafeContext):
    Create safe mock modules for os, subprocess, requests, socket.
    Redirect their calls to the ExecutorFactory.
[ ] Task 2.3: Implement src/skills/loader.py:
    Load skill source as text -> Run SSG -> Compile -> Inject SafeContext into globals -> Instantiate.
    Ensure no direct imports of real system modules are possible within skills.

Phase 3: Dynamic Privilege EscalationGoal: Enable full system power safely via a separate binary.
[ ] Task 3.1: Complete pebble-escalate (Rust):
    Accept signed JSON command via stdin/args.
    Verify signature.
    Trigger OS Auth (sudo/polkit on Linux/Mac, UAC on Windows).
    Execute single command.
    Stream output and exit immediately.
[ ] Task 3.2: Implement src/privilege/client.py:
    Spawn binary, handle IPC, manage timeouts.
    Return structured result to the caller.
[ ] Task 3.3: Integrate with Tool Wrapper:
    Tag tools with requires_root: true.
    Route tagged tools to EscalatorClient; others to Sandbox.

Phase 4: OpenClaw Skill Integration & BrainGoal: Populate the system with capabilities and intelligence.
[ ] Task 4.1: Port OpenClaw Skills:
    Copy skills from vendor/openclaw to skills_repo/.
    Run a migration script to wrap them with PebbleBaseSkill.
[ ] Task 4.2: Implement src/brain/planner.py:
    ReAct loop using local LLM (Ollama).
    Integrate Vault for long-term memory retrieval.
[ ] Task 4.3: End-to-End Security Testing:
    Test "Install Package" (Triggers Root Auth).
    Test "Scrape Web" (Sandboxed).
    Test "Malicious Payload" (Blocked by SSG).

Phase 5: Universal Channels (Feishu & CLI)Goal: Provide secure remote access.
[ ] Task 5.1: Refactor OpenClaw Channel Base:
    Add async support and user identity binding.
[ ] Task 5.2: Implement src/channels/feishu.py:
    Webhook server (FastAPI).
    Interactive Cards for permissions.
    Hybrid Auth Flow:
        User sends command via Feishu.
        Bot replies: "⚠️ Admin action required. Please confirm on local device."
        System triggers local pebble-escalate (TouchID/Password).
        On success, Bot pushes "✅ Done" to Feishu.
[ ] Task 5.3: Polish CLI (src/channels/cli.py) with Rich TUI.

Critical Security Protocols (Non-Negotiable)

Untrusted Vendor Rule: vendor/openclaw is treated as hostile. No direct imports. All code must pass loader.py (SSG + Injection).
Ephemeral Root Rule: pebble-escalate holds root privileges for milliseconds only. It executes one command and dies. No persistent shells.
Physical Presence Rule: Critical actions triggered remotely (Feishu) must require local physical authentication (TouchID/Password). Remote confirmation alone is insufficient.
Encrypted At Rest Rule: Config secrets, chat history, and memory facts are never stored in plaintext.

Instructions for Cursor (Developer AI)

Role: You are the Lead Architect and Senior Developer for Project Pebble.
Guideline: Strictly adhere to this Plan.md. Prioritize security over convenience.
Workflow:
Phase-by-Phase: Do not jump ahead. Complete all tasks in Phase N before starting Phase N+1.
Code Reuse: When implementing config or channels, analyze vendor/openclaw for patterns, but rewrite them to include Pebble's security features. Do not copy-paste blindly.
Testing: For every security component (SSG, Escalator, Encryptor), write unit tests that attempt to bypass them (e.g., try to inject eval, try to run without signature).
Documentation: Keep code heavily commented, explainingwhy a security measure is in place.

Starting Command:
"Read Plan.md. Initialize Phase 1.
Create the directory structure.
Implement src/utils/crypto.py and src/config/loader.py with encryption and validation.
Write a test to verify that a config file containing an API key is saved encrypted and loaded correctly.
Do not proceed to Phase 2 until I confirm Phase 1 is complete."

