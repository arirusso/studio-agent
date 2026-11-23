"""A short manual for a made-up device, the Tiny Tempo TT-1, written for this project.

Real manuals are copyrighted and never committed, so tests (and anyone trying
the project) use this one. build_pdf() writes it as a PDF; each page has
facts no other page has, so a test knows which page a search should find.

Page 2 is left blank on purpose: extraction skips it, and the pages after it
must keep their PDF page numbers (3, 4, 5), as a real manual's would.
"""
import pymupdf

DEVICE = "TT-1"

TROUBLESHOOTING = [
    ("No sound from connected gear", "check that the receiving device listens on the channel the TT-1 sends on"),
    ("Tempo drifts", "make sure only one device in the chain is the clock source"),
    ("Pads feel unresponsive", "raise pad sensitivity with SHIFT and the TEMPO knob"),
    ("Display is dim", "the power supply may be under 9 volts; use the supplied adapter"),
    ("USB not recognised", "use a data cable; some cables carry power only"),
    ("Settings lost after power off", "save with SHIFT and STOP before switching off"),
    ("Clock out pulses too fast", "set the clock out rate to 1 PPQN in the setup menu"),
    ("MIDI loop: notes repeat endlessly", "turn off MIDI THRU on the TT-1 or on the receiving device"),
    ("Swing has no effect", "swing applies to sixteenth notes only; check the step length"),
    ("Factory reset needed", "hold SHIFT, PLAY and STOP while switching on"),
]

PAGES = [
    # PDF page 1
    "Tiny Tempo TT-1 Owner's Manual\n\n"
    "The TT-1 is a pocket clock and pad controller for small studios.\n\n"
    "Contents: connections (page 3), MIDI channel (page 4), troubleshooting (page 5).",
    # PDF page 2: blank
    "",
    # PDF page 3
    "Connections\n\n"
    "CLOCK OUT: a 3.5 mm jack sending 5 volt pulses, 24 pulses per quarter note by default, "
    "for driving analog sequencers and drum machines.\n"
    "MIDI OUT: a 5-pin DIN socket that sends notes from the pads and MIDI clock.\n"
    "USB: a USB-C socket for power and class-compliant MIDI to a computer.\n"
    "POWER: 9 volt DC, centre negative.",
    # PDF page 4
    "Setting the MIDI channel\n\n"
    "The TT-1 sends on MIDI channel 10 out of the box, the usual channel for drums.\n"
    "To change it, hold SHIFT and tap a pad: pad 1 selects channel 1, pad 16 selects channel 16. "
    "The display shows the new channel for two seconds. The setting is kept after power off.",
    # PDF page 5: long enough to be split into more than one chunk
    "Troubleshooting\n\n"
    + "\n".join(f"Problem {i}: {problem}. Solution: {solution}. "
                f"If problem {i} persists after trying this, contact support with the firmware version "
                f"shown at start-up and a description of the gear connected to each socket."
                for i, (problem, solution) in enumerate(TROUBLESHOOTING, 1)),
]


def build_pdf(path):
    """Write the manual as a PDF at path, one PAGES entry per page."""
    doc = pymupdf.open()  # a new, empty PDF
    for text in PAGES:
        page = doc.new_page()
        if text:
            spare = page.insert_textbox(pymupdf.Rect(72, 72, 523, 770), text, fontsize=10)
            assert spare >= 0, "text didn't fit on the page"  # negative means it overflowed
    doc.save(path)
    doc.close()
    return path
