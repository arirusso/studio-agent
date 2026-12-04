"""The manual of the Sumwell LM-62, a made-up line mixer, written for this project.

Writes Manuals/LM-62.pdf; run it again after changing the text:

    .venv/bin/python test-studio/sources/LM-62.py

Sumwell is not a real company (no audio maker of that name turned up in a web
search, Dec 4, 2026). The manual is deadpan, but every fact about the signal
path (jacks, levels, routing, normals) is stated plainly and never joked
about: the eval checks those facts with regexes.

It's a PDF, not Markdown, so the test studio exercises PDF extraction, and its
jack spec table exercises its known weakness: PyMuPDF reads many manuals' tables
column by column, losing which cell belongs to which row. That depends on the
order the PDF's author wrote the cells in, not on how the table looks, so
draw_table() writes this one a column at a time, as those manuals do; a table
laid out by HTML comes out row by row, as the troubleshooting table does here.
Each jack's maximum level is different, so an answer that pairs a level with
the wrong jack is detectable, and one cell is left blank (see SPEC_TABLE).

Each PAGES entry is one PDF page of HTML, laid out by PyMuPDF's Story.
"""
import io
from pathlib import Path

import pymupdf

OUT = Path(__file__).resolve().parent.parent / "Manuals" / "LM-62.pdf"

# The jack specifications, drawn below the text of page 5 by draw_table().
SPEC_PAGE = 5
SPEC_TABLE = [
    ("Jack", "Connector", "Impedance", "Nominal level", "Maximum level"),
    ("Channel input 1-6", '1/4" TRS, balanced', "20 kOhm", "+4 dBu", "+22 dBu"),
    ("Insert send (1-2)", '1/4" TRS, tip', "100 Ohm", "0 dBu", "+20 dBu"),
    # Blank on purpose, as manuals often leave a cell: no text in a cell means one
    # value fewer in the extracted column, so every value below it pairs with the
    # jack above its own (the aux return's -10 dBV with the aux send). The other
    # columns stay whole.
    ("Insert return (1-2)", '1/4" TRS, ring', "10 kOhm", "", "+19 dBu"),
    ("Aux send", '1/4" TRS, balanced', "150 Ohm", "+4 dBu", "+21 dBu"),
    ("Aux return L/R", '1/4" TS, unbalanced', "10 kOhm", "-10 dBV", "+18 dBu"),
    ("Main out L/R", '1/4" TRS, balanced', "150 Ohm", "+4 dBu", "+24 dBu"),
    ("Phones", '1/4" TRS, stereo', "10 Ohm", "-", "100 mW into 32 Ohm"),
]
COLUMN_WIDTHS = [105, 110, 70, 80, 110]  # points; 72 to the inch
ROW_HEIGHT = 20

CSS = """
* { font-family: sans-serif; font-size: 10pt; }
h1 { font-size: 20pt; }
h2 { font-size: 14pt; }
table { border-collapse: collapse; }
td, th { border: 1px solid black; padding: 3px; text-align: left; vertical-align: top; }
"""

PAGES = [
    # Page 1
    """
<h1>SUMWELL LM-62</h1>
<p><b>Six-channel line mixer. Owner's manual.</b></p>
<p>Thank you for choosing the Sumwell LM-62. You have joined a select group of customers
who have chosen the Sumwell LM-62.</p>
<p>Sumwell has made mixers since 1987, when its founder noticed that he owned two
synthesizers and one amplifier. The company's guiding principle has not changed since:
signals go in, the sum comes out. We see no reason to complicate this, and we have
declined several opportunities to do so.</p>
<p>Please read this manual before use. If you have already used the LM-62, please read
this manual anyway. It will not take long, and it is one of our better manuals.</p>
<h2>Contents</h2>
<p>Safety notices: page 2<br/>
Front panel: page 3<br/>
Rear panel and connections: page 4<br/>
Signal flow and specifications: page 5<br/>
Troubleshooting: page 6</p>
""",
    # Page 2
    """
<h2>Safety notices</h2>
<p>1. Use only the supplied power adapter, or another adapter matching the specifications
on page 5.</p>
<p>2. Do not expose the LM-62 to rain, moisture, or a drink placed on top of it "just for
a second".</p>
<p>3. Keep the ventilation slots clear. The LM-62 runs warm. This is normal. It is
concentrating.</p>
<p>4. Turn the main fader down before switching on connected amplifiers or powered
speakers.</p>
<p>5. Listening at high volume for long periods can damage your hearing. The LM-62 can't
tell how long you have been listening. It has no clock and does not want one.</p>
<p>9. The LM-62 is not a toy. It is also not a tray, a doorstop, or a laptop stand,
although customer reports suggest it performs adequately as all three.</p>
<p>14. The LM-62 is not a flotation device. The LM-62 has not been evaluated as a
flotation device.</p>
<p>Safety notices 6 to 8 and 10 to 13 were withdrawn after review by our legal department,
who would prefer not to discuss them.</p>
""",
    # Page 3
    """
<h2>Front panel</h2>
<p>The LM-62 has six identical mono channels and one master section.</p>
<h2>Channel strip (channels 1 to 6)</h2>
<p>From top to bottom:</p>
<p><b>TRIM:</b> input gain, from -20 dB to +20 dB. Set it so the channel's PEAK light
flashes only on the loudest notes.<br/>
<b>PEAK light:</b> lights 3 dB before the channel clips.<br/>
<b>HIGH:</b> a shelving EQ at 12 kHz, cut or boost up to 15 dB.<br/>
<b>LOW:</b> a shelving EQ at 80 Hz, cut or boost up to 15 dB.<br/>
<b>AUX:</b> the channel's level to the AUX SEND output. The aux send is post-fader: the
channel's fader and MUTE affect it.<br/>
<b>PAN:</b> places the channel between the left and right of the main mix.<br/>
<b>MUTE:</b> silences the channel in the main mix and the aux send.<br/>
<b>Fader:</b> the channel's level in the main mix.</p>
<h2>Master section</h2>
<p><b>AUX SEND:</b> master level of the AUX SEND output.<br/>
<b>AUX RETURN:</b> level of the AUX RETURN inputs in the main mix.<br/>
<b>PHONES:</b> headphone level. The headphones hear the main mix.<br/>
<b>MAIN:</b> the main mix's level at the MAIN OUT jacks and the headphones.<br/>
<b>Meters:</b> two 8-segment LED meters show the main mix, left and right.<br/>
<b>POWER light:</b> on whenever the adapter is plugged in.</p>
<p>All knobs turn clockwise to increase. Sumwell considered the alternative and rejected
it after a brief but heated meeting.</p>
""",
    # Page 4
    """
<h2>Rear panel and connections</h2>
<p><b>CHANNEL INPUTS 1 to 6:</b> one 1/4-inch TRS jack per channel, balanced. They also
accept unbalanced TS plugs.</p>
<p><b>INSERT (channels 1 and 2 only):</b> one 1/4-inch TRS jack per channel, between the
TRIM and the EQ. Tip is the send, ring is the return, sleeve is ground. Use an insert
cable (one TRS plug splitting to two TS plugs) to connect an external compressor or
effect. With nothing plugged in, the signal passes straight through: the jack is
normalled. Plugging a cable in breaks the normal, so the channel then hears only what
comes back on the ring.</p>
<p><b>AUX SEND:</b> one 1/4-inch TRS jack, balanced, mono. It carries the sum of the six
channels' AUX controls, after the master AUX SEND knob.</p>
<p><b>AUX RETURN L and R:</b> two 1/4-inch TS jacks, unbalanced. They feed the main mix
through the AUX RETURN knob. With a plug in L only, L feeds both sides: use L for a mono
effect.</p>
<p><b>MAIN OUT L and R:</b> two 1/4-inch TRS jacks, balanced.</p>
<p><b>PHONES:</b> one 1/4-inch TRS stereo jack, on the front edge.</p>
<p><b>POWER:</b> 12 V DC, 1.5 A, centre positive, 2.1 mm barrel. There is no power
switch: the LM-62 is on whenever it is plugged in.</p>
<p>The LM-62 has no MIDI, no USB and no digital connections of any kind. It cannot be
controlled remotely, and it does not send or receive clock.</p>
<p>Customers sometimes ask whether a future model will add MIDI. Sumwell's position is
that the LM-62 already has every connection it needs, and several it is only putting up
with.</p>
""",
    # Page 5
    """
<h2>Signal flow</h2>
<p>Each channel: input, TRIM, INSERT (channels 1 and 2), HIGH and LOW EQ, MUTE, fader,
then PAN to the main mix. The AUX control takes its feed after the fader. The main mix
(the six channels plus the AUX RETURN) goes through the MAIN fader to the MAIN OUT jacks
and the PHONES jack.</p>
<h2>Other specifications</h2>
<p>Frequency response: 20 Hz to 20 kHz, +0/-0.5 dB<br/>
Noise, main out, all faders at unity: -90 dBu<br/>
Power: 12 V DC, 1.5 A, centre positive<br/>
Size: 240 x 190 x 55 mm<br/>
Weight: 1.4 kg (3.1 lb), or roughly the weight of a well-read hardback</p>
<p>Specifications may change without notice. They have not changed since 1987, but they
may.</p>
<h2>Jack specifications</h2>
""",
    # Page 6
    """
<h2>Troubleshooting</h2>
<table>
<tr><th>Problem</th><th>Cause</th><th>What to do</th></tr>
<tr><td>No sound at all</td><td>MAIN fader down, or the adapter unplugged</td>
<td>Raise MAIN. Check the power light. Check that the power light is the thing you think
it is.</td></tr>
<tr><td>Channel 1 or 2 is silent</td><td>A cable in its INSERT jack breaks the normal,
and nothing is coming back on the ring</td>
<td>Unplug the insert cable, or check that the external effect is switched on and its
output goes to the ring plug.</td></tr>
<tr><td>Hum or buzz</td><td>A ground loop between two powered devices</td>
<td>Plug all the gear into one power strip. Try a ground-lift box on the offending
device's audio cable. Do not remove the ground pin from any power plug. Sumwell will
know.</td></tr>
<tr><td>Effect heard on only one side</td><td>A mono effect plugged into AUX RETURN R</td>
<td>Move the plug to AUX RETURN L, which feeds both sides.</td></tr>
<tr><td>Distortion</td><td>TRIM too high: the PEAK light stays on</td>
<td>Lower TRIM until PEAK flashes only on the loudest notes.</td></tr>
<tr><td>Aux send silent</td><td>Channel faders down or muted (the aux is post-fader),
or the master AUX SEND knob at zero</td>
<td>Raise the faders, unmute, and raise AUX SEND.</td></tr>
<tr><td>The LM-62 does not respond to MIDI</td><td>The LM-62 has no MIDI</td>
<td>None needed. This is the LM-62 working as designed.</td></tr>
<tr><td>The mix sounds good</td><td>The LM-62 is working</td>
<td>No action required. Sumwell thanks you for your patience.</td></tr>
</table>
<p><b>Warranty.</b> The LM-62 is guaranteed for two years against defects in materials
and workmanship. The warranty does not cover damage from liquids, lightning, or use as a
flotation device (see safety notice 14).</p>
""",
]


def build(path=OUT):
    # A Story lays HTML out into rectangles; a DocumentWriter turns each laid-out
    # page into a PDF page. One Story per page, so each PAGES entry is one page.
    buffer = io.BytesIO()
    writer = pymupdf.DocumentWriter(buffer)
    mediabox = pymupdf.paper_rect("letter")
    ends = {}  # page number: where its text ends, for the table below it
    for number, html in enumerate(PAGES, 1):
        story = pymupdf.Story(html=html, user_css=CSS)
        more, filled = story.place(mediabox + (54, 54, -54, -54))  # 3/4-inch margins
        assert not more, f"page {number} doesn't fit"
        ends[number] = filled[3]  # (x0, y0, x1, y1): y1 is the bottom
        device = writer.begin_page(mediabox)
        story.draw(device)
        writer.end_page()
    writer.close()

    doc = pymupdf.open("pdf", buffer.getvalue())
    draw_table(doc[SPEC_PAGE - 1], SPEC_TABLE, top=ends[SPEC_PAGE] + 4)
    doc.set_metadata({"title": "Sumwell LM-62 Owner's Manual", "author": "Sumwell (made up)"})
    doc.save(path, garbage=3, deflate=True)
    doc.close()
    return path


def draw_table(page, rows, top, left=54):
    """Draw a ruled table one column at a time, top to bottom, then left to right."""
    assert top + ROW_HEIGHT * len(rows) < page.rect.height - 54, "table doesn't fit"
    x = left
    for column, width in enumerate(COLUMN_WIDTHS):
        for row, cells in enumerate(rows):
            cell = pymupdf.Rect(x, top + row * ROW_HEIGHT, x + width, top + (row + 1) * ROW_HEIGHT)
            font = "hebo" if row == 0 else "helv"  # Helvetica bold for the header
            spare = page.insert_textbox(cell + (3, 3, -3, 3), cells[column], fontsize=9, fontname=font)
            assert spare >= 0, f"{cells[column]!r} doesn't fit its cell"
            page.draw_rect(cell, width=0.5)
        x += width


if __name__ == "__main__":
    print(build())
