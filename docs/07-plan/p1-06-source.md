# P1-06 source transfer

On 2026-12-20 the reviewed seed action used the local approved Git mirror at 0217f8cb73af66f3cbf4141d5e0d00e1c5c30434. All 247 blobs were verified before transfer into an empty web directory. The [MIT license](../../web/LICENSE) retains the original author attribution. The [baseline](../../.zeenet/template/base.json) records the source commit object and each blob ID. No parallel application was created.

The independent reviewer checked the source before dependency changes. The seed and a second diff both returned this result.

```json
{"commit":"0217f8cb73af66f3cbf4141d5e0d00e1c5c30434","delta":{"added":[],"deleted":[],"modified":[]},"web_digest":"fd010c30082d9c3a631d95a337bd68d78e93734222431caaaa7f87c3d24c779e"}
```

Baseline SHA-256 c79f18dd622b8ed60043583694e26261ff6d0b45d9d1723ef8c678df65a313cc. The isolated test rejects overwrites, content tampering and moving reviewed files to other paths. On Windows the baseline uses enforced LF. Source transfer passed independently. Dependency, execution and UI acceptance remain separate.
