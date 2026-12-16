# Writing a patch

A patch receives a `FirmwareImage` whose `blob` is the **decompressed BlamOS
ELF**. Edit the blob, and the pipeline repacks + verifies the container.

## Minimal example

```python
from bmpcc_pipeline.patcher import FirmwareImage
from bmpcc_pipeline.patches import Patch


class RenameMode(Patch):
    key = "rename-2k"
    name = "Rename a mode label"
    description = "Example: rename the 2Kp30 menu label."

    def apply(self, image: FirmwareImage, **kwargs):
        # same-length replacement keeps every address stable
        image.replace(b"2Kp30\x00", b"2KTE5\x00")
```

Register it in `bmpcc_pipeline/patches.py`:

```python
PATCHES = {p.key: p for p in (VersionBump(), Enable60p(), RenameMode())}
```

and it appears in the GUI and `--patch` list automatically.

## `FirmwareImage` API

| Method | Purpose |
|--------|---------|
| `image.va2fo(va)` | virtual address → offset in `image.blob` |
| `image.read_u32(va)` | read a big-endian word |
| `image.write_u32(va, value)` | write a big-endian word |
| `image.write_bytes(va, raw)` | write raw bytes at a VA |
| `image.replace(old, new, limit=1)` | exact byte replacement (fails unless count matches) |
| `image.version()` | current BlamOS version string |
| `image.blob` | the editable `bytearray` |

| `image.read_at(offset, n)` / `image.write_at(offset, raw)` | read/write at an offset in `image.blob` |

After `apply()`, the framework calls `rebuild()` and verifies the result.

## Describing a patch, stacking, and parameters

A patch can declare more than `key`, `name` and `description`: `summary`, `category`,
`limits`, `side_effects` (`SideEffect(code, text)`), `verified`, `writes`, `credits` and
`params` (`Param(...)`). `list`, `info` and the GUI show these fields, and an optional `zh`
dict carries a Traditional Chinese version of each text. The GUI's *Simple* view uses the
optional `simple` declaration instead: a plain `name`, a one-sentence `line` (`{year}` is filled
in for a year-base patch), up to two `good` (limits worth keeping), and optionally a shorter
`after`, each in `en` and `zh`. Every sentence there must be backed by the detailed fields; a
unit test (`tests/test_simple.py`) checks that both languages exist and stay short, and
`list --json` shows it under `simple`. See the module docstring of
`bmpcc_pipeline/patches.py` and the patches in `docs/CLOCK_DNG_SD_PATCHES.md` for examples.

Patches stack: `--patch` can be repeated and the patches are applied in **registration order**
to the same image. Writes made through `write_u32`, `write_bytes`, `write_at` and `replace` are
recorded per patch, and two different patches writing overlapping bytes is refused. Declare a
`Param` and the CLI generates the flag; `apply()` receives the value (or the default) as a keyword
argument.

## Rules of thumb

* **Keep string lengths identical** unless you know nothing after the string
  depends on its position (the ELF is position-sensitive).
* Prefer editing a **descriptor or data table** over code. Code patches need
  MicroBlaze encodings; `mbdis.py` can decode instructions for verification.
* A code cave approach is possible but the cave must fit an unused, file-backed
  zero region and the hook must preserve registers.
* Test with the **version-bump** patch first to prove the flash path.

## Testing

```powershell
python -m bmpcc_pipeline.cli build data-bd73.bin out.bin --patch <key>
python -m bmpcc_pipeline.cli verify out.bin
```

Then flash with the GUI (or `camsetup-patch` + the updater).
