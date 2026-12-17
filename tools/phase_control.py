"""Serialized phase acceptance for the P0/P1 assignment.

The session CLI verifies the active writer before calling change(). Only the
phase state is changed here. The caller publishes it with the updated handoff.
"""
from datetime import datetime, timezone
import re

if __package__:
    from . import graph_check, zn_checklist as ck, zn_template
    from .host import protocol
else:
    import graph_check
    import zn_checklist as ck
    import zn_template
    from host import protocol


def _version(phase_id, rows):
    # ck.check has already verified the full receipt, work, independent review,
    # revision ancestry and live facts for every accepted row.
    def item(key):
        return ck.data(rows[key]["receipt"])["items"][key]

    if phase_id == "P0":
        deployed = set()
        for key in ("P0-13", "P0-14", "P0-15"):
            receipt = item(key)
            version = protocol.version(receipt["revision"])
            ck.require(receipt["facts"]["version"] == version,
                       key + " requires its deployed commit as the work revision")
            deployed.add(version)
        rollback = item("P0-16")["facts"]
        ck.require(rollback["restored"] in deployed, "Rollback target not in deployment evidence")
        return item("P0-15")["facts"]["observed"]

    version = item("P1-14")["facts"]["observed"]
    ck.require(isinstance(version, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{2,100}", version)
               and version.lower() not in {"none", "null", "unknown", "test"}
               and not version.lower().startswith("p0-"), "Expected the live dashboard version")
    return version


def change(action: str, phase_id: str, evidence: str | None = None) -> str:
    """Finish the active phase or fail without writing. Return P1 or WAITING."""
    with ck.lock():
        ck.require(action in ("start", "done"), "Unknown phase action")
        ck.require(phase_id in ("P0", "P1"), "Only P0 and P1 authorized. Stop before P2.")
        current = ck.phase()
        ck.require(action == "done", "P0 starts active. P1 starts automatically on P0 acceptance.")
        ck.require(current == phase_id, "Only the active phase can be completed")
        ck.require(evidence, "Final acceptance report required (--evidence)")
        phases = ck.data(ck.PHASES)
        report = ck.evidence_name(evidence)
        state = ck.load()
        rows = state["rows"]
        required = [key for key in ck.catalog() if key.startswith(current + "-")]
        ck.require(required and all(rows.get(key, {}).get("s") == "ok" for key in required),
                   "Incomplete checklist for " + current)
        ck.check(state)
        version = _version(current, rows)
        digest = ck.digest(report)
        lines = ck.read(report).splitlines()
        for key, value in (("PASS", current), ("VERSION", version)):
            ck.require([s for s in lines if s.split(maxsplit=1)[:1] == [key]] == [key + " " + value],
                       "Expected a single matching " + key + " line in the final report")
        if current == "P1":
            graph_check.require_ready(ck.ROOT)
            zn_template.guard(ck.ROOT, required=True, local=True)
        else:
            zn_template.guard(ck.ROOT)  # P0 must still be free of any product UI.

        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        ck.require(ck.data(ck.PHASES) == phases and ck.load() == state and ck.digest(report) == digest,
                   "Phase or acceptance changed during verification")
        row = phases["phases"][0 if current == "P0" else 1]
        row.update(status="done", done=now, evidence=report, evidence_sha256=digest)
        if current == "P0":
            phases["phases"][1].update(status="active", started=now)
            result = "P1"
        else:
            phases["awaiting_start"] = "P2"
            result = "WAITING"
        ck.write(ck.PHASES, ck.asjson(phases))
        return result
