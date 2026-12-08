#!/usr/bin/env python3
"""ISO-editor engine round-trip against a synthetic truncated slice.

Extracts the EXACT Python glue the browser runs (the GLUE template literal in
app.js), repoints its /editor and /iso.bin paths at local files, then drives the
same adapter functions the front-end calls — proving the web ISO editor reuses the
verified desktop engine correctly on a 6.6 MB front-slice. Uses a fabricated slice
built from the engine's own constants (no real disc shipped), so it can't drift.

Run directly (python3 tests/iso_roundtrip.py) or via tests/iso-roundtrip.mjs."""
import os, re, json, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.dirname(HERE)
ED = os.path.abspath(os.path.join(WEB, "..", "Editor"))
sys.path.insert(0, ED)

ISO_END = 0x6A0000
slice_path = os.path.join(tempfile.gettempdir(), "s5_test_slice.bin")

def main():
    import s5fields as F
    # extract the glue verbatim from app.js and repoint browser paths at local files
    app = open(os.path.join(WEB, "app.js"), encoding="utf-8").read()
    m = re.search(r"const GLUE = `([\s\S]*?)`;", app)
    assert m, "could not find GLUE in app.js"
    glue = (m.group(1)
            .replace('sys.path.insert(0, "/editor")', "sys.path.insert(0, %r)" % ED)
            .replace('"/iso.bin"', repr(slice_path)))
    g = {}
    exec(compile(glue, "glue", "exec"), g)

    # fabricate a slice: serial + a known Dinn(11) stat record (verified values)
    buf = bytearray(ISO_END)
    buf[F.SERIAL_OFF:F.SERIAL_OFF + len(F.SERIAL_STR)] = F.SERIAL_STR
    sb = F.TABLES["stats"][0] + 11 * F.TABLES["stats"][1]
    buf[sb:sb + 9] = bytes([50, 30, 5, 5, 5, 1, 5, 10, 5])
    # ...and the field-model tables, laid out the way the disc does it: a 0x20-stride table
    # of resource paths, then one pointer per model id aiming at its own slot (id-1).
    for i in range(F.RESOURCE_NAME_COUNT):
        path = (b"VOL_COM:pc%03dc.rom" % i) if i < 128 else (b"VOL_USR:other%03d.rom" % i)
        o = F.RESOURCE_NAME_BASE + i * F.RESOURCE_NAME_STRIDE
        buf[o:o + F.RESOURCE_NAME_STRIDE] = path.ljust(F.RESOURCE_NAME_STRIDE, b"\x00")
    for i in range(F.MODEL_PTR_COUNT):
        target = F.RESOURCE_NAME_BASE + (i - 1) * F.RESOURCE_NAME_STRIDE if i else F.RESOURCE_NAME_BASE - 0x18
        o = F.MODEL_PTR_BASE + i * 4
        buf[o:o + 4] = (target + F.MODEL_VADDR_DELTA).to_bytes(4, "little")
    # ...and the reframed starting-equipment + weapon tables (issue #22):
    # Prince (0) level 3, Weapon id 37, armor [1,21,2,13]; Maroon (81) and
    # Muroon (69) share Weapon id 51; Raja (1) keeps Weapon id 0.
    eqb, eqs = F.TABLES["starting equipment"][0], F.TABLES["starting equipment"][1]
    buf[eqb + 0 * eqs + 0] = 3; buf[eqb + 0 * eqs + 1] = 37
    buf[eqb + 0 * eqs + 2:eqb + 0 * eqs + 6] = bytes([1, 21, 2, 13])
    buf[eqb + 81 * eqs + 1] = 51; buf[eqb + 69 * eqs + 1] = 51
    wgb = F.TABLES["weapon growth"][0]
    buf[wgb + 37 * 0x60 + 0x50:wgb + 37 * 0x60 + 0x60] = bytes(range(10, 170, 10))
    buf[wgb + 51 * 0x60 + 0x50:wgb + 51 * 0x60 + 0x60] = bytes([5] * 16)
    buf[wgb + 37 * 0x60:wgb + 37 * 0x60 + 9] = b"TESTSTAFF"
    open(slice_path, "wb").write(buf)

    n = [0]; bad = [0]
    def chk(name, cond, extra=""):
        n[0] += 1
        print(("PASS " if cond else "FAIL ") + name + ("  " + extra if extra else ""))
        if not cond: bad[0] += 1

    chk("iso_load region", json.loads(g["iso_load"]()).get("region") == "ntsc-u")
    mp = json.loads(g["iso_maps"]())
    chk("iso_maps ranks/elements/armor", "ranks" in mp and "elements" in mp and "head" in mp["armor"])

    # ---- Item name corrections (issue #52): the save editor's (cat, id) names
    # come from DROP_TABLE. Verified against the game: 9:13 is Eye Drops (JP
    # name in the item record, and the game shows it as its own item), not a
    # second Medicine; 5:33 is the Attack Ring and 5:45 the Defense Ring;
    # 9:40 is Deluxe Full Course and 9:41 is an empty record (all zero bytes
    # in the heal-price table), so it is named None like the empty category.
    nm = json.loads(g["save_item_names"]())["items"]
    chk("save name 9:13 is Eye Drops", nm.get("9:13") == "Eye Drops", str(nm.get("9:13")))
    chk("save name 9:38 is Seafood Rice Bowl", nm.get("9:38") == "Seafood Rice Bowl")
    chk("save name 9:40 is Deluxe Full Course", nm.get("9:40") == "Deluxe Full Course")
    chk("save name 9:41 is the empty slot", nm.get("9:41") == "None")
    chk("save name 5:33 is Attack Ring", nm.get("5:33") == "Attack Ring")
    chk("save name 5:45 stays Defense Ring", nm.get("5:45") == "Defense Ring")
    # The ISO-side lists must agree with the save editor's names, so an item
    # is called the same thing on every screen.
    heal = F.res_json("s5_healprice_names.json")
    chk("heal price names match save names (cat 9)",
        all(heal[i] == nm[f"9:{i + 1}"] for i in range(41)))
    refen = F.res_json("s5_ref_english.json")
    chk("reference names match save names (cat 9)",
        all(refen["Healing Items"][i] == nm[f"9:{i + 1}"] for i in range(41)))
    asn = F.res_json("s5_armor_stat_names.json")
    gearsec = {"1": ("Gear: Head", "head"), "2": ("Gear: Body", "body"),
               "3": ("Gear: Arm", "arm"), "4": ("Gear: Foot", "foot"),
               "5": ("Accessories", "accessory")}
    agree = all(nm.get(f"{cat}:{i}") == n and asn[sec][str(i - 1)] == n
                for cat, (rkey, sec) in gearsec.items()
                for i, n in enumerate(refen[rkey], 1))
    chk("gear names agree across save, reference and gear lists", agree)
    itn = F.res_json("s5_item_names.json")
    chk("item detail names match save names (cat 9)",
        all(itn[str(i)]["name"] == nm[f"9:{i + 1}"] for i in range(40)))
    chk("iso_char stats table", "stats" in json.loads(g["iso_char"](11))["tables"])
    chk("iso_setchar ok", json.loads(g["iso_setchar"](json.dumps({"id": 11}),
        json.dumps([{"table": "stats", "field": "HP", "value": 88}]))).get("ok") is True)
    hp = next(f["value"] for f in json.loads(g["iso_char"](11))["tables"]["stats"] if f["label"] == "HP")
    chk("HP write persisted", hp == 88, "HP=%d" % hp)
    chk("iso_chars hasStats", "hasStats" in json.loads(g["iso_chars"]())["chars"][0])
    chk("iso_spell fields", "fields" in json.loads(g["iso_spell"](0)))
    chk("iso_setspell ok", json.loads(g["iso_setspell"](json.dumps({"id": 0}),
        json.dumps([{"field": "Power / heal (u16)", "value": 123}]))).get("ok") is True)
    chk("iso_gear list", "items" in json.loads(g["iso_gear"]("body")))
    chk("iso_gearitem fields", "fields" in json.loads(g["iso_gearitem"]("body", 0)))
    chk("iso_setgear ok", json.loads(g["iso_setgear"](json.dumps({"slot": "body", "id": 0}),
        json.dumps([{"field": "DEF", "value": 10}]))).get("ok") is True)
    chk("iso_mp groups", "groups" in json.loads(g["iso_mp"]()))
    chk("iso_setmp ok", json.loads(g["iso_setmp"](0, 0, 42)).get("ok") is True)
    chk("iso_prices removed (#30)", "iso_prices" not in g and "iso_setprice" not in g)
    # ---- Issue #22 reframe: weapon growth resolves through the Weapon id.
    def _growth(cid):
        t = json.loads(g["iso_char"](cid))["tables"].get("weapon growth")
        return [f["value"] for f in t] if t else None
    chk("weapon growth resolves via Weapon id 37 for the Prince (#22)",
        _growth(0) == list(range(10, 170, 10)), str(_growth(0)))
    chk("weapon growth present for id 81, gate removed (#22)",
        _growth(81) == [5] * 16, str(_growth(81)))
    chk("no weapon growth for a Weapon id 0 character (#22)", _growth(1) is None)
    chk("weapon growth write blocked for Weapon id 0 (#22)",
        "error" in json.loads(g["iso_setchar"](json.dumps({"id": 1}),
            json.dumps([{"table": "weapon growth", "field": "Sharpen Lv1 attack", "value": 5}]))))
    chk("iso_setchar weapon growth via id 81 ok (#22)",
        json.loads(g["iso_setchar"](json.dumps({"id": 81}),
            json.dumps([{"table": "weapon growth", "field": "Sharpen Lv1 attack", "value": 99}]))).get("ok") is True)
    chk("the edit is shared by every user of record 51 (#22)",
        _growth(69)[0] == 99 and _growth(81)[0] == 99, str(_growth(69)[:2]))
    _eq0 = {f["label"]: f["value"] for f in json.loads(g["iso_char"](0))["tables"]["starting equipment"]}
    chk("starting equipment reframed: level, Weapon id, armor (#22)",
        (_eq0["Starting level"], _eq0["Weapon id"], _eq0["Head"], _eq0["Body"],
         _eq0["Arm (gloves)"], _eq0["Feet"]) == (3, 37, 1, 21, 2, 13), str(_eq0))
    chk("Weapon id write past 81 is refused (#22)",
        "error" in json.loads(g["iso_setchar"](json.dumps({"id": 1}),
            json.dumps([{"table": "starting equipment", "field": "Weapon id", "value": 82}]))))
    chk("Weapon id 81 write ok and attaches the record (#22)",
        json.loads(g["iso_setchar"](json.dumps({"id": 1}),
            json.dumps([{"table": "starting equipment", "field": "Weapon id", "value": 81}]))).get("ok") is True
        and _growth(1) == [0] * 16)
    # the weapon CSV sheet is keyed by weapon record id, not character id
    _wexp = json.loads(g["iso_csvexport"]("char-weapon"))
    import csv as _csv2, io as _io2
    _wrows = list(_csv2.reader(_io2.StringIO(_wexp["csv"])))
    chk("char-weapon sheet lists all 82 weapon records (#22)",
        len(_wrows) - 1 == 82, str(len(_wrows) - 1))
    _r37 = next(r for r in _wrows[1:] if r[0] == "37")
    chk("char-weapon row 37 carries record 37 growth (#22)",
        [int(x) for x in _r37[2:]] == list(range(10, 170, 10)), str(_r37[:4]))
    _r37[2] = "111"
    _buf2 = _io2.StringIO(); _w2 = _csv2.writer(_buf2); _w2.writerows(_wrows)
    json.loads(g["iso_csvimport"]("char-weapon", _buf2.getvalue()))
    chk("char-weapon import lands in record 37, not character 37 (#22)",
        _growth(0)[0] == 111, str(_growth(0)[:2]))
    # real-disc anchors (WEAPON_GROWTH.md): W bytes + shared curves + users
    _real = os.environ.get("S5_ISO") or os.path.join(WEB, "..", "ISO", "suikoden5-us.iso")
    if os.path.exists(_real):
        import s5patch as _P
        with _P.Iso(_real) as _h:
            _anchors = {0: 37, 20: 35, 3: 62, 112: 78, 84: 3, 81: 51, 90: 60, 96: 30}
            chk("real-disc Weapon id anchors decode (#22)",
                all(_P.weapon_id_for_char(_h, c) == w for c, w in _anchors.items()),
                str({c: _P.weapon_id_for_char(_h, c) for c in _anchors}))
            _curveC = [10, 20, 35, 50, 75, 90, 110, 125, 140, 160, 170, 180, 190, 210, 230, 250]
            _curveA = [10, 15, 30, 45, 55, 75, 110, 120, 130, 150, 165, 180, 200, 210, 220, 230]
            _curveD = [20, 30, 45, 60, 80, 100, 120, 135, 145, 160, 170, 185, 210, 220, 230, 245]
            chk("real-disc shared curves: Sialeeds/Maroon/Lun C, Lelei A, Kisara D (#22)",
                _P.read_weapon_record(_h, 78)["growth"] == _curveC
                and _P.read_weapon_record(_h, 51)["growth"] == _curveC
                and _P.read_weapon_record(_h, 60)["growth"] == _curveC
                and _P.read_weapon_record(_h, 3)["growth"] == _curveA
                and _P.read_weapon_record(_h, 30)["growth"] == _curveD)
            chk("real-disc record 3 users are Cius + Lelei (#22)",
                [u["id"] for u in _P.read_weapon_record(_h, 3)["users"]] == [36, 84],
                str(_P.read_weapon_record(_h, 3)["users"]))
            _eqp = {f["label"]: f["value"] for f in _P.read_character(_h, 0)["starting equipment"]}
            chk("real-disc Prince equipment values unchanged by the reframe (#22)",
                (_eqp["Starting level"], _eqp["Weapon id"], _eqp["Head"], _eqp["Body"],
                 _eqp["Arm (gloves)"], _eqp["Feet"]) == (3, 37, 1, 21, 2, 13), str(_eqp))
    else:
        print("SKIP real-disc weapon anchor checks: no real ISO")
    chk("iso_reference dict", isinstance(json.loads(g["iso_reference"]()), dict))
    chk("iso_enemies", "enemies" in json.loads(g["iso_enemies"]()))
    chk("iso_runes", "runes" in json.loads(g["iso_runes"]()))
    chk("iso_skillfx", "skills" in json.loads(g["iso_skillfx"]()))
    chk("iso_setname ok", json.loads(g["iso_setname"](0, "Test")).get("ok") is True)
    chk("iso_hardmode ok", json.loads(g["iso_hardmode"](2.0)).get("ok") is True)
    chk("iso_hmrestore ok", json.loads(g["iso_hmrestore"]()).get("ok") is True)

    # ---- Excel / CSV round-trip and the enemy scaler (issues #3 and #5).
    # Give the fabricated slice a few enemies, including one whose HP cannot survive
    # being tripled (u16 tops out at 65535) and one that lands in the old 60000 blind
    # spot, which used to erase the record from the list and the next import.
    import s5patch as P, io, csv as _csv
    SEED = {1: 80, 2: 9000, 3: 21000, 4: 30000}
    with P.Iso(slice_path, writable=True) as h:
        for eid, hp in SEED.items():
            a = P.enemy_addr(eid)
            h.wu(a + 0x01, 1, 30); h.wu(a + 0x02, 2, hp); h.wu(a + 0x04, 2, 300)
    chk("iso_csvdatasets lists enemies", "enemies" in json.loads(g["iso_csvdatasets"]())["datasets"])
    ex = json.loads(g["iso_csvexport"]("enemies"))
    chk("iso_csvexport ok", ex.get("ok") is True and ex["filename"] == "s5_enemies.csv")
    rows = list(_csv.reader(io.StringIO(ex["csv"]))); hdr, bodyrows = rows[0], rows[1:]
    chk("export lists every seeded enemy",
        {int(r[0]) for r in bodyrows} >= set(SEED), str(sorted(int(r[0]) for r in bodyrows)))
    hp_i = hdr.index("HP")
    for r in bodyrows: r[hp_i] = str(int(r[hp_i]) * 3)       # the reporter's edit: x3 HP
    buf = io.StringIO(); w = _csv.writer(buf); w.writerow(hdr); w.writerows(bodyrows)
    edited = buf.getvalue()
    im = json.loads(g["iso_csvimport"]("enemies", edited))
    chk("x3 HP import writes every row", im.get("changed") == len(SEED), str(im.get("changed")))
    chk("oversized values are capped, not errors", im.get("errorCount") == 0 and im.get("clamped") == 1,
        "clamped=%s errors=%s" % (im.get("clamped"), im.get("errors")))
    with P.Iso(slice_path) as h:
        got = {e["id"]: e["hp"] for e in P.read_enemies(h)}
    chk("HP past the old 60000 ceiling stays listed", got.get(3) == 63000, str(got.get(3)))
    chk("HP that cannot fit caps at 65535", got.get(4) == 65535, str(got.get(4)))
    again = json.loads(g["iso_csvimport"]("enemies", edited))
    chk("re-importing the same sheet reports no unknown ids", again.get("errorCount") == 0,
        str(again.get("errors")))
    # UTF-8 BOM (what Excel writes) must not look like a broken 'id' header
    chk("BOM'd sheet is accepted", json.loads(g["iso_csvimport"]("enemies", "﻿" + edited))
        .get("errorCount") == 0)
    chk("a sheet with no id column is rejected",
        "error" in json.loads(g["iso_csvimport"]("enemies", "nope,HP\n1,5\n")))
    # The enemy sheet into the character-stats table (the dropdown's default) used to
    # write hundreds of enemy numbers into u8 character stats before erroring out.
    wrong = json.loads(g["iso_csvimport"]("char-stats", edited))
    chk("enemy sheet is refused by the character table",
        "error" in wrong and "Enemies" in wrong["error"], str(wrong)[:120])
    with P.Iso(slice_path) as h:
        dinn = h.ru(P.table_addr("stats", 11), 1)
    chk("the refused import wrote nothing", dinn == 88, str(dinn))   # still the HP set above
    # every exported sheet must identify as its own table, or the guard is a nuisance —
    # and re-importing it unedited must be a clean no-op, not a pile of errors
    for ds in json.loads(g["iso_csvdatasets"]())["datasets"]:
        text = json.loads(g["iso_csvexport"](ds))["csv"]
        back = json.loads(g["iso_csvimport"](ds, text))
        chk("%s round-trips into its own table" % ds,
            "error" not in back and back.get("errorCount") == 0, str(back)[:120])

    # ---- Gear CSV byte identity (issue #25 regression): the disc's gear tables
    # hold NEGATIVE signed stat bytes (head-gear Speed penalties down to -8).
    # An unedited export/import round trip must preserve them exactly; the
    # pre-fix importer capped signed values at 0 and silently destroyed them.
    # The all-datasets loop above only asserts the import reports no errors,
    # which a zeroing bug would also satisfy, so compare the bytes themselves.
    head_base, head_count = F.ARMOR_TABLES["head"]
    spd_off = next(o for (l, o, w, s) in F.ARMOR_FIELDS if l == "Speed")
    with P.Iso(slice_path, writable=True) as h:
        h.wu(head_base + 3 * F.ARMOR_STRIDE + spd_off, 1, 0xFB)   # Speed -5
    head_before = P.Iso(slice_path).rd(head_base, head_count * F.ARMOR_STRIDE)
    hexport = json.loads(g["iso_csvexport"]("gear-head"))["csv"]
    hrows = list(_csv.reader(io.StringIO(hexport)))
    hidx = {name: i for i, name in enumerate(hrows[0])}
    row4 = next(r for r in hrows[1:] if r[hidx["id"]] == "4")
    chk("gear CSV renders the planted penalty as -5",
        row4[hidx["Speed"]] == "-5", row4[hidx["Speed"]])
    hback = json.loads(g["iso_csvimport"]("gear-head", hexport))
    head_after = P.Iso(slice_path).rd(head_base, head_count * F.ARMOR_STRIDE)
    chk("unedited gear round trip is byte-identical (negatives preserved)",
        "error" not in hback and head_after == head_before,
        "changed=%s" % hback.get("changed"))
    # and a gear value edit through the sheet lands on exactly one byte
    body_base, body_count = F.ARMOR_TABLES["body"]
    def_off = next(o for (l, o, w, s) in F.ARMOR_FIELDS if l == "DEF")
    body_before = P.Iso(slice_path).rd(body_base, body_count * F.ARMOR_STRIDE)
    bexport = json.loads(g["iso_csvexport"]("gear-body"))["csv"]
    brows = list(_csv.reader(io.StringIO(bexport)))
    bidx = {name: i for i, name in enumerate(brows[0])}
    for r in brows[1:]:
        if r[bidx["id"]] == "5":
            r[bidx["DEF"]] = "88"
    buf = io.StringIO(); w = _csv.writer(buf); w.writerows(brows)
    json.loads(g["iso_csvimport"]("gear-body", buf.getvalue()))
    body_after = P.Iso(slice_path).rd(body_base, body_count * F.ARMOR_STRIDE)
    bdiff = [i for i in range(len(body_before)) if body_before[i] != body_after[i]]
    chk("gear CSV edit lands on exactly the DEF byte",
        bdiff == [4 * F.ARMOR_STRIDE + def_off]
        and body_after[4 * F.ARMOR_STRIDE + def_off] == 88, str(bdiff[:5]))

    # ---- Spells & Runes sheets. Both tables are mostly CODES (element, target, status,
    # and a rune's start-spell id), so the import has to refuse an unknown one rather than
    # cap it the way a stat is capped — a capped code is a different spell, silently.
    ds_all = json.loads(g["iso_csvdatasets"]())
    chk("spells and runes are offered as tables",
        {"spells", "runes"} <= set(ds_all["datasets"]), str(list(ds_all["datasets"])))
    chk("the coded columns ship a legend",
        ds_all.get("legends", {}).get("spells") and ds_all["legends"].get("runes"))

    sp = list(_csv.reader(io.StringIO(json.loads(g["iso_csvexport"]("spells"))["csv"])))
    hdr, bodyrows = sp[0], sp[1:]
    chk("spell sheet lists every spell", len(bodyrows) == F.SPELL_COUNT, str(len(bodyrows)))
    chk("spell sheet carries the spell fields",
        {"Element", "Power / heal (u16)", "Target", "Status"} <= set(hdr), str(hdr))
    el, pw, tg = hdr.index("Element"), hdr.index("Power / heal (u16)"), hdr.index("Target")
    edit = [r[:] for r in bodyrows]
    edit[7][el], edit[7][pw], edit[7][tg] = "1", "400", "12"        # Fire, 400 power, all enemies
    def sheet(header, rs):
        b = io.StringIO(); w = _csv.writer(b); w.writerow(header); w.writerows(rs)
        return b.getvalue()
    im = json.loads(g["iso_csvimport"]("spells", sheet(hdr, edit)))
    chk("spell edits are written", im.get("changed") == 3 and im.get("errorCount") == 0, str(im))
    with P.Iso(slice_path) as h:
        f7 = {x["label"]: x["value"] for x in P.read_spell(h, 7)}
    chk("spell row lands on the right record",
        (f7["Element"], f7["Power / heal (u16)"], f7["Target"]) == (1, 400, 12), str(f7))
    badrows = [r[:] for r in bodyrows]
    badrows[9][el] = "99"; badrows[9][pw] = "250"  # bogus element beside a good power
    im = json.loads(g["iso_csvimport"]("spells", sheet(hdr, badrows)))
    chk("an unknown element code is refused, not capped",
        im.get("errorCount") == 1 and im.get("clamped") == 0, str(im)[:160])
    with P.Iso(slice_path) as h:
        f9 = {x["label"]: x["value"] for x in P.read_spell(h, 9)}
    chk("the refused cell is skipped but its row still applies",
        f9["Element"] == 0 and f9["Power / heal (u16)"] == 250, str(f9))

    rn = list(_csv.reader(io.StringIO(json.loads(g["iso_csvexport"]("runes"))["csv"])))
    rhdr, rrows = rn[0], rn[1:]
    chk("rune sheet lists every grant record",
        len(rrows) == F.RUNE_GRANT_COUNT, str(len(rrows)))
    chk("rune sheet leaves out the synthetic runes",
        max(int(r[0]) for r in rrows) < F.SYNTH_RUNE_BASE)
    st, cnt = rhdr.index("Start spell"), rhdr.index("Spell count")
    redit = [r[:] for r in rrows]
    redit[2][st], redit[2][cnt] = "40", "5"
    im = json.loads(g["iso_csvimport"]("runes", sheet(rhdr, redit)))
    chk("rune spell-set edits are written", im.get("changed") == 2 and im.get("errorCount") == 0,
        str(im))
    with P.Iso(slice_path) as h:
        r2 = {x["label"]: x["value"] for x in P.read_rune(h, int(rrows[2][0]))}
    chk("the rune now teaches the new spell run",
        (r2["Start spell"], r2["Spell count"]) == (40, 5), str(r2))
    rbadrows = [r[:] for r in rrows]
    rbadrows[3][st] = "200"                        # past the end of the spell table
    im = json.loads(g["iso_csvimport"]("runes", sheet(rhdr, rbadrows)))
    with P.Iso(slice_path) as h:
        r3 = {x["label"]: x["value"] for x in P.read_rune(h, int(rrows[3][0]))}
    chk("a start spell past the spell table is refused",
        im.get("errorCount") == 1 and r3["Start spell"] == int(rrows[3][st]), str(im)[:160])
    chk("the spell sheet is refused by the rune table",
        "error" in json.loads(g["iso_csvimport"]("runes", sheet(hdr, edit))))

    # enemy scaler: baseline is exact, re-applying never compounds
    before = {eid: hp for eid, hp in SEED.items()}
    json.loads(g["iso_esrestore"]())                     # clear any earlier baseline
    with P.Iso(slice_path, writable=True) as h:
        for eid, hp in SEED.items(): h.wu(P.enemy_addr(eid) + 0x02, 2, hp)
    sc = json.loads(g["iso_enemyscale"](2.0, 3.0))
    chk("iso_enemyscale ok", sc.get("ok") is True and sc.get("count") >= len(SEED), str(sc))
    with P.Iso(slice_path) as h:
        hp3 = h.ru(P.enemy_addr(3) + 0x02, 2); atk3 = h.ru(P.enemy_addr(3) + 0x04, 2)
    chk("HP takes its own multiplier", hp3 == 21000 * 3, str(hp3))
    chk("other stats take the stat multiplier", atk3 == 600, str(atk3))
    json.loads(g["iso_enemyscale"](2.0, 3.0))           # re-apply: must not compound
    with P.Iso(slice_path) as h: chk("re-applying does not compound",
        h.ru(P.enemy_addr(3) + 0x02, 2) == 21000 * 3)
    chk("iso_esrestore ok", json.loads(g["iso_esrestore"]()).get("ok") is True)
    with P.Iso(slice_path) as h:
        back = {eid: h.ru(P.enemy_addr(eid) + 0x02, 2) for eid in SEED}
    chk("restore puts every enemy back exactly", back == before, str(back))

    # ---- Character growth scaler (issue #13): the starting-stat scaler's other
    # half. It must scale ONLY the growth fields (stats offsets 9-17), remember a
    # baseline so re-applying never compounds, and restore exactly.
    with P.Iso(slice_path, writable=True) as h:
        a11 = P.table_addr("stats", 11)
        for i in range(9): h.wu(a11 + 9 + i, 1, 10 + i)     # Dinn growths: 10..18
    chk("iso_growthscale ok", json.loads(g["iso_growthscale"](2.0)).get("ok") is True)
    with P.Iso(slice_path) as h:
        grew = [h.ru(a11 + 9 + i, 1) for i in range(9)]
        base_stats = [h.ru(a11 + i, 1) for i in range(9)]
    chk("growths doubled", grew == [20 + 2 * i for i in range(9)], str(grew))
    chk("starting stats untouched by the growth scaler",
        base_stats == [88, 30, 5, 5, 5, 1, 5, 10, 5], str(base_stats))
    json.loads(g["iso_growthscale"](2.0))                    # re-apply: no compounding
    with P.Iso(slice_path) as h:
        chk("re-applying the growth scaler does not compound",
            [h.ru(a11 + 9 + i, 1) for i in range(9)] == grew)
    chk("out-of-range growth factor is refused",
        "error" in json.loads(g["iso_growthscale"](0.05)))
    with P.Iso(slice_path) as h:
        chk("the refused factor wrote nothing",
            [h.ru(a11 + 9 + i, 1) for i in range(9)] == grew)
    chk("iso_gsrestore ok", json.loads(g["iso_gsrestore"]()).get("count") == 120)
    with P.Iso(slice_path) as h:
        chk("growth restore is exact",
            [h.ru(a11 + 9 + i, 1) for i in range(9)] == [10 + i for i in range(9)])
    chk("growth restore with no baseline is a no-op",
        json.loads(g["iso_gsrestore"]()).get("count") == 0)

    # ---- Gear sheets (issue #25): one CSV dataset per armor slot, keyed by the
    # equip id the Gear tab shows. Signed stat bonuses must round-trip as signed
    # (a Speed penalty of -7 is real data, not an error), and out-of-range values
    # cap to the field's own range instead of failing.
    ds_all = json.loads(g["iso_csvdatasets"]())
    chk("gear tables are offered",
        {"gear-head", "gear-body", "gear-arm", "gear-foot", "gear-accessory"}
        <= set(ds_all["datasets"]), str(sorted(ds_all["datasets"])))
    chk("gear sheets ship a legend", bool(ds_all.get("legends", {}).get("gear-body")))
    gb = list(_csv.reader(io.StringIO(json.loads(g["iso_csvexport"]("gear-body"))["csv"])))
    ghdr, grows = gb[0], gb[1:]
    chk("gear sheet lists every body piece", len(grows) == F.ARMOR_TABLES["body"][1],
        str(len(grows)))
    chk("gear sheet is keyed by equip id", [int(r[0]) for r in grows[:3]] == [1, 2, 3],
        str([r[0] for r in grows[:3]]))
    chk("gear sheet carries the armor fields",
        {"Buy price", "DEF", "SPD penalty", "Speed", "Sun ATK", "Counter %"} <= set(ghdr),
        str(ghdr))
    dfc, spd, buy = ghdr.index("DEF"), ghdr.index("Speed"), ghdr.index("Buy price")
    gedit = [r[:] for r in grows]
    gedit[0][dfc], gedit[0][spd] = "42", "-7"                # DEF up, a signed penalty
    im = json.loads(g["iso_csvimport"]("gear-body", sheet(ghdr, gedit)))
    chk("gear edits are written", im.get("changed") == 2 and im.get("errorCount") == 0, str(im)[:160])
    gi = json.loads(g["iso_gearitem"]("body", 0))
    gvals = {f["label"]: f["value"] for f in gi["fields"]}
    chk("gear row lands on stat id 0 (equip id 1)",
        gvals["DEF"] == 42 and gvals["Speed"] == -7, str(gvals)[:120])
    neg = [r[:] for r in grows]; neg[0][spd] = "-200"        # past the s8 floor
    im = json.loads(g["iso_csvimport"]("gear-body", sheet(ghdr, neg)))
    chk("a signed value caps at the field's own floor",
        im.get("clamped") == 1 and im.get("errorCount") == 0, str(im)[:160])
    gi = json.loads(g["iso_gearitem"]("body", 0))
    chk("the cap wrote -128, not 0",
        {f["label"]: f["value"] for f in gi["fields"]}["Speed"] == -128)
    oob = json.loads(g["iso_csvimport"]("gear-body", "id,DEF\n999,5\n"))
    chk("an unknown gear id is an error, not a write",
        oob.get("errorCount") == 1 and oob.get("changed") == 0, str(oob)[:140])
    chk("the gear sheet is refused by the enemies table",
        "error" in json.loads(g["iso_csvimport"]("enemies", sheet(ghdr, grows))))
    json.loads(g["iso_csvimport"]("gear-body", sheet(ghdr, grows)))   # leave the slice stock

    # ---- the enemy table has an END, and everything past it belongs to something else.
    # F.ENEMY_MAX was 584 against a 219-record table, so the editor listed ~210 rows of
    # unrelated ELF data as enemies (ELF text at the near end, the verified skill-effect
    # table at the far end) and the scaler happily multiplied all of it.
    chk("the enemy table clears the skill-effect table",
        F.ENEMY_BASE + F.ENEMY_MAX * F.ENEMY_STRIDE <= F.SKILLFX_BASE,
        "enemies end %#x, skillfx %#x" % (F.ENEMY_BASE + F.ENEMY_MAX * F.ENEMY_STRIDE, F.SKILLFX_BASE))
    pal_end = F._PAL["enemy"] + F.ENEMY_MAX * F.ENEMY_STRIDE   # same check, PAL layout
    chk("PAL enemy table clears PAL skillfx", pal_end <= F._PAL["skillfx"],
        "enemies end %#x, skillfx %#x" % (pal_end, F._PAL["skillfx"]))
    chk("the roster stops at the last named enemy", F.ENEMY_MAX == 219, str(F.ENEMY_MAX))
    names = F.res_json("s5_enemy_names.json")
    stray = sorted(int(k) for k in names if int(k) >= F.ENEMY_MAX)
    chk("no enemy name points past the table", not stray, str(stray))

    # a phantom id is out of bounds for a sheet import, whatever the sheet says
    ph = 223
    with P.Iso(slice_path, writable=True) as h:
        h.wu(P.enemy_addr(ph) + 0x02, 2, 30000)       # looks exactly like a record
    with P.Iso(slice_path) as h:
        chk("a slot past the table is not listed as an enemy",
            ph not in {e["id"] for e in P.read_enemies(h)})
    oob = json.loads(g["iso_csvimport"]("enemies", "id,HP\n%d,5\n" % ph))
    chk("a sheet cannot write past the table", oob.get("errorCount") == 1 and oob.get("changed") == 0,
        str(oob)[:140])
    with P.Iso(slice_path) as h:
        chk("the out-of-range row left the disc alone", h.ru(P.enemy_addr(ph) + 0x02, 2) == 30000)

    # a sidecar written by the old build still holds those bytes: scaling again puts
    # them back rather than re-scaling data that was never an enemy
    side = slice_path + ".enemyscale.json"
    json.dump({str(ph): [1234] + [0] * 9}, open(side, "w"))
    with P.Iso(slice_path, writable=True) as h: h.wu(P.enemy_addr(ph) + 0x02, 2, 65535)
    sc2 = json.loads(g["iso_enemyscale"](2.0, 2.0))
    chk("scaling repairs a stale out-of-range slot", sc2.get("repaired") == 1, str(sc2)[:140])
    with P.Iso(slice_path) as h:
        chk("the repaired slot holds its original bytes", h.ru(P.enemy_addr(ph) + 0x02, 2) == 1234)
    chk("the repaired slot is dropped from the baseline",
        str(ph) not in json.load(open(side)))
    json.loads(g["iso_esrestore"]())
    em = json.loads(g["iso_exportmod"](""))
    chk("iso_exportmod recipe", em.get("ok") is True and em["mod"]["patchCount"] > 0)
    # the recipe offset for the Dinn HP write must be the verified absolute ISO offset
    off_hp = F.TABLES["stats"][0] + 11 * F.TABLES["stats"][1]  # + 0 (HP)
    # It may sit inside a longer run rather than start one: once the growth scaler
    # (issue #13) has also written the growth bytes, the journal coalesces the whole
    # stats block into a single run, so check coverage, not run starts.
    covered = any(p["off"] <= off_hp < p["off"] + len(p["new"]) // 2
                  for p in em["mod"]["patches"])
    chk("recipe includes Dinn HP offset", covered, hex(off_hp))

    # ---- Sacrificial Buddha in Starting Items (issue #27): it has no name copy in
    # the held-item pools, so the catalog entry uses the item database's own name
    # pointer for it. That pointer is verified against the real disc: entry 9 of the
    # stride-4 name-pointer table (file 0x491FB4) must be the catalog value, and the
    # string it points at must be the Buddha's JP name right after Jizo's.
    held = mp["held"]
    chk("Buddha is in the starting-items catalog", held.get("5129416") == "Sacrificial Buddha",
        str(held.get("5129416")))
    chk("Jizo catalog pointer unchanged", held.get("5133800") == "Sacrificial Jizo")

    # ---- Starting Items catalog completeness (issue #54): the catalog used
    # to offer only the items that appear in stock loadouts, under names
    # translated separately from the rest of the editor (Mantle for Cape,
    # Chanchanyaki for Grilled Salmon), so most items could not be found by
    # the name every other screen uses. It now covers every entry of the
    # five name-pointer tables the roster builder resolves (func_002CE6C0:
    # categories 5, 9, 10, 11, 18), named exactly as the save editor names
    # them (nm above is save_item_names, built from the same drop table).
    chk("starting-items catalog covers all 115 items plus Nothing",
        len(held) == 116, str(len(held)))
    chk("starting-items names are unique", len(set(held.values())) == 116)
    chk("starting-items names match the save editor names",
        set(held.values()) == {nm[f"{c}:{i}"] for c, cnt in
                               ((5, 49), (9, 40), (10, 12), (11, 2), (18, 12))
                               for i in range(1, cnt + 1)} | {"Nothing"})
    chk("Cape is in the starting-items catalog", "Cape" in held.values())
    chk("Kindness Rain S is in the starting-items catalog",
        "Kindness Rain S" in held.values())
    pal_held = F.res_json("s5_held_items_pal.json")["map"]
    chk("PAL starting-items catalog covers the same 115 items",
        len(pal_held) == 116 and set(pal_held.values()) == set(held.values()))
    real_iso = os.environ.get("S5_ISO") or os.path.join(WEB, "..", "ISO", "suikoden5-us.iso")
    if os.path.exists(real_iso):
        with open(real_iso, "rb") as fh:
            fh.seek(0x491FB4 + 9 * 4)
            tab9 = int.from_bytes(fh.read(4), "little")
            fh.seek(0x491FB4 + 8 * 4)
            tab8 = int.from_bytes(fh.read(4), "little")
            fh.seek(tab9 - 0x52700)
            nm9 = fh.read(16).split(b"\x00")[0]
            fh.seek(tab8 - 0x52700)
            nm8 = fh.read(16).split(b"\x00")[0]
        chk("catalog Buddha pointer is the item name-table entry 9", tab9 == 5129416, hex(tab9))
        chk("entry 9 names the Buddha (JP)", nm9.decode("shift_jis") == "身代わり如来",
            nm9.decode("shift_jis"))
        chk("entry 8 names the Jizo (JP)", nm8.decode("shift_jis") == "身代わり地蔵",
            nm8.decode("shift_jis"))
    else:
        print("SKIP Buddha pointer checks: no real ISO")
    if os.path.exists(real_iso):
        # Every item in the five resolver tables must be offered in the
        # catalog, and every catalog pointer must resolve (by its JP name
        # string, which is how the builder matches it) to a table item.
        tables54 = {5: (0x4E4380, 49), 9: (0x4E46B0, 40), 10: (0x4E4870, 12),
                    11: (0x4E48D0, 2), 18: (0x4E4980, 12)}
        with open(real_iso, "rb") as fh:
            def word54(va):
                fh.seek(va - 0x52700)
                return int.from_bytes(fh.read(4), "little")
            def jp54(ptr):
                fh.seek(ptr - 0x52700)
                return fh.read(48).split(b"\x00")[0].decode("shift_jis")
            table_jp = {jp54(word54(base + i * 4))
                        for base, cnt in tables54.values()
                        for i in range(1, cnt + 1)}
            held_jp = {jp54(int(p)) for p in held}
        chk("every resolver-table item is in the catalog",
            table_jp <= held_jp, f"{len(table_jp)} table items")
        chk("every catalog pointer resolves to a table item",
            held_jp <= table_jp | {""})
    # and the value round-trips through the real write path on the slice
    chk("iso_setchar starting item ok", json.loads(g["iso_setchar"](json.dumps({"id": 11}),
        json.dumps([{"table": "starting items", "field": "Item 1", "value": 5129416}]))).get("ok") is True)
    it1 = next(f["value"] for f in json.loads(g["iso_char"](11))["tables"]["starting items"]
               if f["label"] == "Item 1")
    chk("Buddha pointer persisted", it1 == 5129416, str(it1))
    # a catalog entry added for issue #54 (Leather Cape was not in any stock
    # loadout) writes through the same path
    chk("iso_setchar new catalog item ok", json.loads(g["iso_setchar"](json.dumps({"id": 11}),
        json.dumps([{"table": "starting items", "field": "Item 2", "value": 5128096}]))).get("ok") is True)
    it2 = next(f["value"] for f in json.loads(g["iso_char"](11))["tables"]["starting items"]
               if f["label"] == "Item 2")
    chk("new catalog pointer persisted", it2 == 5128096, str(it2))

    # ---- Save-space rune ids: the save editor's name list follows the rune
    # DEFINITION table (file 0x4E6CD0, stride 0x46), whose record index is the
    # save byte. Verified against the real disc: the records the old equip-order
    # list could not account for (Darkness 20, White Rose 38, Fire Lizard 57,
    # Ice Dragon 58) sit exactly where the save list puts them, the calibration
    # anchors (Shrike 39, Godspeed 84, Sun 98) match, and the table ends at 98.
    if os.path.exists(real_iso):
        with open(real_iso, "rb") as fh:
            def defname(i):
                fh.seek(0x4E6CD0 + i * 0x46 + 4)
                return fh.read(0x42).split(b"\x00")[0].decode("shift_jis")
            anchors = {20: "闇の紋章", 38: "白いバラの紋章", 39: "もずの紋章",
                       41: "はやぶさの紋章", 57: "火とかげの紋章", 58: "氷竜の紋章",
                       84: "真神行法の紋章", 98: "太陽の紋章"}
            for i, nm in anchors.items():
                chk(f"definition record {i} is {nm}", defname(i) == nm, defname(i))
            fh.seek(0x4E6CD0 + 99 * 0x46)
            rec99 = fh.read(0x46)
            chk("definition table ends at record 98",
                  rec99[3] == 0 and rec99[4] == 0, rec99[:8].hex())
    else:
        print("SKIP definition-table checks: no real ISO")

    # ---- field models: the swap is a pointer repoint, and Reset must restore it exactly
    mods = json.loads(g["iso_models"]())
    rows = mods["models"]
    chk("iso_models row count", len(rows) == F.MODEL_PTR_COUNT, str(len(rows)))
    chk("model id 2 is pc001c", rows[2]["file"] == "pc001c.rom", rows[2]["file"])
    chk("stock table reports no swaps", not any(r["changed"] for r in rows))
    chk("targets skip VOL_USR slots", all(t["file"].startswith("pc") for t in mods["targets"]),
        str(len(mods["targets"])))
    before = open(slice_path, "rb").read()[F.MODEL_PTR_BASE:F.MODEL_PTR_BASE + 4 * F.MODEL_PTR_COUNT]
    chk("iso_setmodel ok", json.loads(g["iso_setmodel"](2, 127)).get("ok") is True)
    swapped = json.loads(g["iso_models"]())["models"][2]
    chk("swap took", swapped["file"] == "pc127c.rom" and swapped["changed"], swapped["file"])
    chk("iso_setmodel reset ok", json.loads(g["iso_setmodel"](2, -1)).get("ok") is True)
    after = open(slice_path, "rb").read()[F.MODEL_PTR_BASE:F.MODEL_PTR_BASE + 4 * F.MODEL_PTR_COUNT]
    chk("reset restores the pointer table byte-for-byte", after == before)
    chk("out-of-range slot rejected", "error" in json.loads(g["iso_setmodel"](2, 9999)))
    chk("out-of-range model rejected", "error" in json.loads(g["iso_setmodel"](999, 1)))
    # a character's looks move together: in the fabricated slice every model is its own
    # character, so grouping is a no-op there — drive it through the engine directly.
    import s5patch as P
    with P.Iso(slice_path) as h: solo = P.model_group(h, 2)
    chk("group of a lone model is just itself", solo == [2], str(solo))
    grouped = json.loads(g["iso_setmodel"](2, 50, 1))
    chk("grouped write reports the ids it touched", grouped.get("ids") == [2], str(grouped.get("ids")))
    json.loads(g["iso_setmodel"](2, -1, 1))
    after2 = open(slice_path, "rb").read()[F.MODEL_PTR_BASE:F.MODEL_PTR_BASE + 4 * F.MODEL_PTR_COUNT]
    chk("grouped reset restores the pointer table too", after2 == before)

    print("\n%d/%d passed" % (n[0] - bad[0], n[0]))
    return 1 if bad[0] else 0

if __name__ == "__main__":
    try:
        sys.exit(main())
    finally:
        try: os.remove(slice_path)
        except OSError: pass
        for side in (".s5mod.json", ".hardmode.json", ".enemyscale.json", ".growthscale.json"):
            try: os.remove(slice_path + side)
            except OSError: pass
