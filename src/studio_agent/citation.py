"""How a citation names where a chunk came from. Shared by the query side
(search, ask, ask-agentic) and kept free of imports, so the query side never
loads the extraction code (PyMuPDF, OCR)."""


def location(record):
    """A PDF page (an int) becomes "p41"; a Markdown page keeps its name, such as "clock"."""
    page = record["page"]
    return f"p{page}" if isinstance(page, int) else page
