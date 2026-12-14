"""Selection state of the patch field, without any Tk (so it can be tested).

The GUI keeps one :class:`PatchSelection`.  Everything the user can see that
depends on the selection (apply order, messages, the equivalent CLI line,
whether Build is allowed) comes from :meth:`PatchSelection.evaluate`, which is
built on the same :func:`patches.check` the CLI uses.
"""

import dataclasses

from . import patches


@dataclasses.dataclass
class Evaluation:
    order: list          # selected patch keys in apply order
    issues: list         # patches.Issue, without the CLI-only 'experimental' one
    cli: str             # equivalent command line
    can_build: bool
    bad_params: set      # (patch key, param id) with an error, to mark the entry red
    resync: list         # keys of selected patches with a 'resync-clock' side effect
    experimental: list   # keys of selected experimental patches


class PatchSelection:
    """Which patches are ticked and which options are customized."""

    def __init__(self):
        self.selected = set()
        self.custom = set()      # (patch key, param id) the user chose to change
        self.values = {}         # param id -> text, only meaningful while customized

    # -- editing ---------------------------------------------------------
    def set_selected(self, key, on):
        patches.get_patch(key)
        if on:
            self.selected.add(key)
            return
        self.selected.discard(key)
        for p in patches.get_patch(key).params:
            self.set_custom(key, p.id, False)

    def set_custom(self, key, pid, on):
        if on:
            self.custom.add((key, pid))
            self.values.setdefault(pid, str(self._param(key, pid).default))
        else:
            self.custom.discard((key, pid))
            self.values.pop(pid, None)

    def set_value(self, pid, text):
        self.values[pid] = text

    def value_of(self, key, pid):
        """Text shown in the entry: the typed value while customized, else the default."""
        if (key, pid) in self.custom:
            return self.values.get(pid, str(self._param(key, pid).default))
        return str(self._param(key, pid).default)

    @staticmethod
    def _param(key, pid):
        for p in patches.get_patch(key).params:
            if p.id == pid:
                return p
        raise KeyError(pid)

    # -- derived -----------------------------------------------------------
    def customized_params(self):
        """Only values the user chose to change; the rest use the defaults."""
        out = {}
        for key, pid in sorted(self.custom):
            if key in self.selected:
                out[pid] = self.values.get(pid, "")
        return out

    def evaluate(self, today=None):
        keys = [k for k in patches.PATCHES if k in self.selected]
        params = self.customized_params()
        raw = patches.check(keys, params, today) if keys else patches.check([], {}, today)
        issues = [i for i in raw if i.code != "experimental"]
        errors = [i for i in issues if i.level == "error"]
        bad = {(i.patch, i.code[len("param-"):]) for i in errors
               if i.patch and i.code.startswith("param-")}
        resync = [k for k in keys
                  if any(s.code == "resync-clock" for s in patches.get_patch(k).side_effects)]
        exp = [k for k in keys if patches.get_patch(k).experimental]
        return Evaluation(keys, issues, self.cli_line(keys, params, bool(exp)),
                          bool(keys) and not errors, bad, resync, exp)

    def cli_line(self, keys=None, params=None, experimental=None):
        keys = [k for k in patches.PATCHES if k in self.selected] if keys is None else keys
        params = self.customized_params() if params is None else params
        if experimental is None:
            experimental = any(patches.get_patch(k).experimental for k in keys)
        parts = ["python -m bmpcc_pipeline.cli build <stock.bin> <out.bin>"]
        if keys:
            parts.append("--patch " + ",".join(keys))
        for key in keys:
            for p in patches.get_patch(key).params:
                if p.id in params:
                    parts.append(f"{p.flag} {params[p.id]}")
        if experimental:
            parts.append("--allow-experimental")
        return " ".join(parts)
