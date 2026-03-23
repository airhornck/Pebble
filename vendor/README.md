# Vendor - Read-Only Reference

Place **OpenClaw** here for logic reference only.

- **Rule**: No code from `openclaw` is ever imported directly. All external code passes through the Skill Security Gateway (SSG) before execution.
- **Usage**: When implementing config or channels, analyze `vendor/openclaw` for patterns, then rewrite with Pebble's security features.

To clone OpenClaw (if you have the repo URL):

```bash
git clone <OPENCLAW_REPO_URL> openclaw
```
