from dataclasses import dataclass

PHASES = ("before-details", "after-details", "after-national-details")

@dataclass(frozen=True)
class Capability:
    key: str
    phase: str
    module: str
    args: tuple[str, ...] = ()
    requires: tuple[str, ...] = ()
    optional: bool = False
    timeout: int | None = None

@dataclass(frozen=True)
class Adapter:
    key: str
    capabilities: tuple[Capability, ...]
    outputs: tuple[tuple[str, tuple[str, ...]], ...]
