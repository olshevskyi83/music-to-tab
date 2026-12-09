from .config import WEIGHTS
from .models import Event, Position, TabEvent

# MIDI of open strings, keyed by UI numbering (1=high e, 6=low E).
OPEN_STRINGS = {6: 40, 5: 45, 4: 50, 3: 55, 2: 59, 1: 64}


class FingeringError(ValueError):
    pass


def candidates(midi: int, max_fret: int) -> list[Position]:
    return [Position(string_no, midi - open_midi) for string_no, open_midi in OPEN_STRINGS.items() if 0 <= midi - open_midi <= max_fret]


def _cost(previous: Position | None, current: Position) -> float:
    value = WEIGHTS.position * current.fret + (WEIGHTS.open_string if current.fret == 0 else 0)
    if previous is None:
        return value
    # Open strings sound without moving the fretting hand to fret 0.
    if current.fret and previous.fret:
        delta = abs(current.fret - previous.fret)
        value += delta * WEIGHTS.fret_move
        if delta > WEIGHTS.wide_jump_threshold:
            value += WEIGHTS.wide_jump_penalty
    if current.string != previous.string:
        value += WEIGHTS.string_change
    return value


def assign_positions(events: list[Event], max_fret: int) -> list[TabEvent]:
    note_indexes = [i for i, event in enumerate(events) if event.kind == "note"]
    options: list[list[Position]] = []
    for index in note_indexes:
        event = events[index]
        found = candidates(event.midi, max_fret)  # type: ignore[arg-type]
        if not found:
            raise FingeringError(f"Нота {event.pitch_name} у такті {event.measure} недоступна в межах 1–{max_fret} ладів.")
        options.append(found)
    if not options:
        return [TabEvent(e) for e in events]
    costs: list[list[float]] = [[float("inf")] * len(row) for row in options]
    back: list[list[int | None]] = [[None] * len(row) for row in options]
    for j, option in enumerate(options[0]): costs[0][j] = _cost(None, option)
    for i in range(1, len(options)):
        tied = events[note_indexes[i]].tie_stop or events[note_indexes[i - 1]].tie_start
        for j, current in enumerate(options[i]):
            for k, previous in enumerate(options[i - 1]):
                if tied and current != previous:
                    continue
                candidate_cost = costs[i - 1][k] + _cost(previous, current)
                if candidate_cost < costs[i][j]:
                    costs[i][j], back[i][j] = candidate_cost, k
    choice = min(range(len(options[-1])), key=lambda j: costs[-1][j])
    if costs[-1][choice] == float("inf"):
        event = events[note_indexes[-1]]
        raise FingeringError(f"Зв’язувальна ліга для ноти {event.pitch_name} у такті {event.measure} не може залишитися на одній струні й ладі.")
    selected = [None] * len(options)
    for i in range(len(options) - 1, -1, -1):
        selected[i] = options[i][choice]
        choice = back[i][choice] if i else 0
    by_event = {idx: selected[pos] for pos, idx in enumerate(note_indexes)}
    return [TabEvent(event, by_event.get(i)) for i, event in enumerate(events)]
