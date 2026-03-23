class EchoSkill(PebbleBaseSkill):
    name = "echo"
    description = "Echo back the user's message"

    def run(self, **kwargs):
        return kwargs.get("message", "")

