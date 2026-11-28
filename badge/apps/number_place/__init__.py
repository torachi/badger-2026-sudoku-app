"""Number Place (a 9x9 number puzzle) for the GitHub Universe 2026 badge.

Everything can be played with the physical buttons alone (up, down, left,
right and SELECT). Holding SELECT does the job of the touch-only MENU and
BACK pads; the touch pads remain as shortcuts.

Controls (game):
* D-pad          move the cursor (hold to repeat)
* SELECT         open the number pad on an empty/editable cell
* hold SELECT    pause menu (also MENU): Undo/Redo, Hint, Check, ...
* BACK (touch)   undo (hold for redo)
Number pad:
* D-pad / SELECT pick a digit, ERASE or NOTES (pen: place and close,
                 notes: toggle and stay open)
* hold SELECT    close the pad (also BACK)
* MENU (touch)   switch pen / notes

See docs/SPEC.md in the repository for the full specification.
"""

import os
import sys
import random

APP_DIR = "/system/apps/number_place"
try:
    os.chdir(APP_DIR)
    sys.path.insert(0, APP_DIR)
except OSError:
    pass

from badgeware import State  # noqa: E402

import board as bd  # noqa: E402
import puzzles as pz  # noqa: E402
import store  # noqa: E402

badge.mode(HIRES | VSYNC)
badge.default_clear = None  # we redraw only when something changed

# --------------------------------------------------------------------------
# Look and feel
# --------------------------------------------------------------------------

C_BG = color.rgb(22, 27, 34)
C_PANEL = color.rgb(36, 43, 53)
C_PANEL_HI = color.rgb(52, 61, 74)
C_TEXT = color.rgb(230, 237, 243)
C_DIM = color.rgb(130, 140, 152)
C_ACCENT = color.rgb(64, 140, 255)
C_NOTES = color.rgb(240, 150, 40)
C_PAPER = color.rgb(247, 244, 236)
C_THIN = color.rgb(188, 182, 170)
C_THICK = color.rgb(36, 41, 47)
C_AREA = color.rgb(226, 232, 241)
C_SAME = color.rgb(190, 214, 250)
C_CURSOR = color.rgb(255, 210, 90)
C_GIVEN = color.rgb(28, 32, 38)
C_USER = color.rgb(22, 94, 214)
C_NOTE = color.rgb(96, 100, 110)
C_BAD = color.rgb(214, 40, 40)
C_BAD_BG = color.rgb(255, 214, 214)
C_GOOD = color.rgb(63, 185, 80)
C_SHADE = color.rgb(0, 0, 0, 150)

F_BIG = font.ziplock     # 11x21 digits on the board
F_NOTE = font.desert     # 5x10 pencil marks
F_UI = font.nope         # 13 px UI text
F_SMALL = font.sins      # 12 px hints
F_TITLE = font.ignore    # 28 px title

DIGITS = ("", "1", "2", "3", "4", "5", "6", "7", "8", "9")
LEVEL_NAMES = ("Easy", "Medium", "Hard", "Expert")

# Board geometry: 24 px cells, 1 px thin lines, 2 px box lines -> 230 px square.
BX, BY = 5, 5
CELL = 24
BOARD = 230
OFF = []
_p = 2
for _k in range(9):
    OFF.append(_p)
    _p += CELL + (2 if _k in (2, 5) else 1)
BOX = 3 * CELL + 2

PX, PW = 240, 76  # side panel

# Pre-measured glyph offsets so per-frame drawing does no measuring.
screen.font = F_BIG
BIG_W = [0] + [int(screen.measure_text(d)[0]) for d in DIGITS[1:]]
BIG_H = int(screen.measure_text("8")[1])
BIG_DY = (CELL - BIG_H) // 2 + 1
screen.font = F_NOTE
NOTE_W = [0] + [int(screen.measure_text(d)[0]) for d in DIGITS[1:]]

REPEAT_DELAY = 380
REPEAT_RATE = 110
LONG_PRESS = 550
SELECT_HOLD = 500  # hold SELECT this long for the "back / menu" action
SAVE_DELAY = 3000
TOAST_MS = 1600
DIRS = ((BUTTON_UP, 0, -1), (BUTTON_DOWN, 0, 1), (BUTTON_LEFT, -1, 0), (BUTTON_RIGHT, 1, 0))

# Screens
TITLE, LEVELS, PLAY, PAD, PAUSE, SETTINGS, STATS, CLEAR = range(8)

PAUSE_ITEMS = ("Resume", "Undo", "Redo", "Hint", "Check", "Fill notes", "Restart", "New game", "Settings", "Quit to title")
PAD_ERASE = 9
PAD_MODE = 10
CONFIRM_ITEMS = ("Restart", "New game")


def _seed():
    try:
        random.seed(int.from_bytes(os.urandom(4), "little"))
    except Exception:
        random.seed(badge.ticks)


_seed()


def rnd(n):
    return random.getrandbits(24) % n


# --------------------------------------------------------------------------
# Application state
# --------------------------------------------------------------------------

class App:
    def __init__(self):
        loaded = store.defaults()
        try:
            State.load(store.KEY, loaded)
        except Exception as e:  # damaged file: start fresh
            print("number_place: state load failed:", e)
        self.state = store.sanitize(loaded)
        self.settings = self.state["settings"]

        self.board = None
        self.level = 0
        self.cursor = 40
        self.mode = 0          # 0 = pen, 1 = notes
        self.elapsed = 0
        self.hints = 0
        self.mistakes = 0
        self.last_digit = 1
        self.pad_sel = 0
        self.new_best = False

        self.screen = TITLE
        self.sel = 0
        self.confirm = -1
        self.settings_back = TITLE

        self.dirty = True
        self.save_due = 0
        self.toast = ""
        self.toast_until = 0
        self.flash = None      # cells to flash after completing a unit
        self.flash_until = 0
        self.last_second = -1

        self.sel_at = -1       # SELECT tap/hold tracking
        self.sel_fired = False
        self.ok = False        # SELECT tapped (fires on release)
        self.hold = False      # SELECT held for SELECT_HOLD ms (fires once)
        self.rep_btn = None
        self.rep_at = 0
        self.back_at = -1
        self.back_fired = False
        self.back_next = 0

        g = self.state["game"]
        if g:
            self.resume_from(g)
        self.title_items = self.make_title_items()

    # -- game lifecycle ---------------------------------------------------
    def resume_from(self, g):
        try:
            self.board = bd.Board(g["p"], g["s"], g["val"], g["notes"])
        except Exception as e:
            print("number_place: saved game unusable:", e)
            self.state["game"] = None
            self.board = None
            return
        self.level = g["lv"]
        self.cursor = g["cur"]
        self.mode = g["mode"]
        self.elapsed = g["ms"]
        self.hints = g["hints"]
        self.mistakes = g["miss"]

    def new_game(self, level):
        n = pz.count(level)
        if n == 0:
            self.show_toast("Puzzle file missing")
            return
        key = str(level)
        o = self.state["order"].get(key)
        if not o or o[3] != n or o[2] >= n:
            o = [rnd(n), pz.coprime_step(n, rnd), 0, n]
        index = (o[0] + o[2] * o[1]) % n
        o[2] += 1
        self.state["order"][key] = o
        p, s = pz.load(level, index)
        p, s = pz.transform(p, s, rnd)
        self.board = bd.Board(p, s)
        self.level = level
        self.cursor = 40
        self.mode = 0
        self.elapsed = 0
        self.hints = 0
        self.mistakes = 0
        self.last_digit = 1
        self.flash = None
        self.go(PLAY)
        self.save_now()

    def game_dict(self):
        b = self.board
        return {
            "lv": self.level, "p": b.puzzle_text(), "s": b.solution_text(),
            "val": b.values_text(), "notes": b.notes_text(), "cur": self.cursor,
            "mode": self.mode, "ms": int(self.elapsed), "hints": self.hints, "miss": self.mistakes,
        }

    def save_now(self):
        self.save_due = 0
        if self.board is not None and self.screen != CLEAR:
            self.state["game"] = self.game_dict()
        try:
            State.save(store.KEY, self.state)
        except Exception as e:
            print("number_place: save failed:", e)

    def changed(self):
        """Call after any board edit: schedules a save and checks for a win."""
        self.dirty = True
        self.save_due = badge.ticks + SAVE_DELAY
        b = self.board
        if b.is_full():
            if b.is_solved():
                self.win()
            else:
                self.show_toast("Not quite right")

    def win(self):
        self.new_best = store.record_win(self.state, self.level, int(self.elapsed), self.hints)
        self.state["game"] = None
        self.go(CLEAR)
        self.save_now()
        self.title_items = self.make_title_items()

    # -- helpers ----------------------------------------------------------
    def go(self, screen_id, sel=0):
        self.screen = screen_id
        self.sel = sel
        self.confirm = -1
        self.dirty = True

    def show_toast(self, text):
        self.toast = text
        self.toast_until = badge.ticks + TOAST_MS
        self.dirty = True

    def make_title_items(self):
        items = []
        if self.state["game"]:
            items.append("Continue")
        items += ["New game", "Statistics", "Settings"]
        return items

    def nav(self):
        """D-pad with auto-repeat. Returns (dx, dy) or None."""
        now = badge.ticks
        for b, dx, dy in DIRS:
            if badge.pressed(b):
                self.rep_btn = b
                self.rep_at = now + REPEAT_DELAY
                return dx, dy
        b = self.rep_btn
        if b is not None:
            if not badge.held(b):
                self.rep_btn = None
            elif now >= self.rep_at:
                self.rep_at = now + REPEAT_RATE
                for bb, dx, dy in DIRS:
                    if bb == b:
                        return dx, dy
        return None

    def menu_nav(self, count):
        d = self.nav()
        if d and d[1]:
            self.sel = (self.sel + d[1]) % count
            self.confirm = -1
            self.dirty = True

    def select_events(self):
        """Split SELECT into a tap (on release) and a hold (fires once while held)."""
        now = badge.ticks
        self.ok = False
        self.hold = False
        if badge.pressed(BUTTON_SELECT):
            self.sel_at = now
            self.sel_fired = False
        elif self.sel_at >= 0:
            if badge.held(BUTTON_SELECT):
                if not self.sel_fired and now - self.sel_at >= SELECT_HOLD:
                    self.sel_fired = True
                    self.hold = True
                    self.dirty = True
            else:
                self.ok = not self.sel_fired
                self.sel_at = -1

    def back(self):
        return self.hold or badge.pressed(BUTTON_BACK)

    # -- per-frame --------------------------------------------------------
    def update(self):
        now = badge.ticks
        self.select_events()
        s = self.screen
        if s == PLAY:
            self.update_play()
        elif s == PAD:
            self.update_pad()
        elif s == TITLE:
            self.update_title()
        elif s == LEVELS:
            self.update_levels()
        elif s == PAUSE:
            self.update_pause()
        elif s == SETTINGS:
            self.update_settings()
        elif s == STATS:
            if self.back() or self.ok:
                self.go(TITLE, self.title_items.index("Statistics"))
        elif s == CLEAR:
            self.update_clear()

        if self.screen in (PLAY, PAD):
            dt = badge.ticks_delta
            self.elapsed += dt if dt < 500 else 500
            sec = int(self.elapsed) // 1000
            if sec != self.last_second:
                self.last_second = sec
                if self.settings["timer"]:
                    self.dirty = True

        if self.toast and now >= self.toast_until:
            self.toast = ""
            self.dirty = True
        if self.flash and now >= self.flash_until:
            self.flash = None
            self.dirty = True
        if self.save_due and now >= self.save_due:
            self.save_now()

        if self.dirty:
            self.dirty = False
            draw(self)

    def update_play(self):
        b = self.board
        d = self.nav()
        if d:
            x = (self.cursor % 9 + d[0]) % 9
            y = (self.cursor // 9 + d[1]) % 9
            self.cursor = y * 9 + x
            self.dirty = True
        if self.ok and not b.is_given(self.cursor):
            v = b.values[self.cursor]
            self.pad_sel = (v or self.last_digit) - 1
            self.go(PAD)
        if self.hold or badge.pressed(BUTTON_MENU):
            self.save_now()
            self.go(PAUSE)
            return
        self.handle_back()

    def handle_back(self):
        """BACK: tap = undo, hold = redo (repeating)."""
        now = badge.ticks
        b = self.board
        if badge.pressed(BUTTON_BACK):
            self.back_at = now
            self.back_fired = False
        elif self.back_at >= 0:
            if badge.held(BUTTON_BACK):
                if now - self.back_at >= LONG_PRESS and (not self.back_fired or now >= self.back_next):
                    first = not self.back_fired
                    i = b.redo()
                    self.back_fired = True
                    self.back_next = now + 300
                    if i >= 0:
                        self.cursor = i
                        self.changed()
                    elif first:
                        self.show_toast("Nothing to redo")
            else:
                if not self.back_fired:
                    i = b.undo()
                    if i >= 0:
                        self.cursor = i
                        self.changed()
                    else:
                        self.show_toast("Nothing to undo")
                self.back_at = -1

    def update_pad(self):
        b = self.board
        d = self.nav()
        if d:
            sel = self.pad_sel
            if sel >= PAD_ERASE:
                # bottom rows: ERASE, then NOTES; left/right do nothing there
                if d[1] < 0:
                    sel = 7 if sel == PAD_ERASE else PAD_ERASE
                elif d[1] > 0:
                    sel = PAD_MODE if sel == PAD_ERASE else 1
            else:
                x, y = sel % 3, sel // 3
                if d[0]:
                    x = (x + d[0]) % 3
                    sel = y * 3 + x
                elif d[1] > 0:
                    sel = PAD_ERASE if y == 2 else sel + 3
                elif d[1] < 0:
                    sel = PAD_MODE if y == 0 else sel - 3
            self.pad_sel = sel
            self.dirty = True
        if badge.pressed(BUTTON_MENU) or (self.ok and self.pad_sel == PAD_MODE):
            self.mode ^= 1
            self.dirty = True
            self.save_due = badge.ticks + SAVE_DELAY
            return
        if self.back():
            self.go(PLAY)
            return
        if self.ok:
            i = self.cursor
            if self.pad_sel == PAD_ERASE:
                if b.erase(i):
                    self.changed()
                self.go(PLAY)
                return
            digit = self.pad_sel + 1
            self.last_digit = digit
            if self.mode == 1:
                if b.values[i]:
                    self.show_toast("Erase the digit first")
                elif b.toggle_note(i, digit):
                    self.changed()
                return
            if b.set_value(i, digit, self.settings["auto_notes"]):
                self.go(PLAY)
                self.flash_units(i)
                self.changed()
            else:
                self.go(PLAY)

    def flash_units(self, i):
        """Briefly highlight any row, column or box that this move completed."""
        b = self.board
        if not b.values[i]:
            return
        r, c = divmod(i, 9)
        br, bc = r - r % 3, c - c % 3
        units = (
            [r * 9 + k for k in range(9)],
            [k * 9 + c for k in range(9)],
            [(br + k // 3) * 9 + bc + k % 3 for k in range(9)],
        )
        cells = set()
        for u in units:
            ok = True
            for j in u:
                if b.values[j] != b.solution[j]:
                    ok = False
                    break
            if ok:
                cells.update(u)
        if cells:
            self.flash = cells
            self.flash_until = badge.ticks + 450

    def update_title(self):
        items = self.title_items
        self.menu_nav(len(items))
        if self.ok:
            item = items[self.sel]
            if item == "Continue" and self.board is not None:
                self.go(PLAY)
            elif item == "New game":
                self.go(LEVELS, self.level)
            elif item == "Statistics":
                self.go(STATS)
            elif item == "Settings":
                self.settings_back = TITLE
                self.go(SETTINGS)

    def update_levels(self):
        self.menu_nav(4)
        if self.ok:
            self.new_game(self.sel)
        elif self.back():
            self.go(TITLE, self.title_items.index("New game"))

    def update_pause(self):
        self.menu_nav(len(PAUSE_ITEMS))
        if self.back() or badge.pressed(BUTTON_MENU):
            self.go(PLAY)
            return
        if not self.ok:
            return
        item = PAUSE_ITEMS[self.sel]
        b = self.board
        if item in CONFIRM_ITEMS and self.confirm != self.sel:
            self.confirm = self.sel
            self.dirty = True
            return
        if item == "Resume":
            self.go(PLAY)
        elif item in ("Undo", "Redo"):
            i = b.undo() if item == "Undo" else b.redo()
            if i >= 0:
                self.cursor = i
                self.changed()
                self.dirty = True
            else:
                self.show_toast("Nothing to " + item.lower())
            # stay in the menu so several steps can be undone in a row
        elif item == "Hint":
            i = self.cursor
            if b.is_given(i) or b.values[i] == b.solution[i]:
                i = b.first_unsolved(i)
            if i >= 0 and b.reveal(i):
                self.hints += 1
                self.cursor = i
                self.go(PLAY)
                self.flash_units(i)
                self.changed()
            else:
                self.go(PLAY)
        elif item == "Check":
            n = b.check()
            self.mistakes += n
            self.go(PLAY)
            self.show_toast("No mistakes" if n == 0 else ("%d wrong" % n))
            self.save_due = badge.ticks + SAVE_DELAY
        elif item == "Fill notes":
            if b.fill_notes():
                self.changed()
            self.go(PLAY)
            self.show_toast("Notes filled")
        elif item == "Restart":
            b.restart()
            self.elapsed = 0
            self.hints = 0
            self.mistakes = 0
            self.go(PLAY)
            self.changed()
        elif item == "New game":
            self.go(LEVELS, self.level)
        elif item == "Settings":
            self.settings_back = PAUSE
            self.go(SETTINGS)
        elif item == "Quit to title":
            self.save_now()
            self.title_items = self.make_title_items()
            self.go(TITLE, 0)

    def update_settings(self):
        n = len(store.SETTINGS)
        self.menu_nav(n)
        if self.ok:
            key = store.SETTINGS[self.sel][0]
            self.settings[key] = not self.settings[key]
            self.dirty = True
            self.save_due = badge.ticks + 500
        elif self.back():
            back = self.settings_back
            if back == PAUSE:
                self.go(PAUSE, PAUSE_ITEMS.index("Settings"))
            else:
                self.go(TITLE, self.title_items.index("Settings"))

    def update_clear(self):
        if self.ok:
            self.new_game(self.level)
        elif self.back():
            self.board = None
            self.title_items = self.make_title_items()
            self.go(TITLE, 0)


# --------------------------------------------------------------------------
# Drawing
# --------------------------------------------------------------------------

def text(s, x, y, f, pen):
    screen.font = f
    screen.pen = pen
    screen.text(s, x, y)


def text_c(s, cx, y, f, pen):
    screen.font = f
    w = screen.measure_text(s)[0]
    screen.pen = pen
    screen.text(s, int(cx - w / 2), y)


def text_r(s, rx, y, f, pen):
    screen.font = f
    w = screen.measure_text(s)[0]
    screen.pen = pen
    screen.text(s, int(rx - w), y)


def rrect(x, y, w, h, r, pen):
    screen.pen = pen
    screen.shape(shape.rounded_rectangle(x, y, w, h, r))


def draw(app):
    s = app.screen
    if s in (PLAY, PAD, CLEAR):
        draw_board(app)
        draw_panel(app)
        if s == CLEAR:
            draw_clear(app)
    else:
        screen.pen = C_BG
        screen.rectangle(0, 0, 320, 240)
        if s == TITLE:
            draw_title(app)
        elif s == LEVELS:
            draw_levels(app)
        elif s == PAUSE:
            draw_pause(app)
        elif s == SETTINGS:
            draw_settings(app)
        elif s == STATS:
            draw_stats(app)
    if app.toast:
        screen.font = F_UI
        w = int(screen.measure_text(app.toast)[0]) + 20
        x = BX + (BOARD - w) // 2
        rrect(x, 200, w, 24, 6, C_THICK)
        text_c(app.toast, BX + BOARD // 2, 205, F_UI, C_TEXT)


def draw_board(app):
    b = app.board
    st = app.settings
    cur = app.cursor
    cr, cc = divmod(cur, 9)
    cb = (cr // 3) * 3 + cc // 3
    cv = b.values[cur] if st["hl_same"] else 0
    hl_area = st["hl_area"]
    show_conf = st["conflicts"]
    flash = app.flash
    values = b.values
    notes = b.notes
    given = b.given

    screen.pen = C_BG
    screen.rectangle(0, 0, PX - 2, 240)
    screen.pen = C_THICK
    screen.rectangle(BX, BY, BOARD, BOARD)
    screen.pen = C_THIN
    for br in range(3):
        for bc in range(3):
            screen.rectangle(BX + OFF[bc * 3], BY + OFF[br * 3], BOX, BOX)

    for i in range(81):
        r, c = divmod(i, 9)
        x = BX + OFF[c]
        y = BY + OFF[r]
        v = values[i]
        bad = b.wrong[i]
        conflict = show_conf and b.conflicts[i]
        if i == cur:
            bg = C_CURSOR
        elif flash and i in flash:
            bg = C_SAME
        elif bad:
            bg = C_BAD_BG
        elif cv and v == cv:
            bg = C_SAME
        elif hl_area and (r == cr or c == cc or (r // 3) * 3 + c // 3 == cb):
            bg = C_AREA
        else:
            bg = C_PAPER
        screen.pen = bg
        screen.rectangle(x, y, CELL, CELL)
        if v:
            if bad or conflict:
                pen = C_BAD
            elif given[i]:
                pen = C_GIVEN
            else:
                pen = C_USER
            screen.font = F_BIG
            screen.pen = pen
            screen.text(DIGITS[v], x + (CELL - BIG_W[v]) // 2 + 1, y + BIG_DY)
            if conflict:
                screen.rectangle(x + 6, y + CELL - 4, CELL - 12, 2)
        else:
            m = notes[i]
            if m:
                screen.font = F_NOTE
                for d in range(1, 10):
                    if m & (1 << (d - 1)):
                        k = d - 1
                        screen.pen = C_USER if d == cv else C_NOTE
                        screen.text(DIGITS[d], x + 1 + (k % 3) * 8 + (8 - NOTE_W[d]) // 2, y + (k // 3) * 8 - 1)


def draw_panel(app):
    screen.pen = C_BG
    screen.rectangle(PX - 2, 0, 320 - PX + 2, 240)
    if app.screen == PAD:
        draw_pad(app)
    else:
        draw_info(app)


def mode_pill(app, y):
    notes = app.mode == 1
    rrect(PX, y, PW, 20, 6, C_NOTES if notes else C_ACCENT)
    text_c("NOTES" if notes else "PEN", PX + PW // 2, y + 3, F_UI, C_BG if notes else C_TEXT)


def draw_info(app):
    b = app.board
    cx = PX + PW // 2
    text_c(LEVEL_NAMES[app.level].upper(), cx, 6, F_SMALL, C_DIM)
    if app.settings["timer"]:
        text_c(store.format_time(int(app.elapsed)), cx, 20, F_BIG, C_TEXT)
    mode_pill(app, 48)
    # remaining count per digit
    for d in range(1, 10):
        k = d - 1
        x = PX + (k % 3) * 26
        y = 76 + (k // 3) * 26
        left = b.remaining(d)
        rrect(x, y, 24, 24, 4, C_PANEL)
        text_c(DIGITS[d], x + 12, y + 3, F_UI, C_DIM if left <= 0 else C_TEXT)
        if left > 0:
            screen.pen = C_ACCENT
            for n in range(left):
                screen.rectangle(x + 3 + (n % 9) * 2, y + 20, 1, 2)
    text("Hints", PX, 160, F_SMALL, C_DIM)
    text_r(str(app.hints), PX + PW, 160, F_SMALL, C_TEXT)
    text("Errors", PX, 174, F_SMALL, C_DIM)
    text_r(str(app.mistakes), PX + PW, 174, F_SMALL, C_TEXT)
    text("SELECT  pad", PX, 200, F_SMALL, C_DIM)
    text("hold    menu", PX, 214, F_SMALL, C_DIM)


def draw_pad(app):
    b = app.board
    i = app.cursor
    notes = b.notes[i] if not b.values[i] else 0
    mode_pill(app, 6)
    text_c(LEVEL_NAMES[app.level].upper(), PX + PW // 2, 29, F_SMALL, C_DIM)
    for k in range(9):
        d = k + 1
        x = PX + (k % 3) * 26
        y = 46 + (k // 3) * 26
        selected = app.pad_sel == k
        on = app.mode == 1 and notes & (1 << k)
        if selected:
            bg = C_NOTES if app.mode == 1 else C_ACCENT
        elif on:
            bg = C_PANEL_HI
        else:
            bg = C_PANEL
        rrect(x, y, 24, 24, 4, bg)
        if on and not selected:
            screen.pen = C_NOTES
            screen.rectangle(x + 4, y + 20, 16, 2)
        pen = C_BG if selected and app.mode == 1 else (C_DIM if b.remaining(d) <= 0 and not selected else C_TEXT)
        text_c(DIGITS[d], x + 12, y + 2, F_BIG, pen)
    sel = app.pad_sel == PAD_ERASE
    rrect(PX, 126, PW, 22, 4, C_BAD if sel else C_PANEL)
    text_c("ERASE", PX + PW // 2, 130, F_UI, C_TEXT)
    sel = app.pad_sel == PAD_MODE
    notes_on = app.mode == 1
    rrect(PX, 152, PW, 22, 4, C_ACCENT if sel else (C_PANEL_HI if notes_on else C_PANEL))
    if notes_on and not sel:
        screen.pen = C_NOTES
        screen.rectangle(PX + 4, 170, PW - 8, 2)
    text_c("NOTES ON" if notes_on else "NOTES OFF", PX + PW // 2, 156, F_UI, C_TEXT)
    text("SELECT  ok", PX, 200, F_SMALL, C_DIM)
    text("hold    close", PX, 214, F_SMALL, C_DIM)


def menu_list(items, sel, y0, step, x=60, w=200, confirm=-1, values=None):
    hh = step - 4 if step - 4 < 24 else 24
    ty = (hh - 13) // 2 + 1
    for k, item in enumerate(items):
        y = y0 + k * step
        if k == sel:
            rrect(x, y, w, hh, 5, C_BAD if k == confirm else C_ACCENT)
        label = item
        if k == confirm:
            label = item + "? Press again"
        text(label, x + 10, y + ty, F_UI, C_TEXT if k == sel else C_DIM)
        if values is not None:
            text_r(values[k], x + w - 10, y + ty, F_UI, C_TEXT if k == sel else C_DIM)


def draw_logo(cx, y, scale=2):
    """The app icon (a white "#", same geometry as icon.png) drawn at ``scale``."""
    left = cx - 12 * scale
    screen.pen = color.rgb(255, 255, 255)
    for k in (7, 14):
        screen.rectangle(left + k * scale, y + 2 * scale, 3 * scale, 20 * scale)
        screen.rectangle(left + 2 * scale, y + k * scale, 20 * scale, 3 * scale)


def draw_title(app):
    draw_logo(160, 14)
    text_c("NUMBER PLACE", 160, 70, F_TITLE, C_TEXT)
    menu_list(app.title_items, app.sel, 116, 26, x=80, w=160)
    text_c("SELECT choose", 160, 222, F_SMALL, C_DIM)


def draw_levels(app):
    text_c("New game", 160, 14, F_UI, C_TEXT)
    vals = []
    for lv in range(4):
        st = app.state["stats"].get(str(lv))
        vals.append(store.format_time(st[1]) if st and st[1] else "--:--")
    menu_list(LEVEL_NAMES, app.sel, 56, 34, x=50, w=220, values=vals)
    text_c("Best times without hints", 160, 196, F_SMALL, C_DIM)
    text_c("SELECT start   hold SELECT back", 160, 222, F_SMALL, C_DIM)


def draw_pause(app):
    text_c("Paused", 160, 8, F_UI, C_TEXT)
    sub = LEVEL_NAMES[app.level] + "  " + store.format_time(int(app.elapsed))
    text_c(sub, 160, 26, F_SMALL, C_DIM)
    menu_list(PAUSE_ITEMS, app.sel, 42, 18, x=60, w=200, confirm=app.confirm)
    text_c("SELECT choose   hold SELECT resume", 160, 226, F_SMALL, C_DIM)


def draw_settings(app):
    text_c("Settings", 160, 14, F_UI, C_TEXT)
    labels = [label for _k, label, _d in store.SETTINGS]
    vals = ["On" if app.settings[k] else "Off" for k, _l, _d in store.SETTINGS]
    menu_list(labels, app.sel, 56, 28, x=30, w=260, values=vals)
    text_c("SELECT toggle   hold SELECT back", 160, 222, F_SMALL, C_DIM)


def draw_stats(app):
    text_c("Statistics", 160, 14, F_UI, C_TEXT)
    text("Level", 30, 50, F_SMALL, C_DIM)
    text_r("Solved", 150, 50, F_SMALL, C_DIM)
    text_r("Best", 215, 50, F_SMALL, C_DIM)
    text_r("Average", 290, 50, F_SMALL, C_DIM)
    for lv in range(4):
        y = 76 + lv * 28
        st = app.state["stats"].get(str(lv)) or [0, 0, 0]
        text(LEVEL_NAMES[lv], 30, y, F_UI, C_TEXT)
        text_r(str(st[0]), 150, y, F_UI, C_TEXT)
        text_r(store.format_time(st[1]) if st[1] else "--:--", 215, y, F_UI, C_TEXT)
        text_r(store.format_time(st[2] // st[0]) if st[0] else "--:--", 290, y, F_UI, C_TEXT)
    text_c("SELECT back", 160, 222, F_SMALL, C_DIM)


def draw_clear(app):
    x, y, w, h = 30, 60, 180, 112
    rrect(x, y, w, h, 8, C_THICK)
    cx = x + w // 2
    text_c("Solved!", cx, y + 8, F_BIG, C_GOOD)
    text_c(LEVEL_NAMES[app.level] + "  " + store.format_time(int(app.elapsed)), cx, y + 36, F_UI, C_TEXT)
    info = "Hints %d   Errors %d" % (app.hints, app.mistakes)
    text_c(info, cx, y + 54, F_SMALL, C_DIM)
    if app.new_best:
        text_c("New best time!", cx, y + 70, F_UI, C_CURSOR)
    text_c("SELECT next   hold title", cx, y + 92, F_SMALL, C_DIM)
    # side panel: summary instead of the pad
    screen.pen = C_BG
    screen.rectangle(PX - 2, 0, 320 - PX + 2, 240)
    text_c("WELL", PX + PW // 2, 90, F_UI, C_TEXT)
    text_c("DONE", PX + PW // 2, 108, F_UI, C_TEXT)


# --------------------------------------------------------------------------
# Start-up and exit
# --------------------------------------------------------------------------

app = App()


def on_exit():
    """Save before leaving (HOME). Called by the HOME handler and the simulator."""
    if app.board is not None and app.screen != CLEAR:
        app.save_now()
    elif app.save_due:
        app.save_now()


def _home_pressed(_pin):
    on_exit()
    reset()


try:
    import machine
    machine.Pin.board.BUTTON_HOME.irq(trigger=machine.Pin.IRQ_FALLING, handler=_home_pressed)
except Exception as e:  # simulator or firmware without the alias
    print("number_place: HOME hook unavailable:", e)


def update():
    app.update()


run(update)
