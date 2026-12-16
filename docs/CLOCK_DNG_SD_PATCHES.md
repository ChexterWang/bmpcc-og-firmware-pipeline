# Clock, DNG and SD patches

Four patches for the original Pocket Cinema Camera (PID `bd73`, BlamOS 2.1), built from
Camera Setup 2.8.1. They are shipped as **source**: this repository contains no
Blackmagic firmware. You extract the stock `data-bd73.bin` yourself (see the README) and
build. Before writing, each patch compares the stock instruction words it is about to change
and refuses to continue on any mismatch. That means the source embeds a small number of stock
instruction words, used only as pre-flight checks; it contains no firmware image.

The patches stack. The order they are applied in is the registration order in
`bmpcc_pipeline/patches.py` (not the order of the command line), so the same selection always
produces the same bytes. Two patches that try to write the same bytes are refused.

| Patch | Code | What it does | Hardware status |
|-------|------|--------------|-----------------|
| `fix-time-adjust` | P1 | Hours/minutes adjust down with a borrow | Verified 2026-11-07 |
| `rtc-year-base` | P2 | RTC year base N (default 2024) | N=2024, 2020, 2026 verified; N later than this year fails cleanly |
| `dng-native-res` | P3 | DNG crop 1952×1112 | Verified 2026-11-08 |
| `sd-highspeed-fix` | SD | Newer SDXC cards are recognized | Verified 2026-12-14/15, alone and stacked with P1–P3 (RAW only, 30 fps; ProRes not tested) |

`python -m bmpcc_pipeline.cli info <key>` prints the same limits and status, and
`--lang zh` prints them in Traditional Chinese.

## Building

```powershell
# the combination running on the author's camera
python -m bmpcc_pipeline.cli build data-bd73.bin out.bin `
    --patch fix-time-adjust --patch rtc-year-base --patch dng-native-res

# a different year base (see the limits below)
python -m bmpcc_pipeline.cli build data-bd73.bin out.bin --patch rtc-year-base --year-base 2020

# run every check and build nothing
python -m bmpcc_pipeline.cli build data-bd73.bin out.bin --patch rtc-year-base --dry-run
```

`--patch` is repeatable (or comma separated) and required; without it the command lists the
available patches. `--allow-experimental` is required whenever an experimental patch
(today only `enable-60p`, which is known to be broken) is selected.

## P1 — `fix-time-adjust`

When hours or minutes were adjusted down from 00, a u8 underflow jumped to a wrong value
(minutes jumped to 15). Two small functions (VA `0x488183D8`–`0x4881841F`) are rewritten so
that adjusting down borrows: 10:00 down gives 09:59, 00:00 down gives 23:59 of the previous
day. Month wrap-around is unchanged (January stays at January).

## P2 — `rtc-year-base`

Changes the RTC year base from 2000 to N by rewriting four instruction immediates
(VA `0x487A793C`, `0x487A7AA4`, `0x4881817C`, `0x488181C4`; the immediates are the year
itself, 16-bit signed). After the clock fails or the battery runs out the camera resets to
`N-01-01` (the time of day depends on your time zone, for example 08:00 at UTC+8), and
the menu year range becomes N to 2099.

**After flashing you must re-sync the time with the original Camera Setup** (open the
program first, then plug in the camera): the value already stored in the RTC is read shifted
by the change of base. A copy of Camera Setup patched with `camsetup-patch` never syncs the
time and is only for flashing.

Limits on `N` (`--year-base`, default 2024):

| Rule | Why |
|------|-----|
| `N` ≤ this year | The RTC can only hold 0–99 years from the base. If N is later than this year, today cannot be written: syncing has no effect and the menu year floor is N. This fails cleanly (tested with N=2028 in 2026), but the camera's clock is then unusable until you flash a valid image. |
| `N` ≥ this year − 99 | The same 0–99 year window. |
| `N` ≤ 2099 | The menu's year limit. |
| `N` < 2000 only warns | File timestamps before 2000-01-01 take a different code path; untested. |
| `N` fits a signed 16-bit immediate | Instruction encoding. |

`N` does **not** have to be a multiple of 4: the leap-year logic works on the absolute year,
independent of the base. Tested with N=2026: 2028-02-28 plus one day is 2028-02-29, 2027-02-28
plus one day is 2027-03-01.

Tested on hardware: N=2024, N=2020, N=2026 (everything checked, no offset after syncing) and
N=2028 (negative test). Other N inside the window are inferred from the code structure, not
tested.

The guard compares N with your PC's clock. If the PC clock is wrong, the guard cannot catch
a base that is later than the camera's real year, so check N yourself.

## P3 — `dng-native-res`

Sets the DNG header `DefaultCropOrigin` and `DefaultCropSize` of the five 2K (CinemaDNG)
modes to (0,0) and 1952×1112. The camera already captures 1952×1112; the header only declared
the central 1920×1080 as the visible area. With this patch RAW clips need no exiftool batch
step afterwards. The idea comes from
[Eloren1/bmpcc-og-full-res](https://github.com/Eloren1/bmpcc-og-full-res), which does the same
with exiftool after the fact.

It only affects CinemaDNG; ProRes is unchanged. The header declaration changes, not the sensor
readout mode, and how the extra edge pixels are treated is up to the editing software
(Resolve shows 1952×1112 with clean edges). It has been checked only with exiftool and DaVinci
Resolve; other editing software is untested.

## SD — `sd-highspeed-fix`

Reproduces the three changes of Kranski's `bd73_281_HSFIX.bin`
([Kranski/bmpcc-og-community-firmware](https://github.com/Kranski/bmpcc-og-community-firmware)):
the card-register (CSD) check is relaxed, SCR read errors are ignored, and the speed switch asks
for plain High Speed (3.3 V) instead of UHS (UHS needs 1.8 V signalling, which this camera
never sets up). Three words in the BlamOS blob change (offsets `0xDEE4`, `0xE980`, `0xEA94`);
the FPGA image is untouched.

Built on its own, the output is byte-identical to the image Kranski publishes (checked by
SHA-256). The changed locations do not overlap those of P1–P3, so the patches stack.

Hardware check (2026-12-14/15, one camera body), alone and stacked with P1, P2 and P3: a
SanDisk Extreme 128GB and a SanDisk Extreme PRO 64GB (both microSD in adapters; CrystalDiskMark
SEQ1M Q1T1 write 89 and 88 MB/s) were not recognized on the stock image, and afterwards
recorded 30 fps CinemaDNG RAW with no missing frames: about 30 seconds on each card, and one
9 min 32 s take (17,164 frames, about 58 MB/s) on the Extreme 128GB. A Kingston Canvas Select Plus
that already worked did not regress (same data rate before and after). Cards were swapped
without rebooting, the DNGs played in DaVinci Resolve, and the time sync (P2), minute borrow (P1)
and 1952×1112 size (P3) still behaved as before. **Not tested: ProRes, other cards, other camera
bodies, takes longer than about ten minutes.**

It cannot make a slow card fast: RAW needs roughly
60 MB/s sustained write (23.98–25p) or 75 MB/s (30p), and the speed printed on a card is usually
its read speed.

## Combination rules

* `version-bump` with a version other than 2.1 together with `rtc-year-base`: warning. The original
  Camera Setup then decides an update is needed and no longer syncs the time, while P2 needs
  that sync after flashing.
* `sd-highspeed-fix` together with P1, P2 or P3: no warning; the combination was checked on hardware (see the SD section).

## Verifying a build

The unit tests (`python -m unittest discover tests`; set `BMPCC_STOCK` to the stock image to run
the image tests) build every combination and compare the SHA-256 with the images that were
flashed and tested on the author's camera:

| Selection | SHA-256 |
|-----------|---------|
| P1 | `d175b24c667c948275d37cda0de39d4b44c0ba71c3c93694f326b77aff73bf48` |
| P1 + P2 | `26b1aa725b3b1acfa57d95bec898920e9ddc305e8e77c91f0f1f4fa9ee890dab` |
| P1 + P3 | `a62c8c74b958501df2d6061ad5e6f749ccb3c17766ba4e30f783438c3a62ce64` |
| P1 + P2 + P3 | `5b93d59b567a4fd35105ee4bfbe711cff9774e529a6963ff619dc59c3a33ee64` |
| SD only | `41c3610ecd5d4cf60c5b28d2cd8a7ddcd7ae11734f8cbebb96eed434313e9206` |
| P1 + P2 + P3 + SD | `9f5f8d62f368a6ea8ef6092dc9963f3b1d925900288eec246f17f499684351e8` |

A matching hash proves the build is the same as the tested image, not that a patch is correct on
your hardware. Flash with a spare body in reach and read [SAFETY.md](SAFETY.md).
