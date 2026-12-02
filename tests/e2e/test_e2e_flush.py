"""End-to-end: no box the page never showed (liveControl). In a real
headless Firefox (and LibreWolf with BG_LIBREWOLF).

Opt-in (needs a Firefox binary, a few seconds per browser):

    BG_E2E=1 python3 -B -m unittest discover -s tests/e2e -p 'test_e2e_flush.py' -v

Skipped unless BG_E2E=1 and a Firefox binary is found (see marionette.py).
Checked:
  - a row in the page's column right under a header across the window
    (DuckDuckGo's filters, 158 px in from the left) stays out of the
    header's veil, on a dark page under a dark theme and a light page
    Dark Reader darkens; the header keeps it;
  - in that header, its colour cleared by a style before the add-on read
    it (no page colour known either): a row's ::before fading into its
    grey (its scroll edge) is see-through; a scrim over a photo in it
    keeps its shade;
  - on a light page Dark Reader darkens: a section in a centred column in
    the page's colour, no shadow, no border (SBB's) is glass ("glass
    flush"); its journey card pulled up half over the section's red band
    keeps Dark Reader's opaque fill ("solid"), one colour over the band
    and under it, and so does such a card inside a grey panel (a veil:
    SBB's results); a second section below is glass too; a link in the
    page's colour in it keeps its look (no "flush"), and so does a card
    the site outlines in the page's colour (a veil).
"""

import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import marionette as mn  # noqa: E402
import test_e2e_darken as dk  # noqa: E402
import test_e2e_tone as tone  # noqa: E402

bg = dk.bg
BAR, BLOCK = bg.ATTR_BAR, bg.ATTR_BLOCK
CLEAR = "rgba(0, 0, 0, 0)"
PHOTO = dk.svg(120, 80, '<rect width="120" height="80" fill="rgb(90,150,220)"/>')


def column_page(page, text):
    """A header across the window and a row in the page's column under it
    (DuckDuckGo's results page): its grey cleared as a site style does."""
    return """<!doctype html><html><head><meta charset="utf-8"><style>
html, body {margin:0; background:%(page)s; color:%(text)s}
#head {position:relative; height:105px; background:transparent}
#tabs {position:relative; display:flex; gap:24px; margin-left:158px; padding-top:60px}
#tabs::before {content:""; position:absolute; right:0; bottom:0; width:20px; height:38px;
  background:linear-gradient(90deg, rgba(22,22,22,0), rgb(22,22,22))}
#promo {position:absolute; right:40px; top:10px; width:120px; height:80px}
#promo::after {content:""; position:absolute; inset:0; background:linear-gradient(rgba(0,0,0,0), rgb(0,0,0))}
#filters {height:48px; margin:0 20px 0 158px; display:flex; gap:24px; align-items:center}
#long {height:300vh}
</style></head><body>
<div id="head"><nav id="tabs"><a href="#">All</a> <a href="#">Images</a> <a href="#">Videos</a></nav>
<div id="promo"><img src="%(photo)s" width="120" height="80"></div></div>
<div id="filters"><nav><a href="#">Safe search</a> <a href="#">Any time</a> <a href="#">Region</a></nav></div>
<div id="long">%(lorem)s</div>
</body></html>""" % {"page": page, "text": text, "photo": PHOTO, "lorem": dk.TEXT * 10}


# SBB's home page, light: a section in a centred column in a white close
# to the page's, its red band, its journey card pulled up half over it
FLUSH_PAGE = """<!doctype html><html><head><meta charset="utf-8"><style>
html, body {margin:0; background:rgb(255,255,255); color:rgb(20,20,20)}
.section {width:60vw; margin:0 auto; background:rgb(251,251,251)}
.band {height:136px; background:rgb(188,0,0)}
.card {position:relative; width:30vw; height:129px; margin:-96px auto 0; border-radius:8px;
  background:rgb(255,255,255); box-shadow:0 1px 8px rgba(0,0,0,0.4)}
#panel {margin-top:40px; padding-bottom:40px; background:rgb(238,238,238)}
#more {height:60px; padding:10px 120px}
#link {display:inline-block; padding:8px; background:rgb(255,255,255)}
#outlined {width:300px; margin:40px auto; padding:20px; background:rgb(255,255,255);
  border:1px solid rgb(200,200,200)}
#long {height:300vh}
</style></head><body>
<div id="top" class="section"><div class="band"></div>
<form id="card" class="card"><label>From <input></label> <label>To <input value="Etagnieres"></label></form></div>
<div id="info" class="section"><div id="more">Traffic information <a id="link" href="#">See all</a></div></div>
<div id="panel" class="section"><div class="band"></div>
<form id="card2" class="card"><label>From <input value="Lausanne"></label></form><p>Select a journey</p></div>
<div id="outlined"><p>An outlined box in the page's colour</p></div>
<div id="long">""" + dk.TEXT * 10 + """</div>
</body></html>"""

BG = "return getComputedStyle(document.getElementById(arguments[0])).backgroundColor;"
PSEUDO_IMAGE = "return getComputedStyle(document.getElementById(arguments[0]), arguments[1]).backgroundImage;"
BLOCK_IS = "return document.getElementById(arguments[0]).getAttribute(arguments[1]);"


@unittest.skipUnless(tone.E2E and tone.FIREFOX, "set BG_E2E=1 (and have a Firefox binary) to run")
class FlushE2E(unittest.TestCase):

    maxDiff = None

    @classmethod
    def setUpClass(cls):
        mn.install_signal_handlers()
        cls.content_js = dk.read("content.js")
        cls.darkreader_js = dk.read("vendor/darkreader.js")

    def start(self, b, darken):
        if darken:
            b.js(dk.RUN, self.content_js, self.darkreader_js, [], True)
            self.assertTrue(b.wait_for(dk.DARKENED, mn.WAIT_TIMEOUT), "not darkened")
        else:
            b.js(dk.RUN, self.content_js, self.darkreader_js, [])
        self.assertTrue(b.wait_for("return document.documentElement.hasAttribute(arguments[0]);",
                                   mn.WAIT_TIMEOUT, bg.ATTR_TONE), "the tone never measured")

    def test_column_row(self):
        routes = {"/d.html": ("text/html; charset=utf-8", column_page("rgb(22,22,22)", "rgb(235,235,235)").encode()),
                  "/l.html": ("text/html; charset=utf-8", column_page("rgb(255,255,255)", "rgb(20,20,20)").encode())}
        for name, binary in tone.browsers():
            for page, darken in (("/d.html", False), ("/l.html", True)):
                with self.subTest(browser=name, page=page), mn.TestServer(routes) as srv, \
                        mn.Browser(content_css=dk.stylesheet(darken), prefs=tone.browser_prefs(),
                                   firefox=binary) as b:
                    tone.set_scheme(b, True)
                    b.navigate(srv.url(page, "dark.test" if page == "/d.html" else "light.test"))
                    self.start(b, darken)
                    self.assertTrue(b.wait_for(dk.MARKED, mn.WAIT_TIMEOUT, "head", BAR), "the header not veiled")
                    # a few passes: the row would be taken on the next one
                    b.js("return new Promise((done) => setTimeout(done, 1500));")
                    self.assertFalse(b.js(dk.MARKED, "filters", BAR), "the row in the page's column veiled")
                    if darken:
                        continue
                    # the scroll edge fading into the cleared grey: see-through;
                    # the scrim over the photo kept
                    self.assertTrue(b.wait_for(PSEUDO_IMAGE[:-1] + " === 'none';", mn.WAIT_TIMEOUT,
                                               "tabs", "::before"),
                                    "the fade left on the veil: %r" % b.js(PSEUDO_IMAGE, "tabs", "::before"))
                    self.assertIn("linear-gradient", b.js(PSEUDO_IMAGE, "promo", "::after"),
                                  "the scrim over the photo cleared")

    def test_flush(self):
        routes = {"/f.html": ("text/html; charset=utf-8", FLUSH_PAGE.encode("utf-8"))}
        for name, binary in tone.browsers():
            with self.subTest(browser=name), mn.TestServer(routes) as srv, \
                    mn.Browser(content_css=dk.stylesheet(True), prefs=tone.browser_prefs(), firefox=binary) as b:
                tone.set_scheme(b, True)
                b.navigate(srv.url("/f.html", "light.test"))
                self.start(b, True)
                for section in ("top", "info"):
                    self.assertTrue(b.wait_for(BLOCK_IS[:-1] + " === 'glass flush';", mn.WAIT_TIMEOUT,
                                               section, BLOCK),
                                    "%s: %r" % (section, b.js(BLOCK_IS, section, BLOCK)))
                    self.assertEqual(b.js(BG, section), CLEAR, section + " not see-through")
                # the card over the band: Dark Reader's opaque fill, one colour
                self.assertTrue(b.wait_for(BLOCK_IS[:-1] + " === 'solid';", mn.WAIT_TIMEOUT, "card", BLOCK),
                                "the card: %r" % b.js(BLOCK_IS, "card", BLOCK))
                self.assertEqual(tone.rgba(b.js(BG, "card"))[3], 1.0, "the card see-through")
                # a grey panel is a block (a veil); its card over its band keeps its fill too
                self.assertTrue(b.wait_for(BLOCK_IS[:-1] + " === 'veil';", mn.WAIT_TIMEOUT, "panel", BLOCK),
                                "the grey panel: %r" % b.js(BLOCK_IS, "panel", BLOCK))
                self.assertTrue(b.wait_for(BLOCK_IS[:-1] + " === 'solid';", mn.WAIT_TIMEOUT, "card2", BLOCK),
                                "the card in the panel: %r" % b.js(BLOCK_IS, "card2", BLOCK))
                # a link keeps its look; an outlined box is a card
                self.assertNotIn("flush", b.js(BLOCK_IS, "link", BLOCK) or "")
                self.assertTrue(b.wait_for(BLOCK_IS[:-1] + " === 'veil';", mn.WAIT_TIMEOUT, "outlined", BLOCK),
                                "the outlined box: %r" % b.js(BLOCK_IS, "outlined", BLOCK))


if __name__ == "__main__":
    unittest.main()
