"""Which of the client's own pictures belong to which dungeon -> data/dungeon_client.json (2026-11-29, the Journal).

    .venv\\Scripts\\python -I achieved_dungeon_art.py [--build <retail build>] [--forever <forever build>]

Forever's client holds the files of Blizzard's dungeon maps and dungeon journal, but its tables don't name them (UiMap
has no dungeon, the journal is empty). Retail's tables do: UiMap / UiMapAssignment (a floor's rectangle in the
instance's world coordinates), UiMapXMapArt / UiMapArtTile (its 12 tiles), JournalInstance (pictures), JournalEncounter
(a boss's floor and place, by name) and JournalEncounterCreature (its portrait). They come from wago.tools' CSV export,
cached under out/wago/<build>/. Only file ids, rectangles and places are read: nothing of the pictures is shipped, the
player's own client draws them.

Every file id is asked of the installed Forever client (wow-cli's CASC reader): what it doesn't hold is left out.

{ "retail", "forever": builds, "dungeons": { mapID: { "screen": [file, framed], "lore", "button", "back": file ids or
None, "floors": [ { "ui", "name", "tiles": [12 file ids], "rect": [xMin, yMin, xMax, yMax] } ] } },
  "bosses": { mapID: { lower-case name: { "ui", "x", "y" (percent) } } }, "portraits": { lower-case name: file },
  "journal": { JournalEncounter id: { "name", "map" } }, "instances": { JournalInstance id: mapID } }
"""
import concurrent.futures
import csv
import json
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import achieved_build_zoneart as zoneart  # noqa: E402
import achieved_dbcache as dbcache  # noqa: E402

OUT = HERE / "data" / "dungeon_client.json"
RETAIL = "12.1.5.70961"
FOREVER = "1.60.1.71139"
# The dungeons whose retail map is another building now (Scarlet Monastery's and Scholomance's old ones keep their own
# uiMaps, named here); the rest follow from UiMapAssignment. Order: the order you walk them.
FLOORS = {
    33: [310, 311, 312, 313, 314, 315, 316], 34: [225], 36: [291, 292], 43: [279], 47: [301], 48: [221, 222, 223],
    70: [230, 231], 90: [226, 227, 228, 229], 109: [220], 129: [300], 189: [302, 303, 304, 305], 209: [219],
    229: [250, 251, 252, 253, 254, 255], 230: [242, 243], 249: [248], 289: [306, 307, 308, 309], 309: [233],
    329: [317, 318], 349: [280, 281], 389: [213], 409: [232], 429: [239, 240, 235, 236, 237, 238],
    469: [287, 288, 289, 290], 509: [247], 531: [320, 319, 321], 533: [163, 165, 164, 162, 166, 167],
}


def rows(table: str, build: str) -> list[dict]:
    path = dbcache.fetch(dbcache.WAGO_URL.format(table=table, build=build), dbcache.OUT / "wago" / build / f"{table}.csv")
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class Client:
    """Does the installed Forever client hold this file?"""
    def __init__(self):
        found = sorted((HERE / "tools" / "wowuisim").glob("*/wow-cli.exe"))
        if not found:
            sys.exit("wow-cli not found under devenv/tools/wowuisim/ (see devenv/README.md)")
        self.exe, self.tmp = found[-1], pathlib.Path(tempfile.mkdtemp(prefix="achieved_art_"))
        self.env = dict(os.environ, WOW_INSTALL_PATH=r"C:\Program Files (x86)\World of Warcraft", WOW_SIM_NO_SOUND="1")

    def _ask(self, fid: int) -> bool:
        out = self.tmp / f"{fid}.blp"
        subprocess.run([str(self.exe), "--allow-ui-version-mismatch", "casc", "extract-fdid", str(fid), str(out)],
                       cwd=self.exe.parent, env=self.env, capture_output=True, timeout=120)
        ok = out.exists() and out.stat().st_size > 100 and out.read_bytes()[:3] == b"BLP"
        out.unlink(missing_ok=True)
        return ok

    def held(self, ids) -> set:
        ids = sorted({i for i in ids if i})
        with concurrent.futures.ThreadPoolExecutor(6) as pool:
            got = {i for i, ok in zip(ids, pool.map(self._ask, ids)) if ok}
        self.tmp.rmdir()
        return got


def collect(retail: str, forever: str) -> dict:
    ui = {int(r["ID"]): r for r in rows("UiMap", retail)}
    member = {int(r["UiMapID"]): r["Name_lang"] for r in rows("UiMapGroupMember", retail)}
    art = {}
    for r in rows("UiMapXMapArt", retail):
        art.setdefault(int(r["UiMapID"]), int(r["UiMapArtID"]))
    tiles = {}
    for r in rows("UiMapArtTile", retail):
        if r["LayerIndex"] == "0":
            tiles.setdefault(int(r["UiMapArtID"]), {})[(int(r["RowIndex"]), int(r["ColIndex"]))] = int(r["FileDataID"])
    rects = {}
    for r in rows("UiMapAssignment", retail):
        box = [float(r[f"Region_{i}"]) for i in (0, 1, 3, 4)]
        if abs(box[0]) < 19000 and box[2] > box[0] and box[3] > box[1]:
            rects.setdefault((int(r["UiMapID"]), int(r["MapID"])), box)
    maps = {r["ID"]: r for r in rows("Map", forever)}
    screens = {r["ID"]: r for r in rows("LoadingScreens", forever)}

    dungeons = {}
    for m in maps.values():
        mid = int(m["ID"])
        if m["InstanceType"] not in ("1", "2"):
            continue
        scr = zoneart.screen_of(m, screens)
        dungeons[mid] = {"screen": list(scr) if scr else None, "lore": None, "button": None, "back": None, "floors": [],
                         "name": m["MapName_lang"]}
    for mid, floors in FLOORS.items():
        for u in floors:
            t = tiles.get(art.get(u), {})
            if len(t) != 12 or (u, mid) not in rects:
                print(f"no floor {u} on map {mid}: {len(t)} tiles, rect {(u, mid) in rects}")
                continue
            dungeons[mid]["floors"].append({"ui": u, "name": member.get(u) or ui[u]["Name_lang"], "rect": rects[(u, mid)],
                                            "tiles": [t[k] for k in sorted(t)]})
    inst = {int(r["ID"]): r for r in rows("JournalInstance", retail)}
    for r in inst.values():
        d = dungeons.get(int(r["MapID"]))
        if d and not d["lore"]:
            d["lore"], d["button"], d["back"] = (int(r[k]) or None for k in ("LoreFileDataID", "ButtonFileDataID", "BackgroundFileDataID"))
    # the new Scarlet Monastery and Scholomance (other maps in retail) lend the old ones their pictures
    for new, old in ((1004, 189), (1007, 289), (859, 309)):
        for r in inst.values():
            d = dungeons.get(old)
            if int(r["MapID"]) == new and d and not d["lore"]:
                d["lore"], d["button"], d["back"] = (int(r[k]) or None for k in ("LoreFileDataID", "ButtonFileDataID", "BackgroundFileDataID"))
    enc = {int(r["ID"]): r for r in rows("JournalEncounter", retail)}
    bosses, journal, portraits = {}, {}, {}
    for eid, r in enc.items():
        i = inst.get(int(r["JournalInstanceID"]))
        mid = int(i["MapID"]) if i else 0
        journal[eid] = {"name": r["Name_lang"], "map": mid, "enc": int(r["DungeonEncounterID"] or 0)}
        if mid in dungeons and int(r["UiMapID"] or 0) and float(r["Map_0"] or 0):
            bosses.setdefault(mid, {})[r["Name_lang"].lower()] = {
                "ui": int(r["UiMapID"]), "x": round(float(r["Map_0"]) * 100, 1), "y": round(float(r["Map_1"]) * 100, 1)}
    for r in sorted(rows("JournalEncounterCreature", retail), key=lambda r: (int(r["OrderIndex"]), int(r["ID"]))):
        f = int(r["FileDataID"] or 0)
        e = enc.get(int(r["JournalEncounterID"]))
        for name in {r["Name_lang"].lower(), e["Name_lang"].lower() if e and r["OrderIndex"] == "0" else r["Name_lang"].lower()}:
            if f:
                portraits.setdefault(name, f)

    ids = [x for d in dungeons.values() for x in (d["lore"], d["button"], d["back"], d["screen"] and d["screen"][0])]
    ids += [f["tiles"][k] for d in dungeons.values() for f in d["floors"] for k in (0, 5, 11)]
    ids += list(portraits.values())
    held = Client().held(ids)
    lost = {"pictures": 0, "floors": 0, "portraits": 0}
    for d in dungeons.values():
        for k in ("lore", "button", "back"):
            if d[k] and d[k] not in held:
                d[k] = None
                lost["pictures"] += 1
        if d["screen"] and d["screen"][0] not in held:
            d["screen"] = None
            lost["pictures"] += 1
        keep = [f for f in d["floors"] if all(f["tiles"][k] in held for k in (0, 5, 11))]
        lost["floors"] += len(d["floors"]) - len(keep)
        d["floors"] = keep
    lost["portraits"] = sum(1 for f in portraits.values() if f not in held)
    portraits = {n: f for n, f in sorted(portraits.items()) if f in held}
    print(f"files asked: {len(set(i for i in ids if i))}, not in Forever's client: {lost}")
    return {"retail": retail, "forever": forever, "dungeons": dungeons, "bosses": bosses, "portraits": portraits,
            "journal": journal, "instances": {i: int(r["MapID"]) for i, r in inst.items()}}


def main() -> None:
    args = sys.argv[1:]
    retail = args[args.index("--build") + 1] if "--build" in args else RETAIL
    forever = args[args.index("--forever") + 1] if "--forever" in args else FOREVER
    data = collect(retail, forever)
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    floors = sum(len(d["floors"]) for d in data["dungeons"].values())
    print(f"{OUT.name}: {len(data['dungeons'])} instances, {floors} floors, {len(data['portraits'])} portraits")


if __name__ == "__main__":
    main()
