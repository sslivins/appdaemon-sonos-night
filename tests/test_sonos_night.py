import datetime as dt
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sonos_night  # noqa: E402
from sonos_night import SonosNight, in_window, over_limit, parse_hm  # noqa: E402

T = dt.time


class FakeApp(SonosNight):
    """SonosNight with the AppDaemon API replaced by an in-memory HA."""

    def __init__(self, now, states):
        self.now = now
        self.states = states
        self.calls = []
        self.turned_off = []
        self.logs = []
        self.args = {
            "start": "22:00", "end": "07:00", "limit": 0.25,
            "override_entity": "input_boolean.override",
            "rooms": [{"entity": "media_player.deck", "name": "Top Deck"},
                      {"entity": "media_player.tub", "name": "Hot Tub"}],
        }
        self.initialize()

    def listen_state(self, *a, **k): pass
    def run_daily(self, *a, **k): pass
    def run_every(self, *a, **k): pass
    def register_endpoint(self, *a, **k): pass
    def log(self, msg, **k): self.logs.append(msg)
    def time(self): return self.now

    def get_state(self, entity, attribute=None):
        s = self.states.get(entity)
        if attribute:
            return (s or {}).get(attribute)
        return s if isinstance(s, str) else (s or {}).get("state")

    def call_service(self, service, **data):
        self.calls.append((service, data))
        self.states[data["entity_id"]]["volume_level"] = data["volume_level"]

    def turn_off(self, entity):
        self.turned_off.append(entity)
        self.states[entity] = "off"


def household(deck=0.6, tub=0.2, override="off"):
    return {"media_player.deck": {"state": "playing", "volume_level": deck},
            "media_player.tub": {"state": "idle", "volume_level": tub},
            "input_boolean.override": override}


class Helpers(unittest.TestCase):
    def test_window_wraps_midnight(self):
        s, e = parse_hm("22:00"), parse_hm("07:00")
        self.assertTrue(in_window(T(22, 0), s, e))
        self.assertTrue(in_window(T(3, 0), s, e))
        self.assertFalse(in_window(T(7, 0), s, e))
        self.assertFalse(in_window(T(21, 59), s, e))

    def test_window_same_day(self):
        self.assertTrue(in_window(T(13, 0), T(12, 0), T(14, 0)))
        self.assertFalse(in_window(T(14, 0), T(12, 0), T(14, 0)))

    def test_over_limit_ignores_rounding_and_missing(self):
        self.assertFalse(over_limit(0.25, 0.25))
        self.assertFalse(over_limit(0.254, 0.25))
        self.assertTrue(over_limit(0.26, 0.25))
        self.assertFalse(over_limit(None, 0.25))


class Enforcement(unittest.TestCase):
    def test_turning_up_at_night_snaps_back(self):
        app = FakeApp(T(23, 30), household())
        app._on_change("media_player.deck", "volume_level", 0.2, 0.6, {})
        self.assertEqual(app.calls, [("media_player/volume_set",
                                      {"entity_id": "media_player.deck",
                                       "volume_level": 0.25})])

    def test_daytime_is_left_alone(self):
        app = FakeApp(T(15, 0), household())
        app._on_change("media_player.deck", "volume_level", 0.2, 0.6, {})
        app._sweep("sweep")
        self.assertEqual(app.calls, [])

    def test_override_disables_limit(self):
        app = FakeApp(T(23, 30), household(override="on"))
        app._sweep("sweep")
        self.assertEqual(app.calls, [])
        self.assertTrue(app.status()["overridden"])
        self.assertFalse(app.status()["active"])

    def test_quiet_hours_start_clamps_only_loud_rooms(self):
        app = FakeApp(T(22, 0), household(deck=0.6, tub=0.2))
        app._on_start({})
        self.assertEqual([c[1]["entity_id"] for c in app.calls], ["media_player.deck"])

    def test_unavailable_speaker_is_skipped(self):
        states = household()
        states["media_player.deck"] = {"state": "unavailable"}
        app = FakeApp(T(23, 0), states)
        app._sweep("sweep")
        self.assertEqual(app.calls, [])

    def test_end_of_quiet_hours_rearms_override(self):
        app = FakeApp(T(7, 0), household(override="on"))
        app._on_end({})
        self.assertEqual(app.turned_off, ["input_boolean.override"])

    def test_status_payload(self):
        app = FakeApp(T(23, 0), household())
        self.assertEqual(app.status(), {
            "active": True, "quiet_hours": True, "overridden": False,
            "start": "22:00", "end": "07:00", "limit": 25,
            "rooms": ["Top Deck", "Hot Tub"]})


if __name__ == "__main__":
    unittest.main()
