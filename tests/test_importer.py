import pytest
from music21 import converter

from app.importer import ImportErrorUser, extract_events


def test_octave_transposition_is_applied():
    score = converter.parseData('''<?xml version="1.0"?><score-partwise version="4.0"><part-list><score-part id="P1"><part-name>X</part-name></score-part></part-list><part id="P1"><measure number="1"><attributes><divisions>1</divisions><transpose><chromatic>-12</chromatic></transpose></attributes><note><pitch><step>C</step><octave>4</octave></pitch><duration>1</duration><type>quarter</type></note></measure></part></score-partwise>''')
    events, _ = extract_events(score, 0, 0)
    assert events[0].midi == 48


def test_polyphony_is_rejected():
    score = converter.parseData('''<?xml version="1.0"?><score-partwise version="4.0"><part-list><score-part id="P1"><part-name>X</part-name></score-part></part-list><part id="P1"><measure number="1"><attributes><divisions>1</divisions></attributes><note><pitch><step>C</step><octave>4</octave></pitch><duration>1</duration><voice>1</voice><type>quarter</type></note><note><chord/><pitch><step>E</step><octave>4</octave></pitch><duration>1</duration><voice>2</voice><type>quarter</type></note></measure></part></score-partwise>''')
    with pytest.raises(ImportErrorUser, match="голоси|Акорди"):
        extract_events(score, 0, 0)
