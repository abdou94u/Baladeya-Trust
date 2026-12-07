from abc import ABC, abstractmethod


class BaseAgentSkill(ABC):
    name = "base"
    version = "1.0.0"

    @abstractmethod
    def run(self, **kwargs) -> dict: ...

    def to_trace(self, ok=True):
        return {"skill": self.name, "version": self.version, "ok": ok}
