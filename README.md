# Suikoden V Editor

**🌐 Open the editor → https://thesparda.github.io/Suikoden-5-Editor/web/**

A **browser-based save and ISO editor for Suikoden V (PS2)**. No install, no Python, no
localhost server, nothing uploaded. The page runs this repository's own verified Python
engine inside [Pyodide](https://pyodide.org), reads your files straight off your device,
and writes the edited bytes back to you.

The repo ships **no game ROM, ISO, save or story assets**. Bring your own legally obtained
copy.

> 💬 **Feature requests and support:** the Toran Castle Discord,
> https://discord.gg/KesHMX5P2Z

> 🖥️ The desktop editor was retired after v1.20.7 and removed from this repo; its final
> frozen build lives at the `v1.20.7` tag. The web editor is the only version now. See
> [The desktop editor](#the-desktop-editor-retired).

Current release: **v1.28.0**.

> 📖 **Field reference:** [`docs/editing-guide.md`](docs/editing-guide.md): what every
> editable value means, its scale and its limits, table by table, plus the ISO offsets if
> you'd rather work in a hex editor.

## Two modes

| | **Save editor** | **ISO / disc editor** |
|---|---|---|
| What it edits | A real PS2 save: your current playthrough | The game disc's own data and code: applies to a **new game** |
| Where it runs | Everywhere, phones included | Full in-place writing on desktop Chromium (Chrome / Edge / Brave / Opera); elsewhere you can still open, edit and export a `.s5mod` recipe |
| Formats | `.ps2` `.mc2` `.mcd` `.bin` memory cards, `.psu`, `.xps` / `.sps`, `.cbs` | `.iso` (also `.bin` / `.img`) |
| Regions | NTSC-U, PAL, NTSC-J | NTSC-U (`SLUS-21291`) and PAL (`SLES-54087`), auto-detected from the serial |
| Output | Overwrite in place, download a copy, or Web Share it (Android) | Only the changed byte runs written into the 4 GB file in place, or a `.s5mod` recipe |

Every editable field was reverse-engineered and **verified**: against public stat guides,
the game's own data tables, and (for saves and for the code-level features) the game's
disassembly. Anything that could not be confirmed is shown read-only or left out rather
than guessed.

## Quick start

1. Open **https://thesparda.github.io/Suikoden-5-Editor/web/**. First load fetches a few MB
   of Pyodide; after that it is cached and works offline.
2. Pick a mode at the top: **Save Editor** or **ISO Editor**.
3. **Save mode:** drop a save file in, or **Choose file…**. Every save on a memory card is
   listed. Edit, press **Save**, confirm the review list.
4. **ISO mode:** **Choose ISO…**. The serial is checked and the region is shown. Edit across
   the tabs, press **Save**, confirm the review list. On desktop Chromium the ISO is
   rewritten in place; elsewhere you get a `.s5mod` recipe to apply later.
5. A **↻ Last opened** chip re-opens the file you used last (for the ISO it remembers the
   file handle, never the 4 GB of bytes).

> ISO edits change the game's **base data**, so they take effect on a **new game**. To
> change a playthrough you already started, use the Save editor. Use real in-game saves,
> not emulator save states. Keep your original file until the edited one has loaded in-game.

## Save editor

Opens a PS2 save, edits it, and writes the edited copy back. `.cbs` (CodeBreaker) is
transparently decrypted and re-encrypted; `.xps` / `.sps` (SharkPort / X-Port) are patched
in place; memory-card **ECC is recomputed** on every card write.

The save layout was reverse-engineered from the game itself. The save file is a verbatim
image of the game's save RAM, and disassembling the save routines proved there is **no body
checksum** (the game validates three fixed header values only), so field edits are safe.

**Per save slot:**

- **Names**: hero name, castle name, **army name** (up to 15 characters). The hero and
  castle names are each stored twice and the editor writes both copies, because updating
  only one makes the game disagree with itself about your own name.
- **Resources**: **Potch** (up to 99,999,999) and **Party SP** (up to 999,999), each with a
  one-tap **Max**.
- **New Game Plus**: marks the save as a New Game Plus run. On load, the game's
  carry-over build resets the party and character levels to the New Game Plus opening state.
  Potch and your position carry over unchanged, and the faster dash tier is
  part of that state.
- **Active party**: the 6 battle slots and 4 entourage slots, picked from that save's own
  recruited roster (unrecruited characters are listed last and labelled unavailable). The
  hero's own slot is locked because he always stays in the party. Putting one character
  in two slots raises a warning rather than blocking you.
- **Level and playtime** are shown read-only, as the save-select screen reports them.

**Characters panel**, for any of the 120 characters:

- **Level** (1 to 99). A **Recruited** toggle writes the game's own status record
  (see the Recruitment panel).
- **Equipped armor**: Helm, Armor, Gloves, Boots **and Accessory**, picked by name.
- **Equipped runes**: Head, Right hand, Left hand, using the full **92-rune name table**
  extracted from the ISO (verified against innate runes: Zerase = Star, the Prince = Dawn).
- **Equipped battle-skill slots**: the two active slots.
- **All 48 skill ranks** (None through SS). Support skills (Cook, Forge, Tutor and the rest)
  use the same scale as their fixed in-game grades.

**Recruitment panel**: the 108 Stars as a searchable roster, with a live recruited
counter and a name filter. Each character's status is read from the game's own status
record (in party / recruited / not recruited). The real record is the status word (an
earlier version wrote a different field that turned out not to be it). Writing it was
proven on a roster screen in both directions. Every row of the panel carries the same
per-character Recruited toggle as the Characters panel (0x0302 recruits, 0x0100
unrecruits; a character in the party cannot be unrecruited, and a character with no
record in the save yet cannot be recruited).
Clicking a character in the panel still opens their recruitment guide entry.

Verified by an automated suite: full write, read-back round-trips of every field on every
supported format (79 checks, NTSC-U and PAL).

## ISO / disc editor

Nineteen tabs, all driving the same verified engine. Every field write goes straight into
the working copy, is highlighted as dirty, is listed in the review-before-save dialog, and
can be reverted individually (↺) or undone as a whole (Ctrl+Z / Ctrl+Y, 300 steps).

### Characters

Per character, indexed by the in-game roster:

- **Stats and growths**: base HP, Attack, Technique, Magic, Evasion, PDF, MDF, Speed, Luck,
  plus each stat's growth. Growth is the average gain per level: on a level up each stat
  gains its growth plus a random -1, 0 or +1, rolled per stat.
- **Affinities**: elemental affinity grade (None, E, D, C, B, A, S) for all 14 elements
  (Sun, Fire, Lightning, Wind, Water, Earth, Star, Sound, Holy, Dark, Slash, Thrust, Punch,
  Shoot).
- **Equipable skills**: the maximum rank (None through SS) this character can equip each of
  the 48 skills at, with one-click presets for **Max all (SS)**, **All S** and **Clear**.
- **Weapon growth**: attack power at each of the 16 sharpen levels.
- **Starting equipment**: Head, Body, Arm, Feet armor for a new game.
- **Starting items**: up to four held items or accessories a unit begins with.

### Gear

Five slots (Head, Body, Arm, Foot, Accessory) with English item names, verified against the
Armor List guide: DEF, buy and sell price, weight **Type** plus its SPD penalty, stat
bonuses, proc effects (auto-heal, drain, counter and so on), and **per-element ATK and DEF**
for all 14 elements.

You can also **rename any piece of gear and rewrite its description** (English only; the
other four languages share a packed pool that cannot be relocated safely). Both are capped
to what the disc record actually has room for, with a live character counter. The cap is
computed per record rather than assumed, because 15 of 219 armor records genuinely hold data
immediately after the description.

### Sets

The 9 armor sets (Fish, Prosperity, Pale Moon, Destiny, Guardian, Classic, Samurai,
Windspun, Sun) with their completion bonuses fully editable. Set bonuses live in **code**,
not in a data table, so this panel edits the game's own handlers:

- **Members**: swap any of the five slots (Head, Body, Arm, Foot, **Accessory**) for any
  other item, so a set can be built out of whatever gear you like. Each member's description
  is editable alongside it.
- **Bonus magnitudes**: change what a completed set grants and by how much, across **26
  targets**: HP, Attack, Magic Defense, Speed, Critical %, Double critical % and the other
  stats, plus all 14 elemental affinities as grades (E through S).
- **Effect used**: the dispatcher is a plain u32 jump table, so any set can be given any
  other set's bonus with a pure data edit.
- **Custom bonuses**: add effects a set never had, assembled into verified unreferenced code
  space. Numeric targets offer *add* (stack onto the wearer's value) and *force to* (a flat
  value); affinities are ranks, so those rows lock to *force to* and you pick the tier by
  name. Capacity is reported live (currently 6 add-style or 9 set-style effects, and only
  one set can hold a custom bonus at a time since they share the code space).
- **Bonus description text**: rewrite what the game says the set does.
- **Per-character restriction**: the Sun set's "Prince only" check can be **removed**
  entirely, so anyone wearing the full set benefits, or **retargeted** to
  another character.

Every set's members and documented bonus are cross-checked against the Suikosource Armor
Sets guide, which the test suite encodes as ground truth. Honestly reported limits:
Destiny's 20% revival chance is not in its handler (it runs on a separate code path), and
Prosperity's Potch doubling and Pale Moon's per-turn heal are jump-table no-ops. Those three
are shown but not editable rather than faked.

### Spells

Per spell: element, damage or heal power, target shape (single, all, row, column, cluster)
and status effect, with the readable description built from those fields.

### Runes

- Which contiguous spell range each **rune** teaches (the rune to spell grant table), plus a
  **custom spell-set builder**: pick the first spell and how many levels follow.
- Every spell the selected rune currently teaches is editable inline, so you can retune a
  rune without leaving the tab.
- **Dawn** and **Twilight** are in the list: they turned out to be real grant records, not
  the fixed spell sets they used to be shown as.
- **Dawn Rune, fourth spell**: unlock **Crimson Sky** from the start instead of near the
  endgame. It is the one rune whose spell count the game reads from a runtime counter that
  the story lowers, so the toggle rewrites a single instruction to hold that counter at 4:
  the same end state as the community `.pnach` cheat, without an emulator. Untick it
  and the disc is byte-identical again. The Prince still needs the magic level to cast it.
  The patch site is found by signature, so the toggle does not appear on a disc
  that does not carry it.

### Rune perks: always on

Five toggles in the Code patches view, grouped as **Rune perks: always on**, force a
rune's effect to be **permanently active**, so nobody has to equip the rune and the slot
stays free. Before v1.27.0 the editor also offered these in a separate Passives view
writing the same gates; the Code patches registry is now the only surface:

| Rune | Effect |
|---|---|
| Champion's Rune | fewer encounters, suppresses weak enemies |
| Great Firefly Rune | more encounters, increases enemy appearances |
| Fortune Rune | **not working**: meant to give 2x experience |
| Prosperity Rune | **not working**: meant to double Potch after battle |
| Godspeed Rune | **not working**: meant to give 2x field speed and a 100% escape rate |

**Fortune, Prosperity and Godspeed do not work.** Players confirmed no effect in-game
([#18](https://github.com/TheSparda/Suikoden-5-Editor/issues/18),
[#20](https://github.com/TheSparda/Suikoden-5-Editor/issues/20)), and the disc explains why.
The gate the toggle removes is in the rune resolver, whose active path only hands a code to
the event scripts. The bonuses themselves are applied somewhere else: Fortune has a second
equip check at `0x436548` that this patch doesn't touch, and Prosperity and Godspeed have no
other call to the equip check at all. The toggles are kept so an already-patched disc can be
switched back off.

These runes gate their effect behind *is it equipped* **and** *is its flag set*. Both checks
branch to the same target, so replacing the pair with NOPs leaves only the active path. That
is 8 bytes per call site, and switching a toggle back off restores the disc byte for byte.
The effect wording is read from the disc's own description pool and cross-checked against
its separate rune-name pool.

**Verified:** the equip check is bypassed and nothing else on the disc moves.
**Not tested in game:** the encounter runes' effect. The resolver only selects an
effect id, so this is an on/off switch, not a rate slider (the encounter-rate *value* lives
in map script data, not in the executable). The Raven Rune's dungeon evasion would be a fine
addition but has no forceable gate, so it is deliberately excluded.

### Rune prices, Heal prices

Two filterable tables: rune (orb) prices and healing-item prices, each row labelled
with its real English name. Gear prices live in the Gear tab. (A standalone "Prices"
table shipped until v1.17.5. It turned out to be the gloves table read one record
late, so it was removed in v1.17.6: see issue #30.)

### Enemies

Level, combat stats (HP, Attack, Technique, Accuracy, Magic, Evasion, PDF, MDF, Speed,
Luck), Potch and Skill Point rewards, per-enemy elemental affinities (E through S), and the
five item-drop slots picked by item name, verified against the in-game drop table.

Every stat is a **u16 (0 to 65535)**, which is the ceiling on a modded enemy; the editor caps
at it rather than refusing the write. For across-the-board changes use **Balance** or
**Excel / CSV**.

The table is **219 records (ids 0 to 218)**, ending at Bahram. Builds before v1.17.1 scanned
past the end of the table and listed about 210 extra rows that were never enemies, just
unrelated data read through the enemy record layout. They are gone from the list, the sheet
and the scaler. If you scaled enemies with an older build, applying the scaler again puts
those slots back the way the disc had them and reports how many it repaired.

### Unites

All 49 unite attacks, verified against the Unites guide, with their participant slots
editable through full-roster pickers. Member count is fixed (the table is packed) and the
damage and target are engine-driven, so those are shown for reference.

### MP growth and Skill effects

- **MP growth**: the MP-cost thresholds for each magic level (Lv1 to Lv4), a global table.
- **Skill effects**: the magnitude of each of the 165 rows at every rank (E through SS),
  global and filterable.

  A row is one **sub-effect**, not one skill: *Defense* owns rows 2-5 (Defense +, % Block,
  % Parry, % Weapon Defense). A **0 at E/D** therefore means that sub-effect doesn't unlock
  until C, while the skill is still live at E through its other rows. Editing that 0 is a
  real change. Each row carries its own scale, which you read off its values rather than its
  name: rows in the 1xx range are 100-based (110 = 10%), rows climbing from 0/2/5 are direct
  amounts, and a few are literal counts (*Mow Down (number target)* is 1-4, and 65535 means
  every enemy).

### Balance

- **Characters**: scale every character's starting stats by a factor. A quick Hard Mode.
- **Enemies**: scale every enemy's combat stats, with a **separate multiplier for HP** so you
  can make enemies tankier without making them hit harder. Potch and skill-point rewards,
  elemental affinities and item drops are deliberately left alone, because those change the
  economy rather than the difficulty.

Both remember the original values on first apply, so re-applying never compounds, **Restore**
is exact, and anything past a field's ceiling is capped rather than failing.

### Excel / CSV

Export any of **ten data tables** as CSV, bulk-edit it in Excel, Sheets or LibreOffice,
and import it back:

`Characters: stats and growths`, `Characters: elemental affinities`, `Characters: equipable-skill caps`,
`Characters: weapon growth`, `Characters: starting equipment`, `Enemies`, `Spells`, `Runes`,
`Skill effects`, `MP growth`.

`Spells` is all 106 spell records (element, power / heal, target, status). `Runes` is the
rune → spell grant table: a rune teaches the contiguous run
`Start spell … Start spell + Spell count - 1`, one spell per rune level, so those two columns
are both *which* spells a rune teaches and *how many levels* it has. Export both together,
since a rune's `Start spell` is an id from the `Spells` sheet.

Import writes only the cells that changed, with the same range validation, backup and recipe
recording as a tab edit. Blank cells and Excel quirks (BOM, `12.0` decimals) are handled.
Three things it will not let you get wrong:

- a value **too big for its field is capped** at that field's maximum and listed in the
  report, so doubling a column cannot leave the sheet half applied (enemy stats are u16, so
  tripling a 30,000 HP boss lands on 65535);
- a column that holds a **code rather than a quantity is never capped**. A spell's element,
  target and status, and a rune's start-spell id, are refused per cell if the value is not a
  real code, because capping one of those silently writes a *different* element. The legend
  for those columns is printed next to the Table picker, and anything the disc itself already
  uses stays accepted, so an edit can always be reverted;
- a sheet exported from a **different table is refused** before a byte is written. Stat names
  are shared between tables, so importing the enemy sheet with the Characters table selected
  used to write enemy numbers into character stats. The report names the table the columns
  actually belong to.

### Char names

The roster and menu short-name table (7-character ASCII entries), edited in place. This
changes the name shown in menus, party and status screens for a **new game**. It does not
rewrite dialogue, cutscene or battle text, which live elsewhere, so a rename can read
inconsistently in story scenes. The hero's name is chosen by the player at game start.

### Field models

Swap the 3D model a character walks around as. The disc keeps 128 field models in
`DATA.PAK` (`PCnnnC.ROM`, RenderWare clumps holding a skeleton, meshes and animations) and
the boot ELF picks one through a table of pointers into its resource-path list, so changing
a model is a **single 4-byte pointer**. Nothing inside `DATA.PAK` is touched and **Reset**
puts it back byte for byte. Proven in game: the swapped model is what the character walks
around as, even when it is another character's model, and Reset brings the stock look back.

Model ids are **character id + 2** (the Prince is #2, so `pc001c.rom`). Files numbered
2xx / 3xx / 4xx are **extra looks for the same person** (`pc401c` is 1+400, the Prince's
fourth model) that the game's own scripts switch to for particular scenes; that is how the
cast changes appearance as the story moves. Eight characters have one: the **Prince** and
**Georg** have two extra each, plus Lyon, Kyle, Zegai, Cathari, Gunde and Miakis. The hero's
three looks are grouped at the top of the tab instead of being scattered down a 128-row list
by model id.

Because the scripts reach for those alternates by themselves, **a character's looks move
together by default**: pick a file on the Prince's row and all three of his rows follow, so
he stays re-skinned through the scenes that ask for an alternate. Untick *keep a character's
looks together* to set a single row on its own. Reset is grouped the same way.

The tab lays the two model sets out together: one block per character, with the field
picker for each look and the battle picker for the same look directly under it (see Battle
models below). Picks pair the two sets by default: pick a field model and the character's
battle model becomes the same character's matching battle look, and a battle pick does the
same to the field side. Untick *set field and battle models together* to change the two
separately. Where a character or a look has no counterpart on the other side, the pick
still lands and the block shows a short note where the missing picker would be.

Who owns which alternate comes from the disc itself: a compare chain inside the ELF's
func_002111A0 folds a character's alternate ids onto one handler, grouping `{2, 119, 128}`
as the Prince, `{10, 120}` Lyon, `{14, 121}` Kyle and `{22, 122}` Georg. The four it omits
are confirmed by palette: the Cathari, Gunde and Miakis alternates carry a palette
byte-identical to their base model's, and Georg's alternates share dozens of verbatim
palette blocks. `pc314c` (Zegai) has neither, but its geometry sizes track Zegai's base
model the way confirmed pairs do, so it rests on numbering plus that fingerprint: strong
circumstantial evidence, not proof.

Two files in `DATA.PAK`, `ec012c.rom` and `ec015c.rom`, have no slot in the resource-path
list, so they cannot be picked or loaded. A model's companion animation files are keyed
by the original file number and do not follow a swap.

**i** reads a model's skeleton straight off the disc (bone count, mesh sizes, animation
count). Matching mesh sizes are the tell that two models are the same character redressed;
bone count only describes a model, and a base model and its alternate differ on it for
most of the cast. Swaps also show in the game's event scenes, which use these same
models; only the pre-rendered movie scenes are baked video and never change.

### Battle models

Combat does not use the field models. Battle loads its own model set, 82 files in
`DATA.PAK/BATLE/` (`BTL_PCnnn.ROM`), and the battle overlay picks one per character from
a directory of names inside it. The battle pickers sit in the same tab, in each
character's block under their field picker, and edit that directory: pick a battle model
for a character and that is the model they fight as. It is separate from the field swap
in both directions: a field swap never shows in battle, and a battle swap never shows in
the field.

A pick rewrites the 9-byte name at each of the character's directory positions. The
overlay is repacked and written back in place, and the write is refused if the repacked
overlay ever outgrows its sector slot. **Reset** restores the factory names. Looks are
grouped and move together by default, the same as on the field, with their own checkbox.
A pick affects only the character picked: the character the model came from keeps
their own model, so two fighters can share one model. File numbers follow the
field pattern: a base look is character id + 1 (`btl_pc001` is the Prince) and 2xx / 4xx
numbers are extra looks for the character they follow. A few story characters have no
entry in the directory; their block shows a note in place of a battle picker.

Proven in game with a one-sided pick: only the Prince's entries were set to Roy's
model. The Prince fought as Roy, Roy himself was unchanged, and the field models
were untouched. Combat plays normally with another character's model, including
attacks and rune casts.

### Assets

A browser and extractor for **`DATA.PAK`**, the disc's 2.3 GB CRI ROFS volume holding about
7,700 files. It sits far past the slice the editor keeps in memory, so it is read on demand
straight out of your file; nothing here writes to the disc. Backed by decoders for the ROFS
volume, Konami's LZSS and `bpe` compression, and the `dxt` texture container, all
reverse-engineered for this editor.

- **Browse and filter** every internal file by path, and **Extract** any of them (stored,
  LZSS and `bpe` files are all decoded).
- **Portraits**: any `FACE` file rendered to PNG in the browser, both the battle face set
  (`BTL_FACE`, 92 faces) and the **high-res 256x256 per-character portraits**
  (`FACE_PC*` / `FACE_EC*`, one file per character with all of their expressions). Download
  a single face, the whole set as a **ZIP of PNGs**, or a **sprite sheet**.
- **Textures**: any other decodable file rendered to PNG at native size, covering field and
  map sprites (`SR_CHR*`), effect and particle art (`*_TEX*`: fire, explosions, lens flares)
  and UI window skins (`TLK_WIN` / `GMF*`), in both 8-bit palettized and 32-bit direct
  colour.

### Reference

Read-only English name lists (characters, spells, skills, runes, enemies, healing items and
every gear slot), filterable, for looking up an id.

## Sharing your edits: the `.s5mod` recipe

Instead of passing around a 4.5 GB disc image, export your edits as a small JSON recipe of
byte runs.

- **Export recipe** writes `edits.s5mod.json`: the disc serial plus, for each changed run,
  its offset, the original bytes and the new bytes. A few KB, human-readable, and reversible
  because the originals are recorded.
- **Import recipe** replays it into the ISO you have open, verifying the serial (a PAL recipe
  will not apply to an NTSC disc) and warning on any byte that does not match the author's
  recorded original, which is the signal that the target disc is not the same clean base.
- It works from a browser that cannot write the ISO in place, which is what makes the ISO
  editor useful on Android, Firefox and Safari: open, edit, export, then apply on desktop
  Chromium.

Because the recipe is built from the byte diff rather than from a list of field names, it
captures everything the web editor can do, including the code-level features (sets, rune perks,
the Dawn Rune toggle, model swaps).

`.xdelta` patches work in the web editor (export, plus import for patches whose changes land
in the front slice) and in the CLI (whole-disc create and apply); see below.

## Regions

Both regions are supported and auto-detected from the serial at `0x828BD`, with the region
shown when the disc opens. The game data is byte-identical across regions (same in-record
offsets, strides and counts), so region support means rebinding the 15 verified table bases,
plus the PAL rune-price stride.

**NTSC-U only**, because they patch code or text whose PAL offsets are not mapped:

- **Sets** (the set detector, dispatcher and handlers)
- **Rune perks** (the rune equip gates, in Code patches)
- **Char names** (the short-name table base)

Everything else, including Characters, Gear stats, Spells, Runes, all three price tables,
Enemies, Unites, MP growth, Skill effects, Balance, Excel / CSV and Field models, works on
both discs.

## How it works

Neither mode reimplements the game logic in JavaScript. The page runs this repository's own
pure-Python modules **unchanged** inside Pyodide (CPython compiled to WebAssembly):

- **Saves**: [`Editor/s5save.py`](Editor/s5save.py). The picked file is written to
  `/save.bin` in Pyodide's in-memory filesystem, the module's normal path-based functions run
  against it, and the edited bytes are read back for download. Checksums, ECC and the
  CodeBreaker / SharkPort containers are all handled by the same trusted engine code.
- **ISO**: [`Editor/s5patch.py`](Editor/s5patch.py) plus
  [`Editor/s5fields.py`](Editor/s5fields.py). Because the disc is around 4 GB we do **not**
  load it into memory. We read a **~6.6 MB front slice** (`file.slice(0, 0x6A0000)`), which
  covers every editable table from the serial at `0x828BD` up through the name list at
  `0x691600`, so the engine's absolute-offset reads and writes work on the slice exactly as
  they would on the full disc. On **Save** the edited slice is diffed against the pristine
  one and **only the changed byte runs** are written back into the real file in place
  (`createWritable({keepExistingData: true})`) at their absolute offsets.
- **Assets** sit about 2 GB into the disc, past the slice, so the Assets tab pulls byte
  ranges out of the `File` object on demand and hands them to the Python decoders. Building
  the `DATA.PAK` index costs roughly 600 KB of reads across 126 directory extents and is
  cached for the session.

This is the same "one source of truth for offsets" discipline the CLI uses: the web UI never
guesses a byte layout.

## Shared UX

- **Searchable pickers** instead of native dropdowns for the big id lists (items, runes,
  armor, spells, roster), usable on a phone.
- **Review before save**: an explicit grouped list of what is about to change, confirmed
  before anything is written.
- **Dirty highlighting, an unsaved badge and a sticky toolbar** that keeps the pending count
  and the Save button reachable, plus a browser warning if you try to leave with unsaved
  work.
- **Per-field revert (↺)** on every edited field, and **undo / redo** across the whole ISO
  session (Ctrl+Z, Ctrl+Y or Ctrl+Shift+Z).
- **↻ Last opened** via IndexedDB.
- **Save in place** through the File System Access API after a permission prompt, with a
  transparent **download** fallback, and **Web Share** in and out on Android (share a save
  into the installed app, share the edited copy back out).
- **Two-pane workspace on wide screens**: at 1024px and up the ISO editor's views sit in a
  left rail, grouped as Roster, Items and Economy, Combat and System, each showing its
  staged-edit count, with the disc identity and session actions in a panel at the rail
  foot. Narrower screens keep the chip strip, and on small screens the ISO toolbar
  collapses to a bottom strip with an Actions sheet. See `docs/TWO_PANE_WORKSPACE.md`.
- **Two themes**: Falena Twilight and Sun Rune, chosen in the header, mobile-first and
  safe-area aware. A first visit follows the system light or dark preference.
- **PWA and offline**: installable, with a network-first service worker that keeps returning
  users on the latest deploy yet still opens offline. The pinned Pyodide runtime is cached
  once, same-origin fetches revalidate, and every script and style URL carries a
  `?v=<release>` stamp so a deploy can never serve a new `index.html` beside a stale
  `iso.js`. A **↻ Force refresh** link in the footer clears the worker and caches if one ever
  gets stuck.

### Install as an app

Open the live URL in Chrome and tap **⬇ Install app**, or **⋮ → Install app / Add to Home
Screen**. On iOS Safari use **Share → Add to Home Screen**. After the first visit it works
offline.

## Privacy

The page has no server component and no upload path. Your ISO and saves are read on your
device, edited in memory, and written back by you. The only network traffic is the page
itself and the pinned Pyodide runtime from a CDN, both cached after the first load.

The repository contains **no game ROM, ISO, save files, audio or script / story assets**. It
includes small reverse-engineered **reference tables** (id to name maps and offset data) that
the editor needs in order to show meaningful labels. That is interoperability data, not the
game. Game images, saves, exported patches, extracted overlays and assets, stat guides and
internal working notes are all git-ignored and never distributed.

## The desktop editor (retired)

The desktop editor was retired after **v1.20.7**. That release is the final desktop
build, frozen at the
[`v1.20.7` tag](https://github.com/TheSparda/Suikoden-5-Editor/tree/v1.20.7), and the
desktop code has been removed from this repo. The web editor is the only version now,
and the only one receiving new features.

Nothing else was lost in the move: the desktop app and the web editor always drove the
same verified engine (`s5patch.py`, `s5fields.py`, `s5save.py`), and those modules stay.
The web app runs them in Pyodide, and the CLI below keeps working, including the
overlay and xdelta commands that never had a web UI.

### xdelta, in one paragraph

An `.xdelta` patch captures *any* byte difference between two ISOs, including overlay edits
that a recipe cannot see, and it is the de-facto PS2 romhack standard. It needs a pristine
ISO to diff against. The editor speaks VCDIFF natively (web: `web/vcdiff.js`; CLI:
`Editor/s5vcdiff.py`), so no `xdelta3` install is needed, and the patches stay compatible
with `xdelta3` itself. In the web editor, **Export .xdelta** downloads a patch built from
your session's changed bytes, and **Import recipe / patch** applies one whose changes land
in the front slice. For whole-disc work the CLI does both directions:
`s5patch.py xdelta-create MODIFIED.iso --pristine PRISTINE.iso --out patch.xdelta` and
`s5patch.py xdelta-apply PRISTINE.iso --patch patch.xdelta --out out.iso`. Patches built
with xdelta3's default secondary compression cannot be applied by the editor; re-create
them with `xdelta3 -e -S none`.

## CLI

```bash
cd Editor
python3 s5patch.py verify "/path/to/Suikoden V.iso"        # prints the detected region
python3 s5patch.py dump   "/path/to/Suikoden V.iso" --id 0
python3 s5patch.py set    "/path/to/Suikoden V.iso" --id 0 --table stats --field HP --value 200
python3 s5patch.py models "/path/to/Suikoden V.iso"        # field-model table: id -> file, who
python3 s5patch.py set-model "/path/to/Suikoden V.iso" --id 2 --slot 127   # Prince -> pc401c
python3 s5patch.py set-model "/path/to/Suikoden V.iso" --id 2 --slot 127 --one   # that row only
python3 s5patch.py set-model "/path/to/Suikoden V.iso" --id 2 --reset
```

## Project layout

```
web/
  index.html             app shell: mode tabs, PWA meta, pinned Pyodide, script load order
  common.js              shared UI: IndexedDB kv, searchable picker, review modal, theme, tabs
  diff-core.js           pure byte-diff logic (changed-run computation), DOM-free, unit-tested
  app.js                 Save editor, the shared Pyodide boot, and the Python glue for both engines
  iso.js                 ISO editor: slice load, all 19 tabs, diff save-in-place, .s5mod recipe
  style.css              Falena Twilight / Sun Rune themes, mobile-first
  manifest.webmanifest, sw.js, icons/      PWA install, offline, Web Share target
  tests/                 static, pure-logic, engine round-trip and headless e2e suites
Editor/
  s5patch.py             ISO engine + CLI (verify / dump / set / recipe / xdelta / overlays / assets)
  s5fields.py            verified ISO tables and field schema (NTSC-U + PAL bases, region switch)
  s5save.py              PS2 memory-card and standalone-save engine (.ps2 / .psu / .xps / .sps / .cbs)
  s5_*.json              verified name and reference data (runes, items, armor, characters, ...)
```

## Tests

The repo ships no ROM, ISO or saves, so the tests build synthetic fixtures from the engine's
own constants and cannot drift.

```bash
cd web && npm test        # static + pure logic + engine round-trip + feature suites
npm run test:e2e          # headless Chromium shell and mobile overflow (skips if not installed)
npm run test:all          # both
```

- **`validate.mjs`**: every client script parses, the shell is wired (script tags, both mode
  tabs), the service worker precaches the shell and every engine data file, the ISO slice
  window covers the highest table offset, and the manifest declares the share target.
- **`diff-logic.mjs`**: unit tests for the pure changed-run computation.
- **`iso-roundtrip.mjs`** / **`iso_roundtrip.py`**: extracts the **exact** Python glue out of
  `app.js`, points it at a fabricated 6.6 MB slice, and drives the same adapters the
  front-end calls (load, read, write, re-read, hard mode, recipe), proving the engine reuse
  on the slice is correct.
- **`save-fields.mjs`**: write and read-back round-trips of every save field on every
  supported format.
- **`save-records.mjs`**: per-character record edits (runes, skill ranks and slots,
  party arrays) with byte-exact footprints and byte-identical round trips on the
  real US and PAL fixture saves.
- **`recruitment.mjs`**: the recruitment status-word suite (issue #39): the read
  law and display mapping on the genuine US and PAL saves, the state mapping on
  synthetic words, write confinement (no other edit moves a status word or the
  old fake-field region), and the toggle write path (canonical values, two-byte
  footprint, round trips, and the party / no-record / non-recruitable guards).
- **`sets-unit.mjs`**, **`sets-iso.mjs`**: the armor-set decode and rewrite, checked against
  the Suikosource guide as ground truth.
- **`runes-always.mjs`**, **`dawn-rune.mjs`**: the rune gate scan and the Dawn Rune counter,
  including that switching a toggle back off restores the original bytes exactly.
- **`enemy-base.mjs`**: guards the region-specific enemy table bases against a real disc
  layout, and that the scan stops at the end of the table instead of running on into the
  executable's own data.
- **`e2e.mjs`**: headless Chromium, checking that the shell renders, both modes switch, and
  there is no horizontal overflow at 320 and 360 px.

## Deploying your own copy

1. **Settings → Pages → Deploy from a branch → your default branch → `/ (root)`.**
2. The editor lives at `/<repo>/web/` and fetches `../Editor/*.py` and `*.json` at runtime,
   so Pages must serve from the **repo root** (not `/web`), and the `Editor/` folder must
   stay in the deployed tree.
3. A root `.nojekyll` is committed so Pages serves `.py` and `_`-prefixed files verbatim.
   There is no build step; the Pyodide version is pinned in `index.html` and `sw.js`.

## License

See [`LICENSE`](LICENSE) (MIT). Reverse-engineered offset and name data is provided for
interoperability with your own legally owned copy of the game.

Fan project, not affiliated with or endorsed by Konami. Suikoden V is © Konami.
