"""Night volume limit for the lodge's outdoor Sonos speakers.

During quiet hours any outdoor speaker turned up past the limit (from the
hub, the Sonos app, Spotify, AirPlay...) is set straight back to the limit.
An input_boolean turns the limit off for one night; it resets itself when
quiet hours end.
"""

import datetime as dt

try:
    import appdaemon.plugins.hass.hassapi as hass
except ImportError:  # unit tests
    hass = None

SLACK = 0.005  # Sonos reports volume in whole percent


def parse_hm(value):
    h, m = str(value).split(":")[:2]
    return dt.time(int(h), int(m))


def in_window(now, start, end):
    """True if time-of-day `now` is inside [start, end), which may wrap midnight."""
    if start <= end:
        return start <= now < end
    return now >= start or now < end


def over_limit(volume, limit):
    return volume is not None and float(volume) > limit + SLACK


_Base = hass.Hass if hass else object


class SonosNight(_Base):
    def initialize(self):
        a = self.args
        self.start = parse_hm(a.get("start", "22:00"))
        self.end = parse_hm(a.get("end", "07:00"))
        self.limit = float(a.get("limit", 0.25))
        self.rooms = list(a["rooms"])
        self.override = a.get("override_entity")
        for r in self.rooms:
            self.listen_state(self._on_change, r["entity"], attribute="volume_level")
            self.listen_state(self._on_change, r["entity"])
        if self.override:
            self.listen_state(self._sweep_cb, self.override, new="off")
        self.run_daily(self._on_start, self.start)
        self.run_daily(self._on_end, self.end)
        self.run_every(self._sweep_cb, "now+10", 60)
        self.register_endpoint(self._endpoint, "sonos_night")
        self.log("initialized: %s-%s, limit %d%%, %s" % (
            self.start.strftime("%H:%M"), self.end.strftime("%H:%M"),
            round(self.limit * 100), ", ".join(r["name"] for r in self.rooms)))

    # ------------------------------------------------------------ state
    def in_quiet_hours(self):
        return in_window(self.time(), self.start, self.end)

    def overridden(self):
        return bool(self.override) and self.get_state(self.override) == "on"

    def active(self):
        return self.in_quiet_hours() and not self.overridden()

    # ------------------------------------------------------------ enforcement
    def _clamp(self, entity, why):
        vol = self.get_state(entity, attribute="volume_level")
        if not over_limit(vol, self.limit):
            return
        self.log("%s: %d%% -> %d%% (%s)" % (
            entity, round(float(vol) * 100), round(self.limit * 100), why))
        self.call_service("media_player/volume_set", entity_id=entity,
                          volume_level=self.limit)

    def _sweep(self, why):
        if not self.active():
            return
        for r in self.rooms:
            self._clamp(r["entity"], why)

    def _on_change(self, entity, attribute, old, new, kwargs):
        if self.active():
            self._clamp(entity, "changed")

    def _sweep_cb(self, *args, **kwargs):
        self._sweep("sweep")

    def _on_start(self, kwargs):
        self._sweep("quiet hours start")

    def _on_end(self, kwargs):
        if self.overridden():
            self.log("quiet hours over, re-arming the night limit")
            self.turn_off(self.override)

    # ------------------------------------------------------------ endpoint
    def status(self):
        return {
            "active": self.active(),
            "quiet_hours": self.in_quiet_hours(),
            "overridden": self.overridden(),
            "start": self.start.strftime("%H:%M"),
            "end": self.end.strftime("%H:%M"),
            "limit": round(self.limit * 100),
            "rooms": [r["name"] for r in self.rooms],
        }

    def _endpoint(self, data, kwargs):
        return self.status(), 200
