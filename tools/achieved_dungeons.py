"""The Journal's dungeon records (2026-11-29, the user's ask: only what belongs to the dungeon, its quests, a map with the
bosses): what `achieved_build_loot.py` writes into the `dungeon` domain beyond Classic's boss lists.

Sources, each with its part:
- AllTheThings' Forever files (MIT; out/att/repo, `.contrib/.db/forever/dungeons & raids/`): per instance its lore, its
  wings, who drops what (bosses, rares, creatures with a drop of their own, chests, the whole instance's "zone drops")
  and the quests tied to it.
- ForeverDB's addon data (GPL-3.0 + credit; data/fdb_forever.json): Forever's encounter ids and their order, levels, what
  players saw each boss drop, floors made of the client's own minimap textures for Forever's new dungeons.
- CMaNGOS classic-db (GPL-3.0): Classic's encounters and credit creatures, spawns (a boss's place), and which creatures
  drop an item: an item something outside the instance drops too isn't the dungeon's own and is left out.
- Blizzard's tables and files (data/dungeon_client.json, achieved_dungeon_art.py): floors, pictures, portraits.

Forever gave many bosses new encounter ids (Rhahk'Zor: Classic 161, Forever 2741), so ENCOUNTER_END never named
Classic's. The record's ids are Forever's; `classic` keeps the old ones, so kills recorded under them still count.

Fields added (achieved_schema.py "dungeon"); lists are ";"-joined, items ","-joined:
  classic  "new=old": Forever's encounter id = Classic's
  lore     ATT's text (English)
  entry    "uiMap:x:y": the entrance on the world map, in tenths of a percent
  holders  who drops it, in the order you meet them: "<kind><id>[@wing]=item,item": b = boss (encounter id), n = another
           creature (a rare, a mini boss), o = a chest or object, t = the instance's creatures, c = any boss
           (an item ending in "A" / "H" drops for that side only)
  names    "^"-joined "<kind><id>=name" of the n and o holders; wings: "^"-joined wing names, by number
  quests   "id[A|H][c<class mask>],..."
  floors   "^"-joined "name~kind~tiles": kind p = Blizzard's painted map (12 tiles of a 1002 x 668 picture), kind
           m<w>x<h> = minimap textures "file:x:y:w:h:q,..." in floor pixels (q: quarter turns)
  spots    "<kind><id>=floor:x:y": where a holder stands on a floor (tenths of a percent)
  art      "screen,framed,lore,button,back" file ids (0: none)
  faces    "encounter=file": Blizzard's own portrait of a boss (128 x 64)
  closed   1: Classic's, not in Forever yet (ATT's Forever files leave it out and no player saw its loot)
  rares    "npc,npc": the rares inside it (ForeverDB's Rares.lua rareByInst, 2026-12-11)
"""
import difflib
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

ATT_REPO = HERE / "out" / "att" / "repo"
CLIENT = HERE / "data" / "dungeon_client.json"
ATT_OUT = HERE / "data" / "att_dungeons.json"
FOREVER_FIRST = 248000  # item ids from here on are Forever's own

# ATT's holders that are part of an encounter: creature -> the encounter's credit creature
PART_OF = {642: 643, 7267: 7267, 10899: 10899, 14515: 14515}
# Classic's spelling of an encounter -> the client's
SAME = {"gelihast": "geilhast", "kirtonos the herald": "kirtonos", "ras frostwhisper": "ras frostwhisperer",
        "fel'zerul": "shade of eranikus", "the stockade": "stormwind stockade"}
# A boss that is summoned or moves: where its fight is, as another creature's spawn (classic-db)
STANDS_AT = {643: 642, 8443: 5271, 10584: 9817, 10506: 14861, 10429: 10430}
# floors a spawn can lie on when the tables' rectangles overlap: (map, creature) -> uiMap (the dungeon's own layout)
FLOOR_OF = {
    33: {3914: 310, 3886: 310, 3887: 311, 4278: 310, 4279: 316, 4274: 312, 3927: 316, 4275: 315, 3872: 316},
    36: {644: 291, 643: 291, 642: 291, 1763: 291, 646: 292, 645: 292, 647: 292, 639: 292, 3586: 291},
    229: {9816: 253, 10899: 253, 10363: 253, 10430: 253, 10509: 253, 9257: 253, 9596: 251},
    289: {14861: 306, 10506: 306, 10433: 307, 10432: 307, 10503: 308, 11622: 308, 10505: 308, 11261: 308, 10901: 308,
          10508: 309, 10507: 309, 10504: 309, 10502: 309},
    48: {4887: 221, 6243: 221, 4830: 223, 4829: 222, 4832: 222},
    189: {3983: 302, 4543: 302, 6490: 302, 6489: 302, 6488: 302, 3974: 303, 6487: 303, 3975: 304, 4542: 305, 3977: 305, 3976: 305},
}


# no spawn in Classic's data (an event brings them): where the fight is, read off Blizzard's own map: uiMap, x, y (percent)
FIXED = {1853: (308, 72.0, 46.0)}
# a minimap floor's part worth showing (the rest is the land round it): map -> (floor, x, y, w, h) in its pixels
CROP = {2999: (2, 700, 960, 740, 760)}
# Blizzard's journal names some fights otherwise: the creature's name here -> the name there
HINT = {"dreamscythe": "wardens of the dream", "weaver": "wardens of the dream", "ghaz'rilla": "gahz'rilla",
        "nekrum gutchewer": "nekrum & sezz'ziz", "shadowpriest sezz'ziz": "nekrum & sezz'ziz",
        "ramnstein the gorger": "ramstein the gorger", "baron rivendare": "lord aurius rivendare",
        "cannon master willey": "willey hopebreaker", "archivist galford": "instructor galford",
        "malor the zealous": "commander malor", "twin emperors": "the twin emperors", "fenrus the devourer": "lord walden"}


def norm(name: str) -> str:
    return re.sub(r"[^a-z0-9 ]", "", name.lower().replace("the ", "")).strip()


# ---------------------------------------------------------------------------------------------- AllTheThings
WALK = r"""
local KNOWN = { QUESTS = true, RARES = true, ZONE_DROPS = true, TREASURES = true, COMMON_BOSS_DROPS = true, FACTIONS = true,
    ACHIEVEMENTS = true, PROFESSIONS = true, VENDORS = true, REWARDS = true, SPECIAL = true, FLIGHT_PATHS = true,
    EXPLORATION = true, TRAINERS = true, KEYS = true }
function DUNGEON_WALK(roots)
    local out, seen = {}, {}
    local function num(v) if type(v) == "number" then return v end end
    local function hdr(v) if type(v) == "table" then return rawget(v, "__magic") end end
    local function inside(t, ctx, inst)
        if type(t) ~= "table" or seen[t] then return end
        seen[t] = true
        local f = rawget(t, "__f")
        if f then
            local id = rawget(t, "id")
            local c = {}
            for k, v in pairs(ctx) do c[k] = v end
            ctx = c
            local made = f == "n" and type(id) == "table" and rawget(id, "__f") == "createHeader" and rawget(id, "groups")
            if f == "n" and (hdr(id) or made) then
                ctx.header = hdr(id) or ("READ:" .. tostring(rawget(made, "readable")))
                inst.order = inst.order + 1
                ctx.at = inst.order
                if made or not KNOWN[ctx.header] then ctx.wing = ctx.header end
            end
            if f == "q" and num(id) then
                inst.quests[#inst.quests + 1] = { id = id, races = hdr(rawget(t, "races")), classes = rawget(t, "classes"),
                    under = ctx.quest, seq = inst.order }
                ctx.quest = id
            elseif (f == "e" or f == "n" or f == "o") and num(id) and not ctx.quest then
                ctx.holder = { kind = f, id = id, wing = ctx.wing, header = ctx.header, items = {}, races = hdr(rawget(t, "races")) }
                inst.holders[#inst.holders + 1] = ctx.holder
            elseif f == "i" and num(id) and not ctx.quest then
                local crs = rawget(t, "crs")
                local list = {}
                if type(crs) == "table" then for _, v in ipairs(crs) do if num(v) then list[#list + 1] = v end end end
                if num(rawget(t, "cr")) then list[#list + 1] = rawget(t, "cr") end
                local rec = { item = id, races = hdr(rawget(t, "races")), crs = list, header = ctx.header, wing = ctx.wing }
                if ctx.holder then ctx.holder.items[#ctx.holder.items + 1] = rec else inst.loose[#inst.loose + 1] = rec end
                return -- (what an item holds, e.g. a token's set pieces, isn't a drop)
            end
        end
        local g = rawget(t, "groups")
        if type(g) == "table" then
            for i = 1, #g do inside(rawget(g, i), ctx, inst) end
        elseif not f then
            for i = 1, #t do inside(rawget(t, i), ctx, inst) end
        else
            for i = 1, #t do inside(rawget(t, i), ctx, inst) end
        end
    end
    local function find(t)
        if type(t) ~= "table" or seen[t] then return end
        seen[t] = true
        if rawget(t, "__f") == "instanceroot" or rawget(t, "__f") == "inst" then
            local id = num(rawget(t, "id"))
            local c = rawget(t, "coord")
            local inst = { id = id, lore = rawget(t, "lore"), lvl = num(rawget(t, "lvl")), area = num(rawget(t, "zoneTextAreaID")),
                holders = {}, quests = {}, loose = {}, headers = {}, order = 0 }
            if type(inst.lore) ~= "string" then inst.lore = nil end
            if type(c) == "table" and num(rawget(c, 3)) then inst.coord = c end
            if id then out[#out + 1] = inst end
            inside(rawget(t, "groups"), { top = true }, inst)
            return
        end
        for k, v in pairs(t) do
            if type(v) == "table" and k ~= "__args" then find(v) end
        end
        local args = rawget(t, "__args")
        if type(args) == "table" then for _, v in pairs(args) do find(v) end end
    end
    find(roots)
    return out
end
"""
WING_NAMES = {"Hordemar City (Lower)": "Lower Spire", "Dragonspire Hall (Upper)": "Upper Spire"}
# Dire Maul's three wings (ATT lists its bosses without headers): the encounters of each, as the instance has them
WING_OF = {429: {"Warpwood Quarter": (2792, 345, 344, 343, 346), "Capital Gardens": (350, 347, 348, 349, 361),
                 "Gordok Commons": (362, 363, 364, 365, 366, 367, 368)}}


def wing_name(header) -> str | None:
    if not str(header or "").startswith("READ:"):
        return None
    name = str(header)[5:]
    return WING_NAMES.get(name, name.removeprefix("The "))


def side_of(races) -> str:
    return "A" if races and "ALLIANCE" in races else "H" if races and "HORDE" in races else ""


def read_att(repo: pathlib.Path) -> dict:
    """{ATT's instance id: {lore, lvl, area, coord, holders, quests, loose}} of every instanceroot"""
    import achieved_att_read as att
    got = att.collect(repo)
    lua = got["lua"]
    lua.execute(WALK)
    out = {}

    def items(list_):
        res = []
        for r in (list_ or {}).values():
            res.append({"id": int(r["item"]), "side": side_of(r["races"]), "crs": sorted({int(x) for x in r["crs"].values()}),
                        "header": r["header"], "wing": r["wing"]})
        return res

    for inst in lua.globals().DUNGEON_WALK(got["roots"]).values():
        iid = int(inst["id"])
        quests, seen = [], set()
        for q in inst["quests"].values():
            qid = int(q["id"])
            if qid in seen:
                continue
            seen.add(qid)
            mask = att.class_mask(q["classes"])
            quests.append({"id": qid, "side": side_of(q["races"]), "cls": mask})
        holders = [{"kind": h["kind"], "id": int(h["id"]), "wing": h["wing"], "header": h["header"], "items": items(h["items"])}
                   for h in inst["holders"].values()]
        c = inst["coord"]
        rec = {"lore": inst["lore"], "lvl": inst["lvl"], "area": inst["area"],
                    "coord": [float(c[1]), float(c[2]), int(c[3])] if c is not None and isinstance(c[3], (int, float)) else None,
                    "holders": holders, "quests": quests, "loose": items(inst["loose"])}
        have = out.get(iid)
        if have:  # (the hidden quest triggers name some instances again)
            for k in ("lore", "lvl", "area", "coord"):
                have[k] = have[k] or rec[k]
            for k in ("holders", "quests", "loose"):
                have[k] += rec[k]
        else:
            out[iid] = rec
    return out


# ------------------------------------------------------------------------------------------------- classic-db
def table(data, name) -> list[dict]:
    cols, rows_ = data.get(name) or ([], [])
    return [dict(zip(cols, r)) for r in rows_] if cols else []


class Classic:
    """Spawns and drops of classic-db: where a creature stands, which instance maps an item's droppers live on"""
    def __init__(self, data):
        self.spawns, self.maps = {}, {}
        for r in table(data, "creature"):
            npc, mid = int(r["id"]), int(r["map"])
            self.maps.setdefault(npc, set()).add(mid)
            self.spawns.setdefault(npc, []).append((mid, float(r["position_x"]), float(r["position_y"]), float(r["position_z"])))
        self.names, loot_of = {}, {}
        for r in table(data, "creature_template"):
            npc = int(r["Entry"])
            self.names[npc] = str(r["Name"])
            loot_of.setdefault(int(r.get("LootId") or 0) or npc, []).append(npc)
        refs = {}
        for r in table(data, "reference_loot_template"):
            refs.setdefault(int(r["entry"]), []).append((int(r["item"]), int(r["mincountOrRef"])))
        self.by_item, self.world = {}, {}

        def fold(ref, npcs, depth):
            for item, mn in refs.get(ref, []):
                if mn < 0:
                    if depth < 4:
                        fold(-mn, npcs, depth + 1)
                else:
                    self.world.setdefault(item, set()).update(npcs)
        for r in table(data, "creature_loot_template"):
            npcs = loot_of.get(int(r["entry"]), [])
            if int(r["mincountOrRef"]) < 0:
                fold(-int(r["mincountOrRef"]), npcs, 1)
            else:
                self.by_item.setdefault(int(r["item"]), set()).update(npcs)

    def drops_of(self, npc: int) -> set:
        if not hasattr(self, "by_npc"):
            self.by_npc = {}
            for src in (self.by_item, self.world):
                for item, npcs in src.items():
                    for n in npcs:
                        self.by_npc.setdefault(n, set()).add(item)
        return self.by_npc.get(npc, set())

    def outside(self, item: int, mid: int) -> int:
        """creatures of other maps that drop it (0: the dungeon's own, as far as Classic's tables know)"""
        npcs = self.by_item.get(item, set()) | self.world.get(item, set())
        return sum(1 for n in npcs if self.maps.get(n) and mid not in self.maps[n])

    def known(self, item: int) -> bool:
        return item in self.by_item or item in self.world


# ---------------------------------------------------------------------------------------------------- records
COUNTS = {}


def count(key, n=1):
    COUNTS[key] = COUNTS.get(key, 0) + n


def project(floor: dict, x: float, y: float):
    x0, y0, x1, y1 = floor["rect"]
    px, py = (y1 - y) / (y1 - y0) * 100, (x1 - x) / (x1 - x0) * 100
    return (px, py) if -1 <= px <= 101 and -1 <= py <= 101 else None


def text(s) -> str:
    return re.sub(r"[|^=;~@]", " ", str(s or "")).replace("\n", " ").strip()


def encounters(client_rows, mid):
    return {r["ID"]: r for r in client_rows if r["MapID"] == str(mid)}


def records(data: dict, dungeons: dict, fdb: dict | None, att: dict | None, client: dict | None, client_items: dict | None,
            client_enc: list[dict] | None = None) -> dict:
    """dungeons: {mapID: "name|min|max|players|bosses"} as the loot build has them -> the same with the fields above.
    att: read_att()'s; client: dungeon_client.json; client_items: {id: {"quality", ...}} (forever_client_items.json)."""
    COUNTS.clear()
    fdb, att, client = fdb or {}, att or {}, client or {}
    classic = Classic(data)
    names_at = fdb.get("names") or {}
    by_name = {}
    for npc, name in list(classic.names.items()) + [(int(k), v) for k, v in names_at.items()]:
        by_name.setdefault(norm(name), set()).add(npc)
    journal = {int(k): v for k, v in (client.get("journal") or {}).items()}
    inst_map = {int(k): v for k, v in (client.get("instances") or {}).items()}
    quality = {int(k): v.get("quality") for k, v in (client_items or {}).items()}
    crafted = {str(v.get("name") or "").split(": ", 1)[1] for v in (client_items or {}).values()
               if v.get("class") == 9 and ": " in str(v.get("name") or "")}
    fdb_dungeons = {int(k): v for k, v in (fdb.get("dungeons") or {}).items()}
    fdb_maps = {int(k): v for k, v in (fdb.get("dungeonMaps") or {}).items()}
    rares_in = {int(k): v for k, v in (fdb.get("rareByInst") or {}).items()}
    # an item's bosses over every dungeon: seen at one dungeon only = that dungeon's
    seen_in = {}
    for mid, d in fdb_dungeons.items():
        for items in (d.get("seen") or {}).values():
            for i in items:
                seen_in.setdefault(int(i), set()).add(mid)

    att_by_map = {}
    for iid, a in att.items():
        # ATT names an instance by its journal id (63 = Deadmines), Forever's new ones by their map id
        mid = iid if iid > 2000 else {316: 189, 246: 289, 76: 309}.get(iid) or inst_map.get(iid)
        if mid is None or iid > 70000:
            continue
        have = att_by_map.setdefault(mid, {"lore": None, "lvl": None, "coord": None, "holders": [], "quests": [], "loose": []})
        for k in ("lore", "lvl", "coord"):
            have[k] = have[k] or a[k]
        for k in ("holders", "quests", "loose"):
            have[k] += a[k]

    maps = {int(k): v for k, v in (client.get("dungeons") or {}).items()}
    out = dict(dungeons)
    for mid, a in att_by_map.items():  # an instance only ATT lists (Drowned City, Blackmaw Hold, Alcaz Prison...)
        if mid not in out and mid in maps and a["holders"]:
            out[mid] = "|".join([text(maps[mid]["name"]), str(a["lvl"] or ""), "", "5", ""])
            count("instances only ATT lists")

    for mid, rec in sorted(out.items()):
        f = (rec.split("|") + [""] * 5)[:5]
        name, lo, hi, players, old = f
        fd, at, cl = fdb_dungeons.get(mid), att_by_map.get(mid), maps.get(mid, {})
        old_bosses = []
        for part in filter(None, old.split(";")):
            e, c, n = part.split(",", 2)
            old_bosses.append([int(e), int(c), n.strip()])
        # 1. the bosses: Forever's list and order (ForeverDB, the client's), Classic's credit creatures by name
        bosses, alias = [], {}
        used = set()

        def classic_of(nm):
            want = SAME_REV.get(norm(nm), norm(nm))
            best, score = None, 0
            for i, (e, c, n) in enumerate(old_bosses):
                if i in used:
                    continue
                r = difflib.SequenceMatcher(None, norm(n), want).ratio()
                if r > score:
                    best, score = i, r
            return best if score >= 0.78 else None

        listed = [(int(e), str(n)) for e, n in (fd.get("bosses") or [])] if fd else []
        if not listed and at and not old_bosses:
            for h in at["holders"]:
                if h["kind"] == "e" and h["id"] in (client_names := {int(r["ID"]): r["Name_lang"] for r in client_enc or []
                                                                     if r["MapID"] == str(mid)}):
                    listed.append((h["id"], client_names[h["id"]]))
        if listed:
            for e, n in listed:
                i = next((i for i, b in enumerate(old_bosses) if b[0] == e and i not in used), None)
                if i is None:
                    i = classic_of(n)
                c, nm = 0, n
                if i is not None:
                    used.add(i)
                    c = old_bosses[i][1]
                    if old_bosses[i][0] != e:
                        alias[e] = old_bosses[i][0]
                        count("encounter ids Forever changed")
                    nm = old_bosses[i][2] if len(old_bosses[i][2]) >= len(n) else n
                if not c:
                    ids = by_name.get(norm(n), set())
                    here = {x for x in ids if mid in classic.maps.get(x, set())} or ids
                    c = next(iter(here)) if len(here) == 1 else 0
                if any(b[1] == c and c and norm(b[2]) == norm(nm) for b in bosses):
                    continue
                bosses.append([e, c, text(nm).replace(",", " ")])
            if not old_bosses or mid not in (429, 230, 189, 109, 209, 36, 48, 129):
                pass
            for i, (e, c, n) in enumerate(old_bosses):  # Classic's the client no longer lists stay, at the end
                if i in used or any(b[0] == e for b in bosses) or any(c and b[1] == c for b in bosses) or any(
                        norm(b[2]) == norm(n) for b in bosses):
                    continue
                bosses.append([e, c, text(n).replace(",", " ")])
                count("Classic encounters the client doesn't list")
        else:
            seen_c = {}
            for e, c, n in old_bosses:
                if c and (c, norm(n)) in seen_c:
                    alias.setdefault(seen_c[(c, norm(n))], e)
                    continue
                seen_c[(c, norm(n))] = e
                bosses.append([e, c, text(n).replace(",", " ")])

        # 2. who drops what
        own, names, wings = {}, {}, []
        order = []

        def put(key, item, side="", wing=None):
            h = own.get(key)
            if not h:
                h = own[key] = {"items": [], "wing": wing}
                order.append(key)
            if wing and not h["wing"]:
                h["wing"] = wing
            tok = f"{item}{side}"
            if item and tok not in h["items"] and str(item) not in h["items"]:
                h["items"].append(tok)

        def boss_for(kind, hid):
            if kind == "e":
                if any(b[0] == hid for b in bosses):
                    return hid
                j = journal.get(hid)
                if j and j["map"] in (mid, 1001, 1004, 1007):
                    n = norm(j["name"])
                    hit = next((b for b in bosses if b[0] == j["enc"]), None) or next((b for b in bosses if norm(b[2]) == n), None)
                    if not hit:
                        best = max(bosses, key=lambda b: difflib.SequenceMatcher(None, norm(b[2]), n).ratio(), default=None)
                        if best and difflib.SequenceMatcher(None, norm(best[2]), n).ratio() >= 0.75:
                            hit = best
                    return hit[0] if hit else None
                return None
            if kind == "n":
                npc = PART_OF.get(hid, hid)
                return next((b[0] for b in bosses if b[1] == npc), None)
            return None

        def ours(item):
            if item >= FOREVER_FIRST or not classic.known(item):
                return True
            n = classic.outside(item, mid)
            if n == 0:
                return True
            count("ATT items something outside drops (left out)")
            return False

        if at:
            for h in at["holders"]:
                wing = wing_name(h["wing"])
                if wing and wing not in wings:
                    wings.append(wing)
                b = boss_for(h["kind"], h["id"])
                if b is not None:
                    key = f"b{b}"
                    if wing and key not in own:
                        put(key, 0, wing=wing)
                elif h["kind"] == "e":
                    count("ATT encounters without a boss")
                    if not any(x["items"] for x in [h]):
                        continue
                    j = journal.get(h["id"])
                    key = None
                    if j:
                        ids = by_name.get(norm(j["name"]), set())
                        here = [x for x in ids if mid in classic.maps.get(x, set())] or (list(ids) if len(ids) == 1 else [])
                        if here:
                            key = f"n{here[0]}"
                            names[key] = j["name"]
                    if not key and h["id"] in classic.names:  # (a creature written as an encounter: Ribbly Screwspigot)
                        key = f"n{h['id']}"
                        names[key] = classic.names[h["id"]]
                    if not key and j and j["name"] == "Wardens of the Dream":  # (the four drakes share their loot)
                        key = "n5721"
                        names[key] = j["name"]
                    if not key:
                        print(f"  {name}: ATT's encounter {h['id']} ({j and j['name']}) has no boss")
                        continue
                else:
                    key = ("n" if h["kind"] == "n" else "o") + str(h["id"])
                    if h["kind"] == "n" and classic.maps.get(h["id"]) and mid not in classic.maps[h["id"]]:
                        count("ATT creatures outside the instance (left out)")
                        continue
                    nm = classic.names.get(h["id"]) if h["kind"] == "n" else None
                    nm = nm or names_at.get(str(h["id"]), None)
                    nm = nm[0] if isinstance(nm, list) else nm
                    if nm:
                        names[key] = nm
                for it in h["items"]:
                    if ours(it["id"]):
                        put(key, it["id"], it["side"], wing)
            for it in at["loose"]:
                if not ours(it["id"]):
                    continue
                wing = wing_name(it["wing"])
                crs = it["crs"]
                b = next((b[0] for b in bosses if b[1] in crs and b[1]), None) if len(crs) == 1 else None
                key = f"b{b}" if b else ("c" if (it["header"] or "") == "COMMON_BOSS_DROPS" else "t")
                put(key, it["id"], it["side"], wing if key not in ("t", "c") else None)
        elif old_bosses:  # (a raid ATT's Forever files leave out: not in the game yet) Classic's own drops
            for e, c_, n in bosses:
                for item in sorted(classic.drops_of(c_)):
                    if (quality.get(item) or 0) >= 3 and classic.outside(item, mid) == 0:
                        droppers = classic.by_item.get(item, set()) | classic.world.get(item, set())
                        if len({x for x in droppers if any(b[1] == x for b in bosses)}) > 3 or len(droppers) > 6:
                            put("c", item)
                        else:
                            put(f"b{e}", item)
        # what ForeverDB's players saw one boss drop, Forever's own and nowhere else: ATT may lack it
        if fd:
            mine = {i.rstrip("AH") for h in own.values() for i in h["items"]}
            per_item = {}
            for e, items in (fd.get("seen") or {}).items():
                for i in items:
                    per_item.setdefault(int(i), []).append(int(e))
            for i, encs in per_item.items():
                # (patterns and other world loot drop in every dungeon; only gear bound on pickup, no crafted piece)
                x = (client_items or {}).get(str(i)) or {}
                if (i < FOREVER_FIRST or str(i) in mine or (quality.get(i) or 0) < 3 or len(seen_in.get(i, ())) != 1
                        or x.get("class") not in (2, 4) or x.get("bind") != 1 or x.get("name") in crafted
                        or len(encs) != 1 or not any(b[0] == encs[0] for b in bosses)):
                    continue
                put(f"b{encs[0]}", i)
                count("items players saw that ATT lacks")
        for w, encs in WING_OF.get(mid, {}).items():
            wings.append(w)
            for e in encs:
                if any(b[0] == e for b in bosses):
                    put(f"b{e}", 0, wing=w)
                    own[f"b{e}"]["wing"] = w
        wing_of = {w: i + 1 for i, w in enumerate(wings)}
        # in the order you meet them: ATT's order where it has wings, else the encounters', then the others
        pos = {f"b{b[0]}": i for i, b in enumerate(bosses)}
        for b in bosses:
            if f"b{b[0]}" not in own:
                own[f"b{b[0]}"] = {"items": [], "wing": None}
                order.append(f"b{b[0]}")
        rank = {"b": 0, "n": 1, "o": 2, "c": 3, "t": 4}
        order.sort(key=lambda k: (wing_of.get(own[k]["wing"], 0 if not wings else 99), rank[k[0]], pos.get(k, 999), order.index(k) if False else 0))
        holders = []
        for k in order:
            h = own[k]
            if not h["items"] and k[0] != "b":
                continue
            w = wing_of.get(h["wing"])
            holders.append(k + (f"@{w}" if w else "") + "=" + ",".join(h["items"]))
            count("items", len(h["items"]))

        # 3. floors, and who stands where
        floors, floor_recs, spots, where = [], [], [], {}
        for fl in cl.get("floors") or []:
            floor_recs.append(fl)
            floors.append(f"{text(fl['name'])}~p~" + ",".join(str(t) for t in fl["tiles"]))
        if not floors and mid > 2000 and mid in fdb_maps and mid not in (2789, 2921):
            crop = CROP.get(mid)
            for i, fl in enumerate(fdb_maps[mid], 1):
                if crop and i != crop[0]:
                    continue
                if crop:
                    _, cx, cy, cw, ch = crop
                    fl = dict(fl, name="", w=cw, h=ch, tiles=[[t[0], t[1] - cx, t[2] - cy, *t[3:]] for t in fl["tiles"]
                                                             if t[1] < cx + cw and t[1] + t[3] > cx and t[2] < cy + ch and t[2] + t[4] > cy])
                floors.append(f"{text(fl['name'])}~m{int(fl['w'])}x{int(fl['h'])}~" + ",".join(
                    ":".join(str(int(v)) for v in t) for t in fl["tiles"]))
                count("minimap floors")
        hints = (client.get("bosses") or {}).get(str(mid), {})

        # a floor nobody names: the floor of the nearest boss (in three dimensions) that has one
        def known_floor(npc, nm):
            h = hints.get((nm or "").lower()) or hints.get(HINT.get((nm or "").lower(), ""))
            return FLOOR_OF.get(mid, {}).get(npc) or (h and h["ui"])
        anchors = [(s, known_floor(c_, n)) for e, c_, n in bosses for s in classic.spawns.get(STANDS_AT.get(c_, c_), [])[:1]
                   if s[0] == mid and known_floor(c_, n)]

        def place(npc, nm, key):
            hint = hints.get((nm or "").lower()) or hints.get(HINT.get((nm or "").lower(), ""))
            want = FLOOR_OF.get(mid, {}).get(npc) or (hint and hint["ui"])
            best = None
            here = [s for s in classic.spawns.get(STANDS_AT.get(npc, npc), []) if s[0] == mid]
            if not want and here and anchors and len(floor_recs) > 1:
                s0 = here[0]
                want = min(anchors, key=lambda a: (a[0][1] - s0[1]) ** 2 + (a[0][2] - s0[2]) ** 2 + 4 * (a[0][3] - s0[3]) ** 2)[1]
                fl = next((f for f in floor_recs if f["ui"] == want), None)
                if not (fl and project(fl, s0[1], s0[2])):
                    want = None
                else:
                    count("floors from the nearest boss")
            for s in classic.spawns.get(STANDS_AT.get(npc, npc), []):
                if s[0] != mid:
                    continue
                for i, fl in enumerate(floor_recs, 1):
                    p = project(fl, s[1], s[2])
                    if not p:
                        continue
                    size = (fl["rect"][2] - fl["rect"][0]) * (fl["rect"][3] - fl["rect"][1])
                    score = (0 if want == fl["ui"] else 1, size)
                    if best is None or score < best[0]:
                        best = (score, i, p[0], p[1])
            fix = FIXED.get(npc)
            if fix:
                where[key] = (next(i for i, f in enumerate(floor_recs, 1) if f["ui"] == fix[0]), fix[1], fix[2])
            elif best and (len(floor_recs) == 1 or best[0][0] == 0 or not want):
                where[key] = best[1:]
                count("spots from Classic's spawns")
                if len(floor_recs) > 1 and best[0][0] and not want:
                    count("spots on a guessed floor")
                    print(f"  {name}: {nm} ({npc}) on {floor_recs[best[1] - 1]['name']} (guessed)")
            elif hint and any(fl["ui"] == hint["ui"] for fl in floor_recs):
                i = next(i for i, fl in enumerate(floor_recs, 1) if fl["ui"] == hint["ui"])
                where[key] = (i, hint["x"], hint["y"])
                count("spots from Blizzard's journal")
        if floor_recs:
            for e, c, n in bosses:
                place(c, n, f"b{e}")
                if f"b{e}" not in where:
                    count("bosses without a spot")
                    print(f"  {name}: no spot for {n} ({c})")
            for k in own:
                if k[0] == "n" and own[k]["items"]:
                    place(int(k[1:]), names.get(k), k)
        spots = [f"{k}={p[0]}:{round(p[1] * 10)}:{round(p[2] * 10)}" for k, p in where.items()]

        # 4. the rest
        faces = []
        for e, c, n in bosses:
            # (Forever's own bosses: a name like an old one's isn't the same creature)
            face = (client.get("portraits") or {}).get(n.lower()) if mid < 2000 else None
            if face:
                faces.append(f"{e}={face}")
                count("portraits")
            elif not c:
                count("bosses without a face or a creature")
        quests, seen_q = [], set()
        for q in (at["quests"] if at else []):
            if q["id"] in seen_q:
                continue
            seen_q.add(q["id"])
            quests.append(f"{q['id']}{q['side']}" + (f"c{q['cls']}" if q["cls"] else ""))
        count("quests", len(quests))
        art = cl.get("screen") or [0, False]
        arts = [art[0], int(bool(art[1])), cl.get("lore") or 0, cl.get("button") or 0, cl.get("back") or 0]
        lv = (fd.get("levels") if fd else None) or []
        lo, hi = (str(lv[0]) if lv else lo), (str(lv[1]) if len(lv) > 1 else hi if hi != "0" else "")
        size = str(fd.get("size") or players) if fd else players
        # the door on the world map: ForeverDB's (the client's), else ATT's (its 50, 50 and Blackrock's are placeholders)
        c = fd.get("entry") if fd else None
        if not c and at and at["coord"] and at["coord"][2] > 1000 and at["coord"][:2] != [50.0, 50.0]:
            c = [at["coord"][2], at["coord"][0], at["coord"][1]]
        entry = f"{c[0]}:{round(c[1] * 10)}:{round(c[2] * 10)}" if c else ""
        out[mid] = "|".join([
            name, lo, hi, size, ";".join(f"{e},{c_},{n}" for e, c_, n in bosses),
            ";".join(f"{n}={o}" for n, o in sorted(alias.items())), text(at["lore"]) if at and at["lore"] else "", entry,
            ";".join(holders), "^".join(f"{k}={text(n)}" for k, n in names.items() if own.get(k) and own[k]["items"]),
            "^".join(wings), ",".join(quests), "^".join(floors), ";".join(spots), ",".join(map(str, arts)), ";".join(faces),
            "" if (at and at["holders"]) or (fd and any((fd.get("seen") or {}).values())) else "1",
            ",".join(str(n) for n in rares_in.get(mid, [])),
        ]).rstrip("|")
        count("rares", len(rares_in.get(mid, [])))
    return out


SAME_REV = {v: k for k, v in SAME.items()}


def main() -> None:
    data = read_att(ATT_REPO)
    ATT_OUT.write_text(json.dumps({"commit": (HERE / "out" / "att" / "COMMIT").read_text().strip()[:40], "instances": data},
                                  ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"{ATT_OUT.name}: {len(data)} instances, {sum(len(d['holders']) for d in data.values())} holders, "
          f"{sum(len(d['quests']) for d in data.values())} quests")


if __name__ == "__main__":
    main()
