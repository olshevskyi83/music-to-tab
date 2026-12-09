from dataclasses import dataclass


MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_PARTS = 32
MAX_EVENTS = 4_000
MAX_MEASURES = 1_000


@dataclass(frozen=True)
class PositionWeights:
    fret_move: float = 1.0
    string_change: float = 1.4
    position: float = 0.08
    open_string: float = 0.12
    wide_jump_threshold: int = 5
    wide_jump_penalty: float = 3.0


WEIGHTS = PositionWeights()
