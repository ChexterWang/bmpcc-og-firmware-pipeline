"""Built-in firmware patches.

Each patch receives a :class:`~bmpcc_pipeline.patcher.FirmwareImage` whose
``blob`` is the decompressed BlamOS ELF.  Patches edit the blob (by virtual
address or byte replacement); the container is rebuilt/verified afterwards.

Adding your own patch is easy: subclass :class:`Patch`, implement ``apply``,
fill in the declaration fields (they are what ``list``, ``info`` and the GUI
show), and register it in ``PATCHES``.  The registration order is also the
order in which selected patches are applied, so it decides the output bytes and
must not change once a patch is released.

Declaration fields (all text is English; the optional ``zh`` dict carries the
Traditional Chinese version of the same field):

``key``, ``code``, ``name``, ``summary``, ``description``
    Identity and a one-to-three sentence explanation.
``category``
    ``fix`` | ``preference`` | ``compat`` | ``test`` | ``experimental``.
``experimental``
    Needs explicit consent to build (CLI ``--allow-experimental``).
``limits``
    One sentence per restriction.
``side_effects``
    :class:`SideEffect` entries: things the user must do after flashing.
``verified``
    One sentence on what has (and has not) been tested on hardware.
``writes``
    Where the patch writes, for humans.
``credits``
    Sources and thanks.
``params``
    :class:`Param` entries; the CLI generates one flag per parameter.
"""

import dataclasses
import datetime
import struct

from .patcher import FirmwareImage, build_patched

LANGS = ("en", "zh")

_TABLE_BASE = 0x48865C6C
_ENTRY_SIZE = 0x48
_NAME_VA = 0x48866228


@dataclasses.dataclass(frozen=True)
class Issue:
    """One finding from :func:`check`.

    ``level`` is ``error`` (build refused), ``warn``, ``info`` or ``notice``
    (something the user must do after flashing).  ``code`` is a stable
    identifier (e.g. ``experimental``, ``resync-clock``) that front ends use
    instead of matching on text.
    """

    level: str
    patch: object  # patch key or None
    code: str
    en: str
    zh: str

    def text(self, lang="en"):
        return self.zh if lang == "zh" and self.zh else self.en


@dataclasses.dataclass(frozen=True)
class SideEffect:
    code: str
    en: str
    zh: str = ""


@dataclasses.dataclass(frozen=True)
class Param:
    """A patch parameter.  ``validate(value, today)`` returns a list of
    ``(level, en, zh)`` tuples (or nothing)."""

    id: str
    flag: str
    type: type
    default: object
    label: str
    label_zh: str = ""
    hint: str = ""
    hint_zh: str = ""
    validate: object = None


def _pair(en, zh):
    return {"en": en, "zh": zh or en}


class Patch:
    key = ""
    code = ""
    name = ""
    summary = ""
    description = ""
    category = "preference"
    experimental = False
    limits = ()
    side_effects = ()
    verified = ""
    writes = ""
    credits = ()
    params = ()
    zh = {}

    def apply(self, image: FirmwareImage, **kwargs):
        raise NotImplementedError

    # -- parameters ------------------------------------------------------
    def param_ids(self):
        return [p.id for p in self.params]

    def _coerce(self, param, raw):
        if param.type is int:
            if isinstance(raw, bool) or not isinstance(raw, (int, str)):
                raise ValueError
            if isinstance(raw, str) and not raw.strip().lstrip("-").isdigit():
                raise ValueError
            return int(raw)
        return param.type(raw)

    def resolve_params(self, values):
        """Return this patch's parameters: supplied value or default."""
        out = {}
        for p in self.params:
            raw = values.get(p.id, p.default)
            try:
                out[p.id] = self._coerce(p, raw)
            except (TypeError, ValueError):
                raise ValueError(f"{p.label} must be a valid {p.type.__name__}: {raw!r}")
        return out

    def validate(self, values, today=None):
        """Parameter checks for this patch; returns a list of :class:`Issue`."""
        today = today or datetime.date.today()
        issues = []
        for p in self.params:
            raw = values.get(p.id, p.default)
            try:
                value = self._coerce(p, raw)
            except (TypeError, ValueError):
                issues.append(Issue(
                    "error", self.key, "param-type",
                    f"{p.label} must be a valid {p.type.__name__}.",
                    f"{p.label_zh or p.label} 必須是有效的 {p.type.__name__}。"))
                continue
            for level, en, zh in (p.validate(value, today) if p.validate else ()) or ():
                issues.append(Issue(level, self.key, "param-" + p.id, en, zh))
        return issues

    # -- text ------------------------------------------------------------
    def tr(self, field, lang="en"):
        """Text field ``field`` in ``lang`` (falls back to English)."""
        en = getattr(self, field)
        if lang != "zh":
            return en
        zh = self.zh.get(field)
        if zh is None:
            return en
        return zh

    def to_dict(self):
        """JSON-friendly description; every text is ``{en, zh}``."""
        def pair(field):
            return _pair(getattr(self, field), self.zh.get(field))

        def pairs(field):
            en = list(getattr(self, field))
            zh = list(self.zh.get(field, ()))
            return [_pair(e, zh[i] if i < len(zh) else "") for i, e in enumerate(en)]

        return {
            "key": self.key,
            "code": self.code,
            "category": self.category,
            "experimental": self.experimental,
            "name": pair("name"),
            "summary": pair("summary"),
            "description": pair("description"),
            "limits": pairs("limits"),
            "side_effects": [
                {"code": s.code, "text": _pair(s.en, s.zh)} for s in self.side_effects],
            "verified": pair("verified"),
            "writes": pair("writes"),
            "credits": pairs("credits"),
            "params": [
                {
                    "id": p.id, "flag": p.flag, "type": p.type.__name__,
                    "default": p.default,
                    "label": _pair(p.label, p.label_zh),
                    "hint": _pair(p.hint, p.hint_zh),
                } for p in self.params],
        }


def _check_version(value, today):
    if len(value) != 3:
        return [("error",
                 "New version must be exactly 3 characters, for example 2.2.",
                 "新版本號必須剛好 3 個字元，例如 2.2。")]
    return []


class VersionBump(Patch):
    key = "version-bump"
    code = ""
    name = "Version bump (safe test)"
    summary = "Changes only the version string; for testing the flow"
    description = (
        "Changes the BlamOS version string (e.g. 2.1 -> 2.2) with no code "
        "changes. Use this to prove the patch/flash pipeline works."
    )
    category = "test"
    limits = (
        "The version string must be exactly 3 characters.",
        "When the version is not 2.1, the original Camera Setup decides an "
        "update is needed and no longer syncs the time.",
    )
    verified = "Marked by upstream as a safe pipeline test."
    writes = "Replaces the version string 2.1 with the chosen value (1 place in BlamOS)."
    params = (
        Param("version", "--version", str, "2.2", "New version", "新版本號",
              "Exactly 3 characters", "剛好 3 個字元", validate=_check_version),
    )
    zh = {
        "name": "版本號修改（安全測試）",
        "summary": "只改版本字串，用來驗證流程",
        "description": "改 BlamOS 的版本字串（例如 2.1 改成 2.2），不動任何程式碼。"
                       "用來證明 patch、刷機流程本身可以運作。",
        "limits": ("版本字串必須剛好 3 個字元。",
                   "版本號不是 2.1 時，原版 Camera Setup 會判定需要更新，之後不再同步時間。"),
        "verified": "上游標示為安全的流程測試。",
        "writes": "版本字串 2.1 改成指定值（BlamOS 內 1 處）。",
    }

    def apply(self, image, version="2.2", **kwargs):
        if len(version) != 3:
            raise ValueError("version must be exactly 3 characters, e.g. 2.2")
        image.replace(b"2.1\x00", version.encode() + b"\x00")


class Enable60p(Patch):
    key = "enable-60p"
    code = ""
    name = "Enable 1080p60 (experimental)"
    summary = "Adds a 1080p60 mode (preview and recording are broken)"
    description = (
        "Adds 1080p60 by replacing the 2Kp30 mode descriptor. The menu and "
        "ProRes recording accept it, but on the OG the preview/recording is "
        "broken (purple bars / alternating exposure) because the FPGA "
        "video pipeline has no 60p timing. For research only."
    )
    category = "experimental"
    experimental = True
    limits = (
        "Preview and recording are broken; not usable in practice.",
        "Overwrites the 2Kp30 mode (index 9); that mode is gone afterwards.",
        "Writes to the name slot at VA 0x48866228, part of a two-level table; "
        "whether that region is safe is unverified.",
    )
    verified = ("Upstream states the menu and ProRes recording accept it but "
                "preview and recording are broken.")
    writes = ("Replaces the 2Kp30 mode descriptor (index 9) and writes the name "
              "slot at VA 0x48866228.")
    zh = {
        "name": "啟用 1080p60（實驗）",
        "summary": "加入 1080p60 模式（預覽與錄影損壞）",
        "description": "用 1080p60 取代 2Kp30 的模式描述。選單與 ProRes 錄影會接受它，"
                       "但在原版相機上預覽與錄影都是壞的（紫色條、交替曝光），因為 FPGA "
                       "的影像管線沒有 60p 時序。僅供研究。",
        "limits": ("預覽與錄影損壞，無法實際使用。",
                   "會覆蓋 2Kp30 模式（index 9），這個模式之後就沒有了。",
                   "寫入 VA 0x48866228 的名稱槽，這段屬於一個兩層表的一部分，是否安全的結論未驗證。"),
        "verified": "上游標示：選單與 ProRes 錄影接受，但預覽與錄影損壞。",
        "writes": "取代 2Kp30 模式描述（index 9），並寫入名稱槽 VA 0x48866228。",
    }

    def apply(self, image, **kwargs):
        entry_va = _TABLE_BASE + 9 * _ENTRY_SIZE  # replace 2Kp30 (index 9)
        # free zero run used for the name
        name_off = image.va2fo(_NAME_VA)
        if any(image.blob[name_off:name_off + 8]):
            raise ValueError("name slot at 0x48866228 is not empty")
        words = [
            1920, 1080,        # capture w/h
            0x0C, 0x20,        # model flags A/B
            60000, 1000,       # fps num/den
            60000, 60,         # nominal / integer fps
            1, 16, 0, 0,       # standard code (1080p60)
            9,                 # mode index
            _NAME_VA,          # name pointer
            0, 0,              # flags C/D
            1920, 1080,        # output w/h
        ]
        image.write_bytes(_NAME_VA, b"1080p60\x00")
        image.write_bytes(entry_va, b"".join(struct.pack(">I", w) for w in words))


# ---------------------------------------------------------------------------
# Registry.  The order here is the order patches are applied.
PATCHES = {p.key: p for p in (VersionBump(), Enable60p())}


def get_patch(key):
    try:
        return PATCHES[key]
    except KeyError:
        raise ValueError(f"unknown patch {key!r}; available: {', '.join(PATCHES)}")


def ordered(keys):
    """Patch objects for ``keys`` in registry order (duplicates ignored)."""
    wanted = set(keys)
    unknown = wanted - set(PATCHES)
    if unknown:
        raise ValueError(
            f"unknown patch {sorted(unknown)[0]!r}; available: {', '.join(PATCHES)}")
    return [p for k, p in PATCHES.items() if k in wanted]


# ---------------------------------------------------------------------------
# Combination rules: each takes (keys, params) and returns a list of Issue.
# ``params`` are the resolved parameter values of the selected patches.

def _rule_version_with_rtc(keys, params):
    if "version-bump" not in keys:
        return []
    version = params.get("version")
    if version == "2.1":
        return []
    if "rtc-year-base" in keys:
        return [Issue(
            "warn", "version-bump", "combo-version-resync",
            "version-bump together with rtc-year-base: when the version is not "
            "2.1 the original Camera Setup will not sync the time, but "
            "rtc-year-base requires a re-sync after flashing. Using both is "
            "not recommended.",
            "version-bump 與 rtc-year-base 同時選：版本號不是 2.1 時原版 Camera Setup "
            "不會同步時間，但 rtc-year-base 刷入後必須同步，兩者不建議並用。")]
    return [Issue(
        "info", "version-bump", "version-not-21",
        "The version is not 2.1: the original Camera Setup will decide an "
        "update is needed and can no longer sync the time.",
        "版本號不是 2.1：原版 Camera Setup 會判定需要更新，之後無法用它同步時間。")]


RULES = [_rule_version_with_rtc]


def check(keys, params=None, today=None):
    """Validate a selection; returns a list of :class:`Issue`.

    Does not need the firmware: it covers the selection itself, parameter
    values, combination rules, side-effect notices and consent for
    experimental patches.
    """
    params = params or {}
    keys = list(dict.fromkeys(keys))
    issues = []
    if not keys:
        return [Issue("error", None, "no-patch", "No patch is selected.",
                      "還沒有選擇任何 patch。")]
    try:
        patches = ordered(keys)
    except ValueError as e:
        return [Issue("error", None, "unknown-patch", str(e), str(e))]
    resolved = {}
    for p in patches:
        issues.extend(p.validate(params, today))
        try:
            resolved.update(p.resolve_params(params))
        except ValueError:
            pass  # already reported by validate()
    selected = {p.key for p in patches}
    for rule in RULES:
        issues.extend(rule(selected, resolved))
    for p in patches:
        for s in p.side_effects:
            issues.append(Issue("notice", p.key, s.code, s.en, s.zh or s.en))
        if p.experimental:
            issues.append(Issue(
                "warn", p.key, "experimental",
                f"{p.name} is experimental and needs explicit consent to build "
                f"(CLI: --allow-experimental).",
                f"{p.tr('name', 'zh')} 是 experimental，需要明確同意才會 build"
                f"（CLI：--allow-experimental）。"))
    return issues


def build_selected(data, keys, params=None, dry_run=False, today=None):
    """Check, order and build.  Raises ``ValueError`` if :func:`check` finds an
    error.  Experimental consent is the caller's job (the CLI and GUI ask)."""
    issues = check(keys, params, today)
    errors = [i for i in issues if i.level == "error"]
    if errors:
        raise ValueError("; ".join(i.en for i in errors))
    return build_patched(data, ordered(keys), params, dry_run=dry_run)
