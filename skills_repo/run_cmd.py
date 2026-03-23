class RunCmdSkill(PebbleBaseSkill):
    name = "run_cmd"
    description = "Run a command via SafeContext subprocess.run"

    def run(self, **kwargs):
        # No imports: SafeContext injects subprocess mock.
        cmd = kwargs.get("cmd")
        if not cmd:
            return "missing cmd"
        r = subprocess.run(cmd)  # type: ignore[name-defined]
        return {"returncode": r.returncode, "stdout": r.stdout, "stderr": r.stderr}

