# Number Place

Solve 9x9 number place puzzles at four difficulty levels, with pencil notes, undo and auto-save.

## Usage

Choose **New game** and a difficulty (Easy, Medium, Hard or Expert). Fill every row, column and 3x3 box with the digits 1 to 9.

Everything works with the physical buttons alone (up, down, left, right and SELECT). The BACK and MENU touch pads add shortcuts.

| Button | On the board | In the number pad |
| --- | --- | --- |
| D-pad | Move the cursor (hold to repeat) | Choose a digit, ERASE or NOTES |
| SELECT (tap) | Open the number pad | Pen: place the digit. Notes: toggle the pencil mark. NOTES: switch pen/notes |
| SELECT (hold) | Pause menu | Close the pad |
| BACK (touch) | Undo (hold to redo) | Close the pad |
| MENU (touch) | Pause menu | Switch between pen and notes |
| HOME | Save and return to the launcher | Save and return to the launcher |

- The pad opens on the digit you used last, so placing the same digit again takes two taps.
- The pause menu has **Undo** and **Redo** (it stays open, so you can step back several moves), plus **Hint**, **Check**, **Fill notes**, **Restart**, **New game** and **Settings**. Restart and New game ask you to press SELECT twice.
- In other menus, hold SELECT to go back.
- Placing a digit removes it from the notes in the same row, column and box (can be turned off in Settings).
- Clashing digits are shown in red. **Check** marks wrong entries; **Hint** fills in one correct digit.
- Your game is saved automatically and resumes from **Continue**. Best times (without hints) and solve counts appear under **Statistics**.

No extra hardware, Wi-Fi or `secrets.py` settings are needed.

## Puzzles

The app ships 300 puzzles per level in `assets/`, generated offline by `tools/gen_puzzles.py` in the source repository. Each puzzle has a single solution and can be solved without guessing; the level is set by the hardest solving technique it needs. Every game also shuffles digits, rows and columns, so repeated puzzles look different.
