# appdaemon-sonos-night

AppDaemon app that limits the volume of the Black Diamond Lodge's outdoor
Sonos speakers (Top Deck, Hot Tub, Lower Deck) during quiet hours,
10 pm to 7 am.

Any outdoor speaker turned up past the limit (25%) is set straight back to
the limit, whatever turned it up: the hub, the Sonos app, Spotify, AirPlay.
Home Assistant pushes volume changes as they happen, so this takes about a
second. A sweep every minute and one at the start of quiet hours catch
anything missed.

`input_boolean.sonos_night_limit_override` turns the limit off for one
night. The app turns it back off when quiet hours end.

## Config (`sonos_night.yaml`)

| key | meaning |
|---|---|
| `start`, `end` | quiet hours, `HH:MM` AppDaemon local time; may wrap midnight |
| `limit` | 0..1 |
| `rooms` | list of `{entity, name}`: HA media player and its Sonos room name |
| `override_entity` | input_boolean; on = no limit tonight |

## Endpoint

`GET`/`POST http://<appdaemon>:5050/api/appdaemon/sonos_night` returns the
status, read-only. The hub's Music page uses it to show the night limit:

```json
{"active": true, "quiet_hours": true, "overridden": false,
 "start": "22:00", "end": "07:00", "limit": 25,
 "rooms": ["Top Deck", "Hot Tub", "Lower Deck"]}
```

## Install

Copy `sonos_night.py` and `sonos_night.yaml` to
`conf/apps/sonos_night/` and merge `install/logs.yaml` into the `logs:`
section of `appdaemon.yaml` (or use `install_app.py` from
appdaemon-base). The override input_boolean must exist before AppDaemon
starts, or AppDaemon won't see it until it restarts.

## Tests

```
python -m unittest discover -s tests
```
