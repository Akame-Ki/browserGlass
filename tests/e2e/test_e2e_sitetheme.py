"""End-to-end: a site theme other than the DMS mode (siteTheme "light"
under a dark DMS, "dark" under a light one), in a real headless Firefox
(and LibreWolf with BG_LIBREWOLF).

    BG_E2E=1 python3 -B -m unittest discover -s tests/e2e -p 'test_e2e_sitetheme.py' -v

The browser's own theme stands for the DMS mode (ui.systemUsesDarkTheme),
the colour-scheme override is the one userjs_prefs() writes for the site
theme, the stylesheets come from chrome_css() and the content render
(liveControl and darkPages on), content.js and Dark Reader run in the page
with a stand-in `browser` whose helper says darken (as test_e2e_darken.py).
Checked, for both cases:
  - the pages get the site theme's scheme (prefers-color-scheme);
  - the chrome: the window's body tint moved off, the toolbox in the tint of
    the DMS mode, the content area (#tabbrowser-tabbox) in the tint of the
    pages' scheme;
  - a light page: always light, no Dark Reader, its tone light, see-through
    on that tint; always dark, Dark Reader darkens it;
  - always light, a page that exists only in dark: its tone dark, the dark
    glass of the tone tint on its root.
"""

import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import marionette as mn  # noqa: E402
import test_e2e_darken as dk  # noqa: E402
import test_e2e_tone as tone  # noqa: E402

bg = dk.bg

OPACITY = 0.8
PREF_SYSTEM_DARK = "ui.systemUsesDarkTheme"  # stands for the DMS mode (portal)
SETTLE = 1.0  # seconds content.js gets to darken a page it would darken
DARK_ONLY_PAGE = """<!doctype html><html><head><meta charset="utf-8"><style>
html, body {margin:0; background:rgb(16,20,24); color:rgb(235,235,235)}
</style></head><body>""" + dk.TEXT.replace("dark text on a light", "light text on a dark") + "</body></html>"
CHROME_BG = ("const out = {};"
             "for (const sel of arguments[0]) out[sel] = getComputedStyle(document.querySelector(sel)).backgroundColor;"
             "return out;")
ROOT_BG = "return getComputedStyle(document.documentElement).backgroundColor;"
TONE_IS = "return document.documentElement.getAttribute(arguments[0]) === arguments[1];"


def tint(mode, a):
    return "rgba(%d, %d, %d, %s)" % (bg.surface_rgb(None, mode) + (bg.format_number(a),))


@unittest.skipUnless(tone.E2E and tone.FIREFOX, "set BG_E2E=1 (and have a Firefox binary) to run")
class SiteThemeE2E(unittest.TestCase):

    maxDiff = None

    @classmethod
    def setUpClass(cls):
        mn.install_signal_handlers()
        cls.content_js = dk.read("content.js")
        cls.darkreader_js = dk.read("vendor/darkreader.js")

    def test_site_theme_against_the_dms_mode(self):
        routes = {"/l.html": ("text/html; charset=utf-8", dk.WRAPPED_PAGE.encode("utf-8")),
                  "/d.html": ("text/html; charset=utf-8", DARK_ONLY_PAGE.encode("utf-8"))}
        for name, binary in tone.browsers():
            for theme, system in (("light", "dark"), ("dark", "light")):
                with self.subTest(browser=name, siteTheme=theme, dms=system), mn.TestServer(routes) as srv:
                    self.check(binary, srv, theme, system)

    def check(self, binary, srv, theme, system):
        settings = bg.settings_from_json({"siteTheme": theme, "isLight": system == "light",
                                          "liveControl": True, "darkPages": True})
        scheme = dict(bg.userjs_prefs(settings, OPACITY)).get(bg.PREF_COLOR_SCHEME)
        self.assertEqual(scheme, str(bg.COLOR_SCHEME_LIGHT if theme == "light" else bg.COLOR_SCHEME_DARK))
        prefs = tone.browser_prefs()
        prefs.update({tone.PREF_SCHEME: int(scheme), PREF_SYSTEM_DARK: int(system == "dark")})
        with mn.Browser(chrome_css=bg.chrome_css(settings, OPACITY, None),
                        content_css=dk.stylesheet(True), prefs=prefs, firefox=binary) as b:
            b.navigate(srv.url("/l.html", "light.test"))
            self.assertEqual(b.js("return matchMedia('(prefers-color-scheme: dark)').matches;"), theme == "dark",
                             "the pages do not get the site theme")
            chrome = b.chrome_js(CHROME_BG, ["body", "#navigator-toolbox", "#tabbrowser-tabbox"])
            self.assertEqual(mn.alpha(chrome["body"]), 0.0, chrome)
            self.assertEqual(chrome["#navigator-toolbox"], tint(system, OPACITY), chrome)
            self.assertEqual(chrome["#tabbrowser-tabbox"], tint(theme, OPACITY), chrome)
            b.js(dk.RUN, self.content_js, self.darkreader_js, [], True)
            if theme == "dark":
                self.assertTrue(b.wait_for(dk.DARKENED), "always dark: the light page not darkened")
                return
            self.assertTrue(b.wait_for(TONE_IS, mn.WAIT_TIMEOUT, bg.ATTR_TONE, "light"), "tone not light")
            time.sleep(SETTLE)
            self.assertFalse(b.js(dk.DARKENED), "always light: Dark Reader darkened the page")
            self.assertEqual(mn.alpha(b.js(ROOT_BG)), 0.0, b.js(ROOT_BG))
            b.navigate(srv.url("/d.html", "dark.test"))
            b.js(dk.RUN, self.content_js, self.darkreader_js, [], True)
            self.assertTrue(b.wait_for(TONE_IS, mn.WAIT_TIMEOUT, bg.ATTR_TONE, "dark"), "tone not dark")
            self.assertTrue(b.wait_for("return getComputedStyle(document.documentElement).backgroundColor"
                                       " === arguments[0];", mn.WAIT_TIMEOUT, tint("dark", bg.SITES_TONE_OPACITY)),
                            "dark-only page without its dark glass: %s" % b.js(ROOT_BG))
            self.assertFalse(b.js(dk.DARKENED))


if __name__ == "__main__":
    unittest.main()
