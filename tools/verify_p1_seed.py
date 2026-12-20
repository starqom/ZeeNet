#!/usr/bin/env python3
"""Exercise P1-06 against an approved mirror in an isolated project."""
import argparse
import json
import tempfile
from pathlib import Path

import zn_ops
import zn_template as template


def refused(action, *args):
    try:
        action(*args)
    except template.InspectError:
        return
    raise AssertionError("expected rejection from " + action.__name__)


def verify_scanner(root, receipt):
    paths = ["web/" + rel for rel in receipt["files"]] + [".zeenet/template/base.json"]
    assert zn_ops.scan_paths(root, paths) == (248, [])
    for path, (rule, _) in zn_ops.REVIEWED_TEMPLATE.items():
        data = (root / path).read_bytes()
        assert zn_ops.reviewed_template_rule(path, data) == rule
        for candidate, payload in ((path, data + b" "), ("other/" + path, data)):
            findings = []
            zn_ops.scan_bytes(candidate, payload, findings)
            assert (candidate, rule) in findings, (path, rule)
    path = "web/README.md"
    findings = []
    zn_ops.scan_bytes(path, (root / path).read_bytes() + b"\nghp_" + b"Z" * 35, findings)
    assert (path, "github-token") in findings and (path, "personal-email") in findings


def verify(root, mirror):
    web = root / "web"
    proof = root / ".zeenet/template/base.json"
    web.mkdir()
    refused(template.seed, root, mirror)
    assert not proof.exists()
    web.rmdir()
    proof.parent.mkdir(parents=True)
    proof.write_bytes(b"existing")
    refused(template.seed, root, mirror)
    assert not web.exists() and proof.read_bytes() == b"existing"
    proof.unlink()

    initial = template.seed(root, mirror)
    assert initial == template.diff(root) and not any(initial["delta"].values())
    baseline = proof.read_bytes()
    receipt = json.loads(baseline)
    verify_scanner(root, receipt)
    assert len(receipt["files"]) == 247
    assert (web / "LICENSE").read_bytes() == template.read_blob(mirror, template.PINNED_COMMIT, "LICENSE")
    assert len([p for p in web.rglob("*") if not p.name.isascii()]) >= 2
    refused(template.seed, root, mirror)
    (web / "dist").mkdir()
    (web / "dist/index.html").write_bytes(b"build")
    assert initial == template.diff(root)
    (web / "index.html").write_bytes(b"changed")
    (web / "new.ts").write_bytes(b"new")
    (web / "README.md").unlink()
    changed = template.diff(root)
    assert changed["web_digest"] != initial["web_digest"]
    assert changed["delta"] == {"modified": ["index.html"], "added": ["new.ts"], "deleted": ["README.md"]}
    receipt["files"]["index.html"] = template.blob_hash(b"changed")
    proof.write_text(json.dumps(receipt), encoding="utf-8")
    refused(template.diff, root)
    proof.write_bytes(baseline)
    (web / "LICENSE").write_bytes(b"changed")
    refused(template.diff, root)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", required=True, type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="zeenet-seed-test-") as directory:
        verify(Path(directory), args.repo)
    print("P1-06 isolated seed verification PASS (no install or build)")
