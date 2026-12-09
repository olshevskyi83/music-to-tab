from dataclasses import asdict, dataclass
from typing import Literal


@dataclass
class Event:
    measure: int
    offset: float
    duration: float
    kind: Literal["note", "rest"]
    pitch_name: str | None = None
    midi: int | None = None
    tie_start: bool = False
    tie_stop: bool = False
    source_index: int = 0


@dataclass(frozen=True)
class Position:
    string: int  # 1 is high e; 6 is low E
    fret: int


@dataclass
class TabEvent:
    event: Event
    position: Position | None = None

    def json(self) -> dict:
        value = asdict(self.event)
        value["string"] = self.position.string if self.position else None
        value["fret"] = self.position.fret if self.position else None
        return value
