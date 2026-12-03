"""Forever Drop Tables' shared drop counts (https://github.com/valcheffnet/DropTables) into an extract for the loot build.

    .venv\\Scripts\\python -I achieved_droptables.py            fetch the newest commit's data/shared.json, write the extract
    .venv\\Scripts\\python -I achieved_droptables.py <sha>      that commit instead
    .venv\\Scripts\\python -I achieved_droptables.py --check    print the newest commit only (the watch's check, 1 request)

2026-12-03 (the user's ask, after dropping our own player data collection): Drop Tables players send their counts to a
share page; a bot merges them into data/shared.json. That file is CC BY-SA 4.0 ("Forever Drop Tables contributors,
https://github.com/valcheffnet/DropTables", LICENSE-DATA), with imports under their own notices (Blackthornes Farmer,
MIT). Their CODE is all rights reserved: only the data file is read here, never their code.

The extract (data/droptables.json) keeps, per creature, the looted corpses ("opened", summed over the group-size
buckets) and per item the corpses that held it ("drops"): the same meaning as the Bestiary's own corpses and holds.
The loot build writes it as its own file, DropTables.lua in ACHIEVED_Data_Loot, which stays CC BY-SA 4.0 with
DT-LICENSE-DATA.txt beside it (their wish: a data file built from it stays under CC BY-SA 4.0).
"""
import json
import pathlib
import sys
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "out" / "droptables"
EXTRACT = HERE / "data" / "droptables.json"
REPO = "valcheffnet/DropTables"
UA = {"User-Agent": "achieved-devenv (WoW addon data build)"}
CREDIT = "Forever Drop Tables contributors, https://github.com/valcheffnet/DropTables"


def get(url: str, timeout: int = 120) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def newest_commit() -> str:
    """The sha of the newest commit on main that touched data/shared.json."""
    answer = json.loads(get(f"https://api.github.com/repos/{REPO}/commits?path=data/shared.json&per_page=1", 60))
    return answer[0]["sha"]


def fetch(sha: str) -> pathlib.Path:
    """shared.json and LICENSE-DATA at that commit, under out/droptables/<sha>/ (kept: a fetch happens once)."""
    folder = OUT / sha
    folder.mkdir(parents=True, exist_ok=True)
    for name, path in (("shared.json", "data/shared.json"), ("LICENSE-DATA", "LICENSE-DATA")):
        target = folder / name
        if not target.exists():
            target.write_bytes(get(f"https://raw.githubusercontent.com/{REPO}/{sha}/{path}"))
    return folder


def extract(shared: dict) -> dict:
    """{creature: [opened, {item: drops}]} for every creature with a looted corpse."""
    mobs = {}
    for npc, mob in (shared.get("mobs") or {}).items():
        if not str(npc).isdigit() or not isinstance(mob, dict):
            continue
        opened, drops = 0, {}
        for bucket in (mob.get("buckets") or {}).values():
            if not isinstance(bucket, dict):
                continue
            opened += int(bucket.get("opened") or 0)
            for item, rec in (bucket.get("items") or {}).items():
                if str(item).isdigit() and isinstance(rec, dict) and int(rec.get("drops") or 0) > 0:
                    drops[int(item)] = drops.get(int(item), 0) + int(rec["drops"])
        if opened > 0:
            mobs[int(npc)] = [opened, drops]
    return mobs


def run(sha: str | None = None, out_file: pathlib.Path = EXTRACT) -> dict:
    """The extract of that commit (the newest by default) into out_file (devenv/data, or the watch's run folder)."""
    sha = sha or newest_commit()
    folder = fetch(sha)
    shared = json.loads((folder / "shared.json").read_text(encoding="utf-8"))
    if shared.get("license") != "CC-BY-SA-4.0":
        raise SystemExit(f"Drop Tables' data licence is now {shared.get('license')!r}: check LICENSE-DATA before use")
    mobs = extract(shared)
    imports = [{k: i.get(k) for k in ("id", "name", "license", "copyright", "notice")} for i in shared.get("imports") or []]
    out = {"commit": sha, "built": shared.get("built"), "license": shared["license"],
           "attribution": shared.get("attribution") or CREDIT, "imports": imports,
           "mobs": {str(k): v for k, v in sorted(mobs.items())}}
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    pairs = sum(len(v[1]) for v in mobs.values())
    return {"commit": sha, "creatures": len(mobs), "pairs": pairs, "corpses": sum(v[0] for v in mobs.values())}


def main(argv: list[str]) -> int:
    if argv[:1] == ["--check"]:
        print(newest_commit())
        return 0
    print(run(argv[0] if argv else None))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
