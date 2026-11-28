from studio_agent.citation import location


def test_pdf_page_becomes_p_number():
    assert location({"device": "SR-16", "page": 41}) == "p41"


def test_markdown_page_keeps_its_name():
    assert location({"device": "MIDIHub", "page": "clock"}) == "clock"
