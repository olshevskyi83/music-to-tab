import os
import re
import tempfile
from dataclasses import dataclass

from music21 import chord, converter, instrument, note, stream

from .config import MAX_EVENTS, MAX_MEASURES, MAX_PARTS
from .models import Event


class ImportErrorUser(ValueError):
    pass


@dataclass(frozen=True)
class PartInfo:
    index: int
    name: str


def _location(element) -> str:
    measure = element.getContextByClass(stream.Measure)
    number = measure.number if measure is not None else "?"
    offset = float(element.offset)
    return f"такт {number}, позиція {offset:g}"


def reject_unsafe_xml(data: bytes) -> None:
    # MusicXML is XML, so reject constructs that could make an XML parser load or expand data.
    head = data[:65536]
    if re.search(br"<!\s*(DOCTYPE|ENTITY)\b", head, re.IGNORECASE):
        raise ImportErrorUser("Файл містить DTD або XML entities, які з міркувань безпеки не підтримуються.")


def parse_score(data: bytes):
    reject_unsafe_xml(data)
    path = None
    try:
        with tempfile.NamedTemporaryFile(prefix="music-to-tab-", suffix=".musicxml", delete=False) as f:
            f.write(data)
            path = f.name
        return converter.parse(path)
    except ImportErrorUser:
        raise
    except Exception as exc:
        raise ImportErrorUser("Не вдалося прочитати MusicXML. Перевірте, що це коректний незжатий MusicXML файл.") from exc
    finally:
        if path:
            try:
                os.unlink(path)
            except FileNotFoundError:
                pass


def list_parts(score) -> list[PartInfo]:
    parts = list(score.parts)
    if not parts:
        parts = [score]
    if len(parts) > MAX_PARTS:
        raise ImportErrorUser("У партитурі забагато партій (ліміт 32).")
    return [PartInfo(i, (p.partName or p.id or f"Партія {i + 1}").strip()) for i, p in enumerate(parts)]


def extract_events(score, part_index: int, transpose: int) -> tuple[list[Event], str]:
    parts = list(score.parts) or [score]
    if part_index < 0 or part_index >= len(parts):
        raise ImportErrorUser("Обраної партії не існує.")
    part = parts[part_index]
    measures = list(part.getElementsByClass(stream.Measure))
    if len(measures) > MAX_MEASURES:
        raise ImportErrorUser("У партії забагато тактів (ліміт 1000).")
    events: list[Event] = []
    for measure_i, measure in enumerate(measures, 1):
        voices = list(measure.getElementsByClass(stream.Voice))
        if len(voices) > 1:
            raise ImportErrorUser(f"Непідтримувані одночасні незалежні голоси: такт {measure.number or measure_i}.")
        elements = list((voices[0] if voices else measure).notesAndRests)
        for item in elements:
            where = _location(item)
            if isinstance(item, chord.Chord):
                raise ImportErrorUser(f"Акорди поки не підтримуються: {where}.")
            if isinstance(item, note.Note):
                if item.duration.isGrace:
                    raise ImportErrorUser(f"Форшлаги поки не підтримуються: {where}.")
                if item.duration.quarterLength <= 0:
                    raise ImportErrorUser(f"Непідтримувана тривалість: {where}.")
                tie = item.tie.type if item.tie else ""
                # music21's written pitch is converted through its contextual instrument transpose.
                source_instrument = item.getContextByClass(instrument.Instrument)
                sounding = item.pitch.transpose(source_instrument.transposition if source_instrument and source_instrument.transposition else 0)
                sounding_midi = int(round(sounding.midi)) + transpose
                events.append(Event(int(measure.number or measure_i), float(item.offset), float(item.quarterLength), "note", sounding.nameWithOctave, sounding_midi, tie in ("start", "continue"), tie in ("stop", "continue"), len(events)))
            elif isinstance(item, note.Rest):
                events.append(Event(int(measure.number or measure_i), float(item.offset), float(item.quarterLength), "rest", source_index=len(events)))
            else:
                raise ImportErrorUser(f"Непідтримувана музична подія: {where}.")
            if len(events) > MAX_EVENTS:
                raise ImportErrorUser("У партії забагато подій (ліміт 4000).")
    if not events:
        raise ImportErrorUser("В обраній партії немає нот або пауз.")
    return events, "Висота інтерпретована як реальна звучна висота MusicXML з урахуванням транспозиції інструмента; додано вибрану транспозицію. Назва партії не спричиняє автоматичного зсуву на октаву."
