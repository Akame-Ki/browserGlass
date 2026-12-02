"""privacy.resistFingerprinting: pages always get the light colour scheme.

LibreWolf turns it on by default (librewolf.cfg defaultPref), so on a fresh
LibreWolf the darkening colours (under prefers-color-scheme: dark) never
apply and a light page sits on the dark glass. browserGlass leaves the pref
to the user: status and sync warn ("resist_fingerprinting") for each profile
that runs with it on, while the glass is active with pages transparent.

Run: python3 -B -m unittest discover -s tests/py -v
"""

import json
import unittest

import test_contract
from fakehome import FakeHome, load_script

bg = load_script()
SCHEMA = test_contract.SCHEMA
DEFS = test_contract.DEFS

LW = ".config/librewolf/librewolf"
LW_LEGACY = ".librewolf"
FF = ".mozilla/firefox"
FOLDER = "a1b2c3d4.default-release"
RFP = "privacy.resistFingerprinting"
FAST = {"BG_LOCK_TIMEOUT": "0.3", "BG_POLL_INTERVAL": "0.05"}


def settings(**over):
    doc = dict(test_contract.load_json("settings-default.json"))
    doc.update({"opacityOverride": True, "opacity": 0.5}, **over)
    return doc


class RfpCase(unittest.TestCase):

    maxDiff = None

    def setUp(self):
        self.fh = FakeHome()
        self.addCleanup(self.fh.cleanup)

    def profile(self, root=LW, prefs=None, files=None):
        self.fh.make_profile(root, FOLDER, prefs=prefs or {"browser.startup.page": 3}, files=files)
        self.fh.write_profiles_ini(root, [{"name": "default-release", "path": FOLDER, "default": True}])
        return str(self.fh.resolve(root + "/" + FOLDER))


class DetectionTest(RfpCase):

    def test_librewolf_default_is_on(self):
        self.assertTrue(bg.resist_fingerprinting(self.profile(), "librewolf"))

    def test_firefox_default_is_off(self):
        self.assertFalse(bg.resist_fingerprinting(self.profile(FF), "firefox"))

    def test_user_pref(self):
        cases = [
            ("librewolf", LW, {RFP: False}, None, False),
            ("firefox", FF, {RFP: True}, None, True),
            # user.js is applied last, at startup
            ("librewolf", LW, {RFP: True}, 'user_pref("%s", false);\n' % RFP, False),
            ("firefox", FF, {RFP: False}, 'user_pref("%s", true);\n' % RFP, True),
        ]
        for family, root, prefs, userjs, expected in cases:
            with self.subTest(family=family, prefs=prefs, userjs=userjs):
                self.setUp()
                path = self.profile(root, prefs, {"user.js": userjs} if userjs else None)
                self.assertIs(bg.resist_fingerprinting(path, family), expected)

    def test_librewolf_overrides(self):
        cases = [
            # beside the profiles folder (XDG) or in it (legacy, Flatpak)
            (LW, ".config/librewolf/librewolf.overrides.cfg", 'defaultPref("%s", false);', None, False),
            (LW_LEGACY, ".librewolf/librewolf.overrides.cfg", "pref('%s', false);", None, False),
            # a user_pref still wins over a default
            (LW, ".config/librewolf/librewolf.overrides.cfg", 'defaultPref("%s", false);', {RFP: True}, True),
            # a lockPref wins over everything
            (LW, ".config/librewolf/librewolf.overrides.cfg", 'lockPref("%s", true);', {RFP: False}, True),
            (LW, ".config/librewolf/librewolf.overrides.cfg", '// defaultPref("other.pref", false);', None, True),
        ]
        for root, cfg, line, prefs, expected in cases:
            with self.subTest(cfg=cfg, line=line, prefs=prefs):
                self.setUp()
                path = self.profile(root, prefs)
                self.fh.write(cfg, (line % RFP if "%s" in line else line) + "\n")
                self.assertIs(bg.resist_fingerprinting(path, "librewolf"), expected)

    def test_never_raises(self):
        self.assertTrue(bg.resist_fingerprinting(str(self.fh.resolve(LW + "/gone")), "librewolf"))
        self.assertFalse(bg.resist_fingerprinting(str(self.fh.resolve(FF + "/gone")), "firefox"))


class CommandTest(RfpCase):

    def run_ok(self, args, spec):
        proc = self.fh.run_script(args, extra_env=FAST)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        doc = json.loads(proc.stdout)
        self.assertEqual(test_contract.validate(doc, SCHEMA[spec], DEFS), [], proc.stdout)
        return doc

    def rfp(self, doc):
        return [w for w in doc["warnings"] if w["code"] == "resist_fingerprinting"]

    def home(self, prefs=None):
        path = self.profile(prefs=prefs)
        self.fh.write(".config/niri/config.kdl", "input {\n}\n")
        self.fh.write_dms_colors()
        return bg.profile_id(path)

    def test_status_and_sync_warn(self):
        pid = self.home()
        expected = [bg.rfp_warning("librewolf", pid)]
        out = self.run_ok(["sync", "--settings", json.dumps(settings())], "sync")
        self.assertEqual(self.rfp(out), expected)
        self.assertEqual(self.rfp(self.run_ok(["status", "--json"], "status")), expected)

    def test_no_warning_once_off(self):
        self.home({RFP: False})
        out = self.run_ok(["sync", "--settings", json.dumps(settings())], "sync")
        self.assertEqual(self.rfp(out), [])
        self.assertEqual(self.rfp(self.run_ok(["status", "--json"], "status")), [])

    def test_no_warning_without_transparent_pages(self):
        self.home()
        for over in ({"pagesTransparent": False}, {"glassEnabled": False}):
            with self.subTest(over=over):
                out = self.run_ok(["sync", "--settings", json.dumps(settings(**over))], "sync")
                self.assertEqual(self.rfp(out), [])


if __name__ == "__main__":
    unittest.main()
