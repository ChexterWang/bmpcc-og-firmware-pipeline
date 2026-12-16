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
``notes``
    Optional side remarks, shown after the verification.
``simple``
    The short wording of the GUI's "Simple" view, ``{"en": {...}, "zh": {...}}``
    with ``name`` (plain title), ``line`` (one sentence, may contain ``{year}``)
    and ``good`` (the one or two limits worth keeping).  Every sentence must be
    backed by the detailed fields above: no claim that is not made there.
    What the user must do after flashing comes from ``side_effects``; the
    optional ``after`` gives a shorter wording of the same sentences, one per
    side effect, for the Simple view's own "After flashing" heading.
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

def _type_word(t):
    """Plain words for a parameter type, as (English, Chinese) with the article."""
    return {int: ("a whole number", "整數"), str: ("text", "文字")}.get(t, (t.__name__, t.__name__))



def _pair(en, zh):
    return {"en": en, "zh": zh or en}


class Patch:
    key = ""
    code = ""
    name = ""
    summary = ""
    description = ""
    category = "preference"
    status = ""  # verified | test | experimental: shown as a badge by front ends
    experimental = False
    limits = ()
    side_effects = ()
    verified = ""
    notes = ()
    simple = None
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
                raise ValueError(f"{p.label} must be {_type_word(p.type)[0]}: {raw!r}")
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
                    f"{p.label} must be {_type_word(p.type)[0]}.",
                    f"{p.label_zh or p.label} 必須是{_type_word(p.type)[1]}。"))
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

    def display_name(self, lang="en", view="detailed"):
        """The name as the list shows it: the plain title in the Simple view."""
        if view == "simple":
            return self.simple_text(lang)[0]
        return self.tr("name", lang)

    def simple_text(self, lang="en", year=None):
        """The Simple view's ``(name, line, good)`` in ``lang``.

        ``{year}`` in the line is replaced by ``year`` (the year base in effect)
        when given.  Falls back to the plain ``name`` and ``summary`` for a patch
        that declares no ``simple`` text.
        """
        if not self.simple:
            return self.tr("name", lang), self.tr("summary", lang), ()
        s = self.simple.get(lang) or self.simple["en"]
        line = s["line"].replace("{year}", str(year)) if year is not None else s["line"]
        return s["name"], line, tuple(s["good"])

    def simple_after(self, lang="en"):
        """What to do after flashing, for the Simple view.

        The Simple view puts these under its own "After flashing" heading, so a
        patch may declare ``after`` (one shorter sentence per side effect) to
        avoid repeating "After flashing,"; otherwise the side effects are used as they are.
        """
        s = (self.simple or {}).get(lang) or (self.simple or {}).get("en") or {}
        if s.get("after"):
            return tuple(s["after"])
        return tuple((se.zh if lang == "zh" and se.zh else se.en) for se in self.side_effects)

    def to_dict(self):
        """JSON-friendly description; every text is ``{en, zh}``."""
        def simple():
            if not self.simple:
                return None
            en, zh = self.simple["en"], self.simple.get("zh") or self.simple["en"]
            a_zh = self.simple_after("zh")
            return {
                "name": _pair(en["name"], zh["name"]),
                "line": _pair(en["line"], zh["line"]),
                "good": [_pair(e, zh["good"][i] if i < len(zh["good"]) else "")
                         for i, e in enumerate(en["good"])],
                "after": [_pair(e, a_zh[i] if i < len(a_zh) else "")
                          for i, e in enumerate(self.simple_after("en"))],
            }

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
            "status": self.status,
            "experimental": self.experimental,
            "name": pair("name"),
            "summary": pair("summary"),
            "description": pair("description"),
            "limits": pairs("limits"),
            "side_effects": [
                {"code": s.code, "text": _pair(s.en, s.zh)} for s in self.side_effects],
            "verified": pair("verified"),
            "notes": pairs("notes"),
            "simple": simple(),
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
        "Changes the BlamOS version string (e.g. 2.1 to 2.2) with no code "
        "changes. Use this to prove the patch/flash pipeline works."
    )
    category = "test"
    status = "test"
    simple = {
        "en": {
            "name": "Change the version number (test only)",
            "line": "Changes only the version label, to test the flashing steps.",
            "good": ("When the version is not 2.1, the original Camera Setup no longer syncs the time.",),
        },
        "zh": {
            "name": "改版本號（僅供測試）",
            "line": "只改版本標籤，用來測試刷機流程。",
            "good": ("版本不是 2.1 時，原版 Camera Setup 不再同步時間。",),
        },
    }
    limits = (
        "The version string must be exactly 3 characters.",
        "When the version is not 2.1, the original Camera Setup decides an "
        "update is needed and no longer syncs the time.",
    )
    verified = "Marked by upstream as a safe pipeline test."
    writes = "Replaces the version string 2.1 with the chosen value (1 place in BlamOS)."
    credits = ("mburlesstar-stack/bmpcc-og-firmware-pipeline (the original version-bump example)",)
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
        "credits": ("mburlesstar-stack/bmpcc-og-firmware-pipeline（原始的版本號修改範例）",),
    }

    def apply(self, image, version="2.2", **kwargs):
        if len(version) != 3:
            raise ValueError("version must be exactly 3 characters, e.g. 2.2")
        image.replace(b"2.1\x00", version.encode() + b"\x00")


class Enable60p(Patch):
    key = "enable-60p"
    code = ""
    name = "Enable 1080p60"
    summary = "Adds a 1080p60 mode (preview and recording are broken)"
    description = (
        "Adds 1080p60 by replacing the 2Kp30 mode descriptor. The menu and "
        "ProRes recording accept it, but on the OG the preview/recording is "
        "broken (purple bars / alternating exposure) because the FPGA "
        "video pipeline has no 60p timing. For research only."
    )
    category = "experimental"
    status = "experimental"
    simple = {
        "en": {
            "name": "Add a 1080p60 mode (broken)",
            "line": "Adds a 1080p60 menu entry, but preview and recording do not work.",
            "good": ("For research only. Ticking it asks for confirmation.",),
        },
        "zh": {
            "name": "加入 1080p60 模式（已損壞）",
            "line": "選單多出 1080p60，但預覽與錄影都不能用。",
            "good": ("僅供研究。勾選時會要求確認。",),
        },
    }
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
    credits = ("mburlesstar-stack/bmpcc-og-firmware-pipeline (the original 1080p60 descriptor)",)
    zh = {
        "name": "啟用 1080p60",
        "summary": "加入 1080p60 模式（預覽與錄影損壞）",
        "description": "用 1080p60 取代 2Kp30 的模式描述。選單與 ProRes 錄影會接受它，"
                       "但在原版相機上預覽與錄影都是壞的（紫色條、交替曝光），因為 FPGA "
                       "的影像管線沒有 60p 時序。僅供研究。",
        "limits": ("預覽與錄影損壞，無法實際使用。",
                   "會覆蓋 2Kp30 模式（index 9），這個模式之後就沒有了。",
                   "寫入 VA 0x48866228 的名稱槽，這段屬於一個兩層表的一部分，是否安全的結論未驗證。"),
        "verified": "上游標示：選單與 ProRes 錄影接受，但預覽與錄影損壞。",
        "writes": "取代 2Kp30 模式描述（index 9），並寫入名稱槽 VA 0x48866228。",
        "credits": ("mburlesstar-stack/bmpcc-og-firmware-pipeline（原始的 1080p60 模式描述）",),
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
# Helpers shared by the instruction-level patches below.

def _words(*ws):
    return b"".join(struct.pack(">I", w) for w in ws)


def _expect(image, va, words):
    """Refuse to patch unless ``va`` holds exactly the stock instruction words."""
    fo = image.va2fo(va)
    got = bytes(image.blob[fo:fo + 4 * len(words)])
    if got != _words(*words):
        raise ValueError(f"unexpected bytes at {va:#x}: {got.hex()}")


def _expect_at(image, fo, raw):
    """Same as :func:`_expect` for a blob (file) offset."""
    got = image.read_at(fo, len(raw))
    if got != raw:
        raise ValueError(f"unexpected bytes at blob offset {fo:#x}: {got.hex()}")


def _brid(pc, target):
    off = (target - pc) & 0xFFFFFFFF
    if not (off < 0x8000 or off >= 0xFFFF8000):
        raise ValueError("branch target out of 16-bit range")
    return 0xB8100000 | (off & 0xFFFF)


_NOP = 0x80000000


# ---------------------------------------------------------------------------
# P1: fix-time-adjust

_ADJ_HOUR = 0x488183D8
_ADJ_MIN = 0x488183FC
_NORMALIZER = 0x488181E0


def _adj_stock(field):
    """The stock ``adjust_<field>`` function: 9 words."""
    return [0xE0850000 | field, 0x3021FFE4, 0xF9E10000, 0x10C62000,
            None, 0xF0C50000 | field, 0xE9E10000, 0xB60F0008, 0x3021001C]


class FixTimeAdjust(Patch):
    key = "fix-time-adjust"
    code = "P1"
    name = "Fix time adjust"
    summary = "Fixes hour/minute jumping to a wrong value when lowered below 0"
    description = (
        "Fixes time setting: lowering the hour or minute below 0 jumps to a "
        "wrong value (minutes jump to 15). Two small functions are rewritten "
        "so that lowering borrows correctly, e.g. 10:00 lowered becomes 09:59."
    )
    category = "fix"
    status = "verified"
    simple = {
        "en": {
            "name": "Fix the time-setting bug",
            "line": "Lowering the hour or minute no longer jumps to a wrong value.",
            "good": (),
        },
        "zh": {
            "name": "修正時間設定的 bug",
            "line": "時、分往下調不會再跳到錯誤的值。",
            "good": (),
        },
    }
    limits = (
        "Stock 2.1 (BlamOS) images only; the original instructions are checked "
        "word by word before patching, and the build is refused on any mismatch.",
        "Month wrap-around is not handled (original behavior): lowering "
        "January stays at January, and raising December gives January of the "
        "same year.",
    )
    verified = ("Hardware-verified: lowering hours and minutes below 0 borrows "
                "correctly (10:00 lowered gives 09:59), and the times in "
                "recording file names are correct.")
    writes = "Rewrites 2 small functions (VA 0x488183D8-0x4881841F, 72 bytes)."
    zh = {
        "name": "修正時間調整",
        "summary": "修正時、分往下調到 0 以下會跳到錯誤值的 bug",
        "description": "修正時間設定：時、分往下調到 0 以下時會跳到錯誤的值（分鐘會跳到 15）。"
                       "改寫兩個小函式，往下調改成借位，例如 10:00 往下變 09:59。",
        "limits": ("只支援 stock 2.1（BlamOS）映像；套用前逐字核對原始指令，不符就拒絕。",
                   "月份循環不處理，維持原行為：1 月往下停在 1 月、12 月往上變成同年 1 月。"),
        "verified": "已實機驗證：時、分往下調到 0 以下會正確借位（10:00 往下得 09:59），"
                    "錄影檔名的時間正常。",
        "writes": "改寫 2 個小函式（VA 0x488183D8-0x4881841F，72 bytes）。",
    }

    def apply(self, image, **kwargs):
        for va, field in ((_ADJ_HOUR, 88), (_ADJ_MIN, 89)):
            words = _adj_stock(field)
            words[4] = 0xB9F40000 | ((_NORMALIZER - (va + 16)) & 0xFFFF)  # brlid r15, normalizer
            _expect(image, va, words)
        hour = [
            0xE0850058,                          # lbui  r4, r5, 88   hour
            0x10843000,                          # addk  r4, r4, r6   + delta
            0x30840018,                          # addik r4, r4, 24   + 24
            0xF0850058,                          # sbi   r4, r5, 88
            0xE0850057,                          # lbui  r4, r5, 87   day
            0x3084FFFF,                          # addik r4, r4, -1   - 1
            _brid(_ADJ_HOUR + 0x18, _NORMALIZER),  # brid normalizer (tail call)
            0xF0850057,                          # sbi   r4, r5, 87   (delay slot)
            _NOP,
        ]
        minute = [
            0xE0850059,                          # lbui  r4, r5, 89   minute
            0x10843000,                          # addk  r4, r4, r6   + delta
            0x3084003C,                          # addik r4, r4, 60   + 60
            0xF0850059,                          # sbi   r4, r5, 89
            _brid(_ADJ_MIN + 0x10, _ADJ_HOUR),   # brid adjust_hour (hour -1)
            0x30C0FFFF,                          # addik r6, r0, -1   (delay slot)
            _NOP, _NOP, _NOP,
        ]
        image.write_bytes(_ADJ_HOUR, _words(*hour))
        image.write_bytes(_ADJ_MIN, _words(*minute))


# ---------------------------------------------------------------------------
# P2: rtc-year-base

# (VA, stock word, immediate as a function of the year base N)
_P2_SITES = (
    (0x487A793C, 0x30E707D0, lambda n: n),       # RTC read  +2000 -> +N
    (0x487A7AA4, 0x3273F830, lambda n: -n),      # RTC write -2000 -> -N
    (0x4881817C, 0x30A007CF, lambda n: n - 1),   # UI clamp  1999  -> N-1
    (0x488181C4, 0x306007D0, lambda n: n),       # UI clamp  2000  -> N
)


def _check_year_base(n, today):
    out = []
    year = today.year
    for v, what in ((n, "N"), (n - 1, "N-1"), (-n, "-N")):
        if not -32768 <= v <= 32767:
            out.append(("error",
                        f"Year base {n}: {what} does not fit the signed 16-bit instruction immediate.",
                        f"Year base {n}：{what} 超出 16-bit 有號立即值範圍。"))
            return out
    if n > year:
        out.append(("error",
                    f"Year base {n} is later than this year ({year}): today's date could not be written to the RTC.",
                    f"Year base {n} 大於今年（{year}）：今年的日期會寫不進 RTC。"))
    elif n < year - 99:
        out.append(("error",
                    f"Year base {n} is too small: the RTC stores only 99 years from the base year, so this year ({year}) would fall outside.",
                    f"Year base {n} 太小：RTC 只能存從基準年起算的 99 年，今年（{year}）會超出。"))
    elif n > 2099:
        out.append(("error",
                    "Year base cannot be later than 2099 (the menu year limit).",
                    "Year base 不能大於 2099（選單年份上限）。"))
    else:
        if n < 2000:
            out.append(("warn",
                        f"Year base {n} is before 2000: file timestamps before 2000 take a different code path and the behavior is untested.",
                        f"Year base {n} 小於 2000：早於 2000 年的檔案時間戳走不同路徑，行為沒測過。"))
        if n == 2000:
            out.append(("info", "Year base 2000 is the same as stock, so nothing changes.",
                        "Year base 2000 與 stock 相同，等於沒改。"))
        out.append(("info",
                    f"The menu year range will be {n} to {min(n + 99, 2099)}; after a clock reset the camera shows {n}-01-01 (the time of day depends on your time zone, for example 08:00 at UTC+8).",
                    f"選單年份可調範圍會是 {n} 到 {min(n + 99, 2099)}；時鐘重設後顯示 {n}-01-01（幾點依時區而定，例如 UTC+8 是 08:00）。"))
    return out


class RtcYearBase(Patch):
    key = "rtc-year-base"
    code = "P2"
    name = "RTC year base"
    summary = "Default year after a clock reset becomes N (default 2024)"
    description = (
        "The camera's real-time clock (RTC) keeps the date and time while the "
        "camera is off. When the clock fails or the battery runs out, the "
        "camera resets to 2000-01-01. This patch changes the year base from "
        "2000 to N, so the camera resets to N-01-01 instead, and the menu year "
        "range becomes N to 2099."
    )
    category = "preference"
    status = "verified"
    simple = {
        "en": {
            "name": "Set the default year after a clock reset",
            "line": "After a reset the camera starts from {year} instead of 2000.",
            "after": ("Re-sync the time with the original Camera Setup "
                      "(open the program first, then plug in the camera).",),
            "good": (),
        },
        "zh": {
            "name": "設定時鐘重設後的預設年份",
            "line": "時鐘重設後，相機從 {year} 年開始，不是 2000 年。",
            "after": ("用原版 Camera Setup 重新同步時間（先開程式再插相機）。",),
            "good": (),
        },
    }
    limits = (
        "After flashing, the value stored in the RTC is read shifted, so you "
        "must re-sync the time with the original Camera Setup from Program "
        "Files. A CameraSetup.exe patched by this tool never syncs the time; "
        "use it only for flashing.",
        "N must be between this year minus 99 and this year, and no later "
        "than 2099. A later N does not work: today's date cannot be written to "
        "the RTC, syncing is ignored and the menu cannot go below N.",
        "N of 2000 or later is recommended: file timestamps before 2000 take a "
        "different code path. N = 2000 changes nothing (same as stock).",
        "N does not need to be a multiple of 4: the leap-year logic works on "
        "the absolute year, independent of the base (tested).",
    )
    side_effects = (
        SideEffect(
            "resync-clock",
            "After flashing, re-sync the time with the original Camera Setup "
            "(open the program first, then plug in the camera).",
            "刷入後須用原版 Camera Setup 重新同步時間（先開程式再插相機）。"),
    )
    verified = (
        "Hardware-verified for N={2020, 2024, 2026}; the N=2028 negative test "
        "(N later than this year) failed cleanly: syncing had no effect and "
        "the menu year floor was N. "
        "Other N within the window are inferred from the code structure, not "
        "tested; N below 2000 is untested."
    )
    notes = (
        "After a clock reset, the time of day depends on your time zone, for "
        "example 08:00 at UTC+8 (not verified).",
    )
    writes = ("4 instruction immediates (VA 0x487A793C, 0x487A7AA4, "
              "0x4881817C, 0x488181C4).")
    params = (
        Param("year_base", "--year-base", int, 2024, "Year base", "年份基準",
              "A year, for example 2024. Allowed: this year minus 99 up to this year; 2000 or later is recommended.",
              "西元年，例如 2024。可用範圍：今年減 99 到今年；建議 2000 以後。", validate=_check_year_base),
    )
    zh = {
        "name": "RTC 年份基準",
        "summary": "時鐘重設後的預設年份改成 N（預設 2024）",
        "description": "相機的 RTC（即時時鐘）在關機時保存日期與時間。時鐘失效或電池耗盡後，"
                       "相機會重設成 2000-01-01。這個 patch 把年份基準從 2000 改成 N，"
                       "重設後就變成 N-01-01，選單的年份可調範圍也變成 N 到 2099。",
        "limits": ("刷入後 RTC 內的值會被平移解讀，必須用 Program Files 的原版 Camera Setup 重新同步時間。"
                   "本工具修改過的 CameraSetup.exe 永遠不會同步時間，只能拿來刷機。",
                   "N 必須介於今年減 99 與今年之間，且不大於 2099。N 大於今年無效：今年的日期寫不進 RTC，"
                   "同步被忽略，選單也調不到 N 以下。",
                   "建議 N 不小於 2000：早於 2000 年的檔案時間戳走不同路徑。N=2000 等於沒改，與 stock 相同。",
                   "N 不必是 4 的倍數：閏年判斷作用於絕對年份，與基準無關（已實測）。"),
        "verified": "N={2020, 2024, 2026} 已實機驗證；N=2028 負面測試"
                    "（N 大於今年）乾淨失敗：同步無效、選單年份下界等於 N；窗口內其他 N 為結構推論，"
                    "未實測；N 小於 2000 未測。",
        "notes": ("時鐘重設後的時間（幾點）依時區而定，例如 UTC+8 是 08:00（未驗證）。",),
        "writes": "4 個指令立即值（VA 0x487A793C、0x487A7AA4、0x4881817C、0x488181C4）。",
    }

    def apply(self, image, year_base=2024, **kwargs):
        errors = [en for lvl, en, _ in _check_year_base(year_base, datetime.date.today())
                  if lvl == "error"]
        if errors:
            raise ValueError(errors[0])
        for va, stock, imm in _P2_SITES:
            _expect(image, va, [stock])
            image.write_u32(va, (stock & 0xFFFF0000) | (imm(year_base) & 0xFFFF))


# ---------------------------------------------------------------------------
# P3: dng-native-res

_MODE_BASE = 0x48865C6C
_MODE_STRIDE = 0x48


class DngNativeRes(Patch):
    key = "dng-native-res"
    code = "P3"
    name = "DNG native resolution"
    summary = "RAW is saved directly at 1952x1112"
    description = (
        "Makes the camera save RAW (CinemaDNG) clips at their native 1952x1112. "
        "The camera already captures 1952x1112, but the file header marked only "
        "the central 1920x1080 as the visible area. With this patch RAW clips "
        "no longer need an exiftool batch step afterwards."
    )
    category = "preference"
    status = "verified"
    simple = {
        "en": {
            "name": "Save RAW at the full 1952x1112",
            "line": "RAW clips come out at 1952x1112, with no exiftool step.",
            "good": ("Checked only with exiftool and DaVinci Resolve.",),
        },
        "zh": {
            "name": "RAW 存成完整的 1952x1112",
            "line": "RAW 影片直接是 1952x1112，不必再用 exiftool 處理。",
            "good": ("只用 exiftool 與 DaVinci Resolve 檢查過。",),
        },
    }
    limits = (
        "Affects CinemaDNG (RAW) only; ProRes is unchanged (tested).",
        "Changes the header declaration, not the sensor readout mode.",
        "How the extra edge pixels are treated is up to the editing software; "
        "Resolve shows 1952x1112 with clean edges (tested).",
        "Checked only with exiftool and DaVinci Resolve; other editing software "
        "is untested.",
    )
    verified = ("Hardware-verified: exiftool reads 1952x1112 / (0,0); "
                "Resolve shows the resolution and edges correctly; in-camera "
                "playback of 2K RAW is normal.")
    writes = ("The DefaultCropOrigin/DefaultCropSize fields of the five 2K "
              "(CinemaDNG) mode descriptors (modes 5 to 9).")
    credits = ("Concept from Eloren1/bmpcc-og-full-res (exiftool batch script)",)
    zh = {
        "name": "DNG 原生解析度",
        "summary": "RAW 直接存成 1952×1112",
        "description": "讓相機把 RAW（CinemaDNG）直接存成原生的 1952×1112。"
                       "相機本來就擷取 1952×1112 的影像，只是檔案標頭只標示中間的 1920×1080 為可見範圍；"
                       "改完後 RAW 不必再事後用 exiftool 批次改。",
        "limits": ("只影響 CinemaDNG（RAW）；ProRes 不變（已實測）。",
                   "改的是檔頭宣告，不是感光元件的擷取模式。",
                   "多出來的邊緣像素怎麼處理由後製軟體決定；Resolve 顯示 1952×1112、邊緣正常（已實測）。",
                   "只用 exiftool 與 DaVinci Resolve 檢查過；其他剪輯軟體沒測。"),
        "verified": "已實機驗證：exiftool 讀到 1952×1112 / (0,0)，Resolve 解析度與邊緣正常，"
                    "相機回放 2K RAW 正常。",
        "writes": "五個 2K（CinemaDNG）模式描述（模式 5 到 9）裡的 DefaultCropOrigin 與 DefaultCropSize 欄位。",
        "credits": ("概念來自 Eloren1/bmpcc-og-full-res（exiftool 批次腳本）",),
    }

    def apply(self, image, **kwargs):
        for i in range(5, 10):
            e = _MODE_BASE + i * _MODE_STRIDE
            _expect(image, e, [1952, 1112])                    # capture w/h
            _expect(image, e + 56, [16, 16, 1920, 1080])       # crop origin / size
            image.write_bytes(e + 56, _words(0, 0, 1952, 1112))


# ---------------------------------------------------------------------------
# SD: sd-highspeed-fix (reproduces the 3 changes of Kranski's HSFIX image)

#: (blob offset of the stock bytes to check, stock, offset to write, new bytes)
_SD_SITES = (
    (0xDEE4, bytes.fromhex("12630000"), 0xDEE5, bytes.fromhex("60")),
    (0xE980, bytes.fromhex("AB180001"), 0xE980, bytes.fromhex("13000000")),
    (0xEA94, bytes.fromhex("30E03103"), 0xEA96, bytes.fromhex("FFF1")),
)


class SdHighspeedFix(Patch):
    key = "sd-highspeed-fix"
    code = "SD"
    name = "SD card high-speed fix"
    summary = "Newer SDXC cards are recognized and can record RAW"
    description = (
        "Lets newer SDXC cards be recognized and record RAW: relaxes the "
        "card-register (CSD) check, ignores SCR read errors, and asks for plain "
        "High Speed (3.3 V) instead of UHS (UHS needs 1.8 V signalling, which "
        "this camera never sets up)."
    )
    category = "compat"
    status = "verified"
    simple = {
        "en": {
            "name": "Support newer SD cards",
            "line": "Newer SDXC cards are recognized and can record RAW.",
            "good": ("It cannot make a slow card fast: RAW needs about 60 MB/s sustained write.",),
        },
        "zh": {
            "name": "支援較新的 SD 卡",
            "line": "較新的 SDXC 卡能被辨識並錄 RAW。",
            "good": ("不能讓慢卡變快：RAW 約需持續寫入 60 MB/s。",),
        },
    }
    limits = (
        "Changes only 3 words; the FPGA image is untouched. Stock 2.1 images only.",
        "It cannot make a slow card fast: RAW needs roughly 60 MB/s sustained "
        "write (23.98-25p) or 75 MB/s (30p); a 45 MB/s card drops frames.",
        "The speed printed on a card is usually its read speed; measure write "
        "speed with CrystalDiskMark (SEQ1M Q1T1, 8 GiB).",
        "Checked on one camera body with three cards, 30 fps RAW of about 30 "
        "seconds each plus one 9 min 32 s take; ProRes was not tested.",
    )
    verified = ("Tested by the source author on cards such as SanDisk Extreme "
                "64GB and Lexar SILVER PRO 128GB. Hardware-verified on this "
                "camera, alone and combined with Fix time adjust, RTC year base "
                "and DNG native resolution: "
                "SanDisk Extreme 128GB and Extreme PRO 64GB (microSD in "
                "adapters) were not recognized on stock and recorded 30 fps "
                "RAW without dropped frames afterwards; a Kingston Canvas "
                "Select Plus that already worked did not regress.")
    writes = "3 words (blob offsets 0xDEE4, 0xE980, 0xEA94)."
    credits = ("Kranski/bmpcc-og-community-firmware (HSFIX)",)
    zh = {
        "name": "SD 卡高速修正",
        "summary": "新型 SDXC 卡可辨識並錄 RAW",
        "description": "讓較新的 SDXC 卡能被辨識並錄 RAW：放寬卡片暫存器（CSD）檢查，"
                       "忽略 SCR 讀取錯誤，速度切換改要求 High Speed（3.3 V）而不是 UHS"
                       "（UHS 需要 1.8 V，這台相機不會設定）。",
        "limits": ("只改 3 個 word，FPGA 映像不動；只支援 stock 2.1 映像。",
                   "不能讓慢卡變快：RAW 約需持續寫入 60 MB/s（23.98–25p）或 75 MB/s（30p），"
                   "45 MB/s 的卡會掉幀。",
                   "卡上標示的速度通常是讀取速度；寫入速度要用 CrystalDiskMark（SEQ1M Q1T1、8 GiB）量。",
                   "在一台機身、三張卡上檢查過：各約 30 秒的 30 fps RAW，加一段 9 分 32 秒；ProRes 沒測。"),
        "verified": "來源作者在 SanDisk Extreme 64GB、Lexar SILVER PRO 128GB 等卡上實測通過。"
                    "本機已實機驗證，單獨與搭配「修正時間調整」「RTC 年份基準」「DNG 原生解析度」都測過：SanDisk Extreme 128GB "
                    "與 Extreme PRO 64GB（microSD 加轉接卡）在 stock 上認不到，刷入後錄 30 fps RAW 無掉幀；"
                    "原本就能用的 Kingston Canvas Select Plus 沒有退步。",
        "writes": "3 個 word（blob 偏移 0xDEE4、0xE980、0xEA94）。",
        "credits": ("Kranski/bmpcc-og-community-firmware（HSFIX）",),
    }

    def apply(self, image, **kwargs):
        for check_fo, stock, fo, new in _SD_SITES:
            _expect_at(image, check_fo, stock)
        for check_fo, stock, fo, new in _SD_SITES:
            image.write_at(fo, new)


# ---------------------------------------------------------------------------
# Registry.  The order here is the order patches are applied.
PATCHES = {p.key: p for p in (
    FixTimeAdjust(), RtcYearBase(), DngNativeRes(), SdHighspeedFix(),
    VersionBump(), Enable60p(),
)}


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
