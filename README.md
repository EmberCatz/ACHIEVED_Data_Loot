# PRODIGY_Data_Loot

Loot tables for [PRODIGY](../PRODIGY)'s Bestiarium: what each creature drops and what skinning it gives, with drop
chances. It is an optional, load-on-demand data addon: nothing loads until you open a creature's Drops tab.

## Where the data comes from

[CMaNGOS classic-db](https://github.com/cmangos/classic-db), commit `c33f90b8eeb3f8bacb53d5cbfee45075c80b416c`
(2026-11-07), file `Full_DB/ClassicDB_1_12_1_z2815.sql.gz`: the tables `creature_template`, `creature_loot_template`,
`skinning_loot_template` and `reference_loot_template`.

These are **Classic's** values. WoW: Forever may have changed some drops, so PRODIGY labels them "Classic data", ticks
the items you have actually looted in Forever, and lists what you looted that Classic doesn't have as "New in Forever".

## License

GPL-3.0, like its source (see `LICENSE.md`). PRODIGY itself is MIT and a separate addon; this one only hands its data
to PRODIGY through `PRODIGY:AddData`. World of Warcraft content belongs to Blizzard; see classic-db's `COPYRIGHT.md`.

## Rebuilding

The build script is included as `tools/prodigy_build_loot.py` (its docstring explains the loot rules and the format).

```
python -I tools/prodigy_build_loot.py ClassicDB_1_12_1_z2815.sql.gz <folder above this one> --commit <classic-db commit>
```

Then copy classic-db's `LICENSE.md` next to the output.
