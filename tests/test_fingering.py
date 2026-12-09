import pytest

from app.fingering import FingeringError, assign_positions, candidates
from app.models import Event


def n(midi, measure=1, **kwargs):
    return Event(measure, 0, 1, "note", "C4", midi, **kwargs)


def test_pitch_maps_to_string_and_fret():
    assert {(p.string, p.fret) for p in candidates(64, 12)} == {(3, 9), (2, 5), (1, 0)}


def test_unavailable_note_is_reported():
    with pytest.raises(FingeringError, match="недоступна"):
        assign_positions([n(39)], 12)


def test_tie_keeps_same_position():
    output = assign_positions([n(64, tie_start=True), n(64, tie_stop=True)], 12)
    assert output[0].position == output[1].position


def test_rests_preserve_rhythmic_position():
    events = [n(64), Event(1, 1, 2, "rest")]
    output = assign_positions(events, 12)
    assert output[1].event.offset == 1 and output[1].event.duration == 2 and output[1].position is None
