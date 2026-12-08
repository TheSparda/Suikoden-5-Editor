#!/usr/bin/env python3
"""Gear name/description text (issue #56): the US game does not display the
armor record's own name (record-0x1C, Japanese) or its Shift-JIS stat summary
(record+0x08). It displays a localized text bank, reached through per-slot
pointer tables (0x28-byte entries per equip id, EN name pointer at index 0,
EN description at index 5). The Gear view's name/description edits therefore
write BOTH the in-record string and the bank string, in place, capped at the
bank slot's real size. This test drives the verbatim web glue adapters
(iso_gearitem / iso_setgearname / iso_setdesc from web/app.js) against a
front slice of every ISO in ISO/ and asserts:

- the payload reports the stock bank text for the Bandana (head index 0):
  name "Bandana" (cap 7), description "Head - Physical Defense +1" (cap 31);
- renseiryuu's exact edits land in the bank: the description "DEF+10 Fire+1"
  reads back whole, and the name "Red Bandana" is capped to the slot ("Red
  Ban") instead of silently going nowhere;
- a rename that fits its slot lands whole;
- byte diffs stay inside the four regions a text edit may touch (the record's
  name window, its summary window, the bank name slot, the bank desc slot);
  the pointer tables are never modified;
- a description shared with another piece (head indexes 5 and 15 are stat
  clones) is NOT rewritten in the bank, while the record summary still edits;
- non-Latin-1 text (the stored Japanese strings) never touches the bank;
- PAL discs (bank unmapped) keep the previous in-record behaviour.

Skips cleanly when there is no ISO in ISO/."""
import glob, json, os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "Editor"))
import s5patch as P

discs = []
for cand in sorted(glob.glob(os.path.join(ROOT, "ISO", "*.iso"))):
    try:
        with P.Iso(cand) as g:
            r = P.region_of(g)
            if r: discs.append((r, cand))
    except Exception:
        continue
if not discs:
    print("SKIP gear_text: no Suikoden V ISO in ISO/ (constants are guarded by validate.mjs).")
    sys.exit(0)

P.BACKUPS = False
P.RECORD_MODS = False
n = bad = 0

def chk(name, cond, extra=""):
    global n, bad
    n += 1
    print(("PASS " if cond else "FAIL ") + name + ("  " + extra if extra else ""))
    if not cond:
        bad += 1

# The verbatim web glue: the three adapters exactly as web/app.js ships them.
app_src = open(os.path.join(ROOT, "web", "app.js"), encoding="utf8").read()
def glue_def(name):
    # the def block runs until the first line back at column 0 (a following
    # def, or a module-level assignment such as iso_setgear = _setter(...))
    lines = app_src[app_src.index("def %s" % name):].split("\n")
    out = [lines[0]]
    for line in lines[1:]:
        if line and not line[0] in " \t":
            break
        out.append(line)
    return "\n".join(out)

SLICE = 0x6A0000

for region, src in discs:
    print("\n-- %s (%s)" % (region, os.path.basename(src)))
    tmp = os.path.join(tempfile.gettempdir(), "s5_geartext_test_%s.bin" % region)
    with open(src, "rb") as f:
        pristine = f.read(SLICE)
    with open(tmp, "wb") as o:
        o.write(pristine)
    chk("region detected", P.set_region_for(tmp) == region)

    ns = {"json": json, "P": P, "ISO": tmp}
    for fn in ("iso_gearitem", "iso_setgearname", "iso_setdesc"):
        exec(glue_def(fn), ns)
    chk("glue adapters extracted from web/app.js",
        all(callable(ns.get(f)) for f in ("iso_gearitem", "iso_setgearname", "iso_setdesc")))
    gearitem = lambda slot, i: json.loads(ns["iso_gearitem"](slot, i))
    setgearname = lambda slot, i, t: json.loads(ns["iso_setgearname"](slot, i, t))
    setdesc = lambda slot, i, t: json.loads(ns["iso_setdesc"](slot, i, t))

    if region != "ntsc-u":
        r = gearitem("head", 0)
        chk("PAL payload carries no bank text (unmapped)", "gameName" not in r)
        w = setgearname("head", 0, "Bandana")
        chk("PAL name write keeps the in-record behaviour only",
            w.get("ok") and "gameName" not in w)
        continue

    # -- stock payload -------------------------------------------------------
    r = gearitem("head", 0)
    chk("Bandana bank name is reported", r.get("gameName") == "Bandana", str(r.get("gameName")))
    chk("Bandana bank name cap is the slot size (7)", r.get("gameNameCap") == 7,
        str(r.get("gameNameCap")))
    chk("Bandana bank description is reported",
        r.get("gameDesc") == "Head - Physical Defense +1", str(r.get("gameDesc")))
    chk("Bandana bank description cap is 31", r.get("gameDescCap") == 31,
        str(r.get("gameDescCap")))
    chk("Bandana description is not shared", r.get("gameDescShared") is False)
    chk("the in-record payload is unchanged",
        r.get("nameEn") == "Bandana" and (r.get("descCap") or 0) > 0)

    # allowed write regions for head index 0
    base = P.armor_addr("head", 0)
    with P.Iso(tmp) as g:
        name_off, name_k = P._gear_text_slot(g, "head", 0, P.GEAR_TEXT_NAME)
        desc_off, desc_k = P._gear_text_slot(g, "head", 0, P.GEAR_TEXT_DESC)
    chk("Bandana bank name slot is the mapped one", name_off == 0x6919B0, hex(name_off or 0))
    chk("Bandana bank desc slot is the mapped one", desc_off == 0x634310, hex(desc_off or 0))
    allowed = [(base - 0x1C, base - 0x1C + 0x18),          # in-record name window
               (base + 0x08, base + 0x41),                # in-record summary window
               (name_off, name_off + name_k),             # bank name slot
               (desc_off, desc_off + desc_k)]             # bank desc slot

    def diff_outside():
        now = open(tmp, "rb").read()
        out = []
        for i in range(len(pristine)):
            if now[i] != pristine[i] and not any(a <= i < b for a, b in allowed):
                out.append(i)
        return out

    # -- renseiryuu's edits --------------------------------------------------
    w = setgearname("head", 0, "Red Bandana")
    chk("rename reports the bank write", (w.get("gameName") or {}).get("status") == "written",
        str(w.get("gameName")))
    chk("rename is capped at the bank slot, not lost",
        (w.get("gameName") or {}).get("wrote") == 7)
    chk("the bank name reads back capped", gearitem("head", 0).get("gameName") == "Red Ban")
    with P.Iso(tmp) as g:
        chk("the in-record name holds the full text",
            P._armor_name_jp(g, base) == "Red Bandana")
    w = setdesc("head", 0, "DEF+10 Fire+1")
    chk("description edit reports the bank write",
        (w.get("gameDesc") or {}).get("status") == "written", str(w.get("gameDesc")))
    chk("the reporter's description reads back whole in the bank",
        gearitem("head", 0).get("gameDesc") == "DEF+10 Fire+1")
    with P.Iso(tmp) as g:
        chk("the record summary still edits as before",
            P._armor_summary(g, base) == "DEF+10 Fire+1")
    out = diff_outside()
    chk("text edits touched only the four allowed regions", not out,
        str([hex(i) for i in out][:6]))

    # -- a rename that fits lands whole --------------------------------------
    target = None
    with P.Iso(tmp) as g:
        for slot in ("head", "body", "arm", "foot", "accessory"):
            for i in range(P.F.ARMOR_TABLES[slot][1]):
                if P.gear_text_cap(g, slot, i, P.GEAR_TEXT_NAME) >= 14:
                    target = (slot, i, P._gear_text_read(g, slot, i, P.GEAR_TEXT_NAME))
                    break
            if target: break
    chk("found a piece with a roomy name slot", target is not None)
    if target:
        slot, i, stock = target
        setgearname(slot, i, "Test Name ABCD")   # exactly 14 chars
        chk("a fitting rename lands whole",
            gearitem(slot, i).get("gameName") == "Test Name ABCD")
        setgearname(slot, i, stock)
        chk("restoring the stock name lands whole",
            gearitem(slot, i).get("gameName") == stock)

    # -- shared description guard --------------------------------------------
    r5 = gearitem("head", 5)
    chk("head index 5 shares its description", r5.get("gameDescShared") is True)
    stock5 = r5.get("gameDesc")
    w = setdesc("head", 5, "ZZZ MARKER TEXT")
    chk("shared description write reports the skip",
        (w.get("gameDesc") or {}).get("status") == "shared", str(w.get("gameDesc")))
    chk("the shared bank text is unchanged for both pieces",
        gearitem("head", 5).get("gameDesc") == stock5
        and gearitem("head", 15).get("gameDesc") == stock5)
    with P.Iso(tmp) as g:
        chk("the shared piece's record summary still edits",
            P._armor_summary(g, P.armor_addr("head", 5)) == "ZZZ MARKER TEXT")

    # -- non-Latin-1 text never touches the bank ------------------------------
    before = gearitem("head", 0).get("gameName")
    w = setgearname("head", 0, "バンダナ")
    chk("Japanese text skips the bank write",
        (w.get("gameName") or {}).get("status") == "nonlatin", str(w.get("gameName")))
    chk("the bank name is unchanged after Japanese text",
        gearitem("head", 0).get("gameName") == before)

    # -- restoring the bank strings restores the bank bytes -------------------
    setgearname("head", 0, "Bandana")
    setdesc("head", 0, "Head - Physical Defense +1")
    now = open(tmp, "rb").read()
    chk("bank name slot is byte-identical after restore",
        now[name_off:name_off + name_k] == pristine[name_off:name_off + name_k])
    chk("bank desc slot is byte-identical after restore",
        now[desc_off:desc_off + desc_k] == pristine[desc_off:desc_off + desc_k])
    chk("pointer tables were never modified",
        all(now[a:b] == pristine[a:b] for a, b in
            [(t, t + c * 0x28) for t, c in P.GEAR_TEXT_TABLES_US.values()]))

print("\n%d checks, %d failed" % (n, bad))
sys.exit(1 if bad else 0)
