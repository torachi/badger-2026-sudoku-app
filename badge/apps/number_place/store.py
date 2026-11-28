"""Saved-data schema and validation (pure Python; persisted with badgeware.State).

Everything loaded from /state/number_place.json is checked here, so a damaged or
hand-edited file falls back to defaults instead of crashing the app.
"""

from board import is_grid_text

VERSION = 1
KEY = "number_place"
LEVEL_COUNT = 4

SETTINGS = (
    # key, label, default
    ("conflicts", "Show conflicts", True),
    ("auto_notes", "Auto-remove notes", True),
    ("hl_area", "Highlight row/col/box", True),
    ("hl_same", "Highlight same digit", True),
    ("timer", "Show timer", True),
)


def defaults():
    return {
        "v": VERSION,
        "settings": {key: default for key, _label, default in SETTINGS},
        "game": None,
        # per level: [start, step, k, n] -> next puzzle is (start + k * step) % n
        "order": {},
        # per level: [solved, best_ms (0 = none), total_ms]
        "stats": {},
    }


def _int(value, lo, hi):
    return isinstance(value, int) and not isinstance(value, bool) and lo <= value <= hi


def _is_hex(text, length):
    if not isinstance(text, str) or len(text) != length:
        return False
    for ch in text:
        if not ("0" <= ch <= "9" or "a" <= ch <= "f"):
            return False
    return True


def valid_game(g):
    if not isinstance(g, dict):
        return False
    p, s, val = g.get("p"), g.get("s"), g.get("val")
    if not (is_grid_text(p) and is_grid_text(s) and is_grid_text(val)):
        return False
    if "0" in s:
        return False
    for i in range(81):
        if p[i] != "0" and (p[i] != s[i] or val[i] != p[i]):
            return False
    return (
        _is_hex(g.get("notes"), 243)
        and _int(g.get("lv"), 0, LEVEL_COUNT - 1)
        and _int(g.get("cur"), 0, 80)
        and _int(g.get("mode"), 0, 1)
        and _int(g.get("ms"), 0, 1 << 40)
        and _int(g.get("hints"), 0, 81)
        and _int(g.get("miss"), 0, 100000)
    )


def sanitize(loaded):
    """Return a fully valid state dict built from whatever was loaded."""
    state = defaults()
    if not isinstance(loaded, dict) or loaded.get("v") != VERSION:
        return state
    settings = loaded.get("settings")
    if isinstance(settings, dict):
        for key, _label, _default in SETTINGS:
            if isinstance(settings.get(key), bool):
                state["settings"][key] = settings[key]
    if valid_game(loaded.get("game")):
        state["game"] = loaded["game"]
    order = loaded.get("order")
    if isinstance(order, dict):
        for lv in range(LEVEL_COUNT):
            o = order.get(str(lv))
            if isinstance(o, list) and len(o) == 4 and all(_int(x, 0, 1 << 20) for x in o) and o[3] > 0:
                state["order"][str(lv)] = list(o)
    stats = loaded.get("stats")
    if isinstance(stats, dict):
        for lv in range(LEVEL_COUNT):
            st = stats.get(str(lv))
            if isinstance(st, list) and len(st) == 3 and all(_int(x, 0, 1 << 40) for x in st):
                state["stats"][str(lv)] = list(st)
    return state


def record_win(state, level, ms, hints):
    """Update statistics; returns True when this is a new best time.

    Games finished with hints count as solved but are not eligible for best time.
    """
    st = state["stats"].get(str(level)) or [0, 0, 0]
    st[0] += 1
    st[2] += ms
    best = False
    if hints == 0 and (st[1] == 0 or ms < st[1]):
        st[1] = ms
        best = True
    state["stats"][str(level)] = st
    return best


def format_time(ms):
    s = ms // 1000
    if s >= 3600:
        return "%d:%02d:%02d" % (s // 3600, s // 60 % 60, s % 60)
    return "%02d:%02d" % (s // 60, s % 60)
