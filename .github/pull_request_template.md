## Scope and acceptance criteria

- Authorized row or governance scope:
- What changed and why:
- Acceptance criteria:

## Evidence

- RED test (command, observed intended failure), or non-behavioral change reason:
- GREEN test (command, observed result):
- Refactor/regression and native CI result:
- Security / sensitive-data scan:
- Independent reviewer and findings (no self-approval):
- Current main SHA / lease check:

## Release boundary

- [ ] No real customer data, payment, SMS, or secret in tests or artifacts.
- [ ] No plan row accepted without its required evidence and independent approval.
- [ ] No deployment claimed without verified revision/health and rollback evidence.
- [ ] Recheck active lease and current base immediately before merge.
