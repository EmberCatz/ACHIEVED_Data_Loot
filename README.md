# ACHIEVED_Data_Loot

Loot tables for [ACHIEVED](../ACHIEVED): what each creature drops and what skinning it gives, with drop chances
(Bestiary); what you can fish in each zone (Fish book); Classic's dungeons and raids with their bosses (Journal). It is an optional, load-on-demand data addon: nothing loads until you open a creature's Drops tab.

## Where the data comes from

[CMaNGOS classic-db](https://github.com/cmangos/classic-db), commit `de2fcb33cb7339ed5b69c3aea59e1862c4b46336`
(2026-12-09) with every update applied the way CMaNGOS's `InstallFullDB.sh` does (since 2026-12-10, devenv's
`tools/achieved_classicdb.py`: the `Full_DB/ClassicDB_1_12_1_z2815.sql.gz` release, `Updates/`, `Updates/Instances/`,
`ACID/acid_classic.sql`, and from the [CMaNGOS core](https://github.com/cmangos/mangos-classic) (GPL-2.0 or later)
its world database updates, DBC tables and `scriptdev2.sql`; before that the release alone): the tables `creature_template`, `creature_loot_template`,
`skinning_loot_template`, `reference_loot_template`, `fishing_loot_template`, `skill_fishing_base_level`,
`instance_template`, `instance_encounters` and `instance_dungeon_encounters`. Instance names are written into the
build script (the dump only has entrance labels).

These are **Classic's** values. WoW: Forever may have changed some drops, so ACHIEVED labels them "Classic data", ticks
the items you have actually looted in Forever, and lists what you looted that Classic doesn't have as "New in Forever".

Since 2026-11-18 the build leaves out gear that classic-db lists at 100 % each in a table with five or more such
rows (Scarlet Judge's reference 34010, Pyrewood Armorer): vmangos has none of them, so they are data errors, not
drops on every kill (`achieved_build_loot.plausible`).

**Data from ForeverDB.net (https://foreverdb.net):** the boss drops its players counted in Forever (66 bosses, the
`fdbK` / `fdbN` fields: drops and kills per item), from the data in ForeverDB's addon (GPL-3.0 with an attribution
term, see `FDB-NOTICE.txt` and `FDB-LICENSE.txt`; `tools/achieved_fdb_read.py`, `tools/fdb_forever.json`). ACHIEVED
blends them with Classic's chances and your own corpses, and says so on the Drops tab. ForeverDB's code and its
website's API are not used.

**Forever Drop Tables' shared drop counts** (https://github.com/valcheffnet/DropTables, credit: "Forever Drop Tables
contributors, https://github.com/valcheffnet/DropTables"): what Drop Tables' players looted in Forever, per creature the
looted corpses and per item the corpses that held it (2,730 creatures, 47,123 corpses at commit 50bbd77, 2026-12-03).
They sit in their own file, `DropTables.lua` (domain `dtdrops`), which is under **CC BY-SA 4.0** like its source, with
`DT-LICENSE-DATA.txt` (their licence and the notices of the counts they imported, such as Blackthornes Farmer's, MIT).
Changes: reduced to those two counts, summed over group sizes (`tools/achieved_droptables.py`,
`tools/droptables.json`). Only their data is used; Drop Tables' code is all rights reserved. ACHIEVED blends the
counts with Classic's chances and your own corpses (the larger of their sample and ForeverDB's, never both) and says
so on the Drops tab; with the Drop Tables addon installed it reads that addon's newer counts instead.

Since 2026-12-11 `lootuse` lists per item the instances whose own loot (the `dungeon` holders) names it (`tools/achieved_item_use.py`; 2,109 items, about 0.04 MB).

Since 2026-11-29 the `dungeon` records hold what ACHIEVED's Journal shows per instance (`tools/achieved_dungeons.py`
documents every field):

- **AllTheThings** (https://github.com/ATTWoWAddon/AllTheThings, MIT, see `ATT-LICENSE.txt`): which boss, rare, chest or
  instance drops what, the quests tied to it and its lore text. Items that a creature outside the instance drops in
  classic-db are left out.
- **Data from ForeverDB.net (https://foreverdb.net):** Forever's encounter ids and their order, levels, entrances, loot
  its players saw, the minimap floors of Forever's own dungeons, and (since 2026-12-11, the last field `rares`) the
  rares inside each instance (its Rares.lua `rareByInst`: 23 creatures in 10 dungeons).
- **CMaNGOS classic-db:** Classic's encounters and where a boss stands.
- **The game client's tables** (wago.tools): file ids of the client's own maps, loading screens and portraits
  (`tools/dungeon_client.json`). No picture is shipped; World of Warcraft content belongs to Blizzard.

## License

GPL-3.0, like its source (see `LICENSE.md`); `DropTables.lua` alone is CC BY-SA 4.0 (`DT-LICENSE-DATA.txt`). ACHIEVED itself is MIT and a separate addon; this one only hands its data
to ACHIEVED through `ACHIEVED:AddData`. World of Warcraft content belongs to Blizzard; see classic-db's `COPYRIGHT.md`.

## Rebuilding

The build script is included as `tools/achieved_build_loot.py` (its docstring explains the loot rules and the format).

```
python -I tools/achieved_classicdb.py   # (a MariaDB install; writes ClassicDB_current.sql.gz)
python -I tools/achieved_build_loot.py ClassicDB_current.sql.gz <folder above this one> --commit <classic-db commit>
```

Then copy classic-db's `LICENSE.md` next to the output.
