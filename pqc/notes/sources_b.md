# Sources: teammate B

## Cards
Received: 0. Used: 0. Skipped: 0. `seeds.py` has not been run (needs Modal login), so every product idea below is my own, from a coding agent (Claude Sonnet 5.5), not from a real-code card.

| Card id | What it suggested | Family id | Gap |
|---|---|---|---|
| none | own idea: appliance warranty cards | sig_b_warranty | 1 |
| none | own idea: shift-handover notes, a class holding the keys | kt_b_handover | 2 |
| none | own idea: on-call runbook to a whole team | kt_b_runbook | 3 |
| none | own idea: treasury-approved payment instructions | sig_b_payments | 5 |
| none | own idea: parcel-locker tokens and receipts | nc_b_locker | 6 |

Gap 4 (classic Diffie-Hellman) is not written yet: it needs a fixed DH group embedded in the module.

## Real-world patterns our families miss
- Not assessed: no cards were read.

## Reference check (B)
- Not done yet (reference card against the pyca docs).

## Checks run
- check_family.py on pqc/extra/b: 5 of 5 modules pass; 2026-12-08.
- On Windows the checker's `-c nul` pytest flag fails here (a stray folder `C:\DeLoker ` on the drive). The checker was not edited; the run used a wrapper that points that flag at an empty file. Other Windows users may hit the same failure.
- One test case in kt_b_handover was wrong on the old module (a PEM address missing only its last newline still loads) and was replaced before the pass above.
- Not covered by the tests: key serialisation beyond the address bytes, concurrency, very large messages, and old-key handling in families without legacy_data.
