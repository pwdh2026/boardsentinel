from pathlib import Path

from boardsentinel.log import parse_file

FIXTURES = Path(__file__).parent / "fixtures"


def test_parse_blink_documents():
    parsed = parse_file(FIXTURES / "blink-clean" / "sch" / "Schematic1" / "P1.esch2")
    assert not parsed.warnings
    doc_types = {doc.doc_type for doc in parsed.documents}
    assert "SCH_PAGE" in doc_types
    assert "SYMBOL" in doc_types
    assert "DEVICE" in doc_types
    page = parsed.docs_of("SCH_PAGE")[0]
    assert len(page.by_type("COMPONENT")) >= 3
    assert len(page.by_type("WIRE")) >= 3


def test_resolve_higher_ticket_wins():
    parsed = parse_file(
        FIXTURES / "blink-net-split" / "sch" / "Schematic1" / "P1.esch2"
    )
    page = parsed.docs_of("SCH_PAGE")[0]
    short_lines = [
        rec
        for rec in page.by_type("LINE")
        if rec.body.get("lineGroup") == "68f0295d162785c7"
    ]
    assert len(short_lines) == 1
    assert short_lines[0].body["endX"] == 740
    assert page.get("WIRE", "aabbccdd00000011") is not None