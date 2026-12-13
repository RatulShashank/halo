# Sources: Raveesh Kumar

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

## Reference check (Raveesh Kumar)
- Not done yet (reference card against the pyca docs).

## Checks run
- check_family.py on pqc/extra/b: 5 of 5 modules pass; 2026-12-08.
- On Windows the checker's `-c nul` pytest flag fails here (a stray folder `C:\DeLoker ` on the drive). The checker was not edited; the run used a wrapper that points that flag at an empty file. Other Windows users may hit the same failure.
- One test case in kt_b_handover was wrong on the old module (a PEM address missing only its last newline still loads) and was replaced before the pass above.
- Not covered by the tests: key serialisation beyond the address bytes, concurrency, very large messages, and old-key handling in families without legacy_data.

## Small run (shard 1/2, role b)
Run on `work` at commit d5771ae9, model `openai/gpt-oss-120b` on Nebius, 2026-12-09. Nebius prints tokens, not dollars; the billing page has not been checked.

`legacy` (`--per-family 5 --max-mtokens 1`): 105 modules asked for, 74 kept (70%), 30 rejected for failed tests, 1 did not parse. 261,918 tokens. No scenario is marked `!`. The per-family list shows 19 of the 21 families in shard 1/2. The two missing are sig_b_warranty and sig_c_postage_indicia: every attempt failed its tests. (kt_b_handover and sig_b_payments are in shard 2/2, which Sarthak Jain runs; an earlier version of this note wrongly listed them as missing.) A rerun of sig_b_warranty alone, 5 asked, kept 2 (13,961 tokens), so the family is hard but works; the 0 in the small run is partly luck. Lowest counts listed: hd_old_data 1/1 and sig_c_federation 1/1.

`teach` (`--samples 3 --max-mtokens 3`): 222 answers asked for (74 modules x 3), 160 verified (72%). Rejected 62: 31 at execution, 21 at static, 6 at parse, 2 at label, 2 at size. 1,085,505 tokens.

Total tokens: 1,347,423. Not done: Hugging Face upload (no token yet), `mix_ultrachat.py`, the full run.

## Full run (shard 1/2, role b)
Started on `work` at 74a9f068 (the pull to bcf85a77 during the run changed only guide.html). Same model, `openai/gpt-oss-120b` on Nebius, `--modules 1500`, caps 4 and 18 million tokens. Neither cap was reached.

`legacy`: 824 modules kept in all (74 from the small run, 750 new) across 21 families; none marked `!`. This run's rejections: 254 tests failed, 36 did not parse, 12 wrong kind of cryptography, 4 hinted at the answer, 2 missing names, 2 without a single code block. 2,687,425 tokens.

`teach`: 2,472 answers in all (222 from the small run, 2,250 new): 1,756 verified, 716 rejected (384 at execution, 162 at static, 99 at parse, 35 at label, 22 at size, 14 at security). Of the new 2,250: 1,596 verified. The small run's answers were checked before Ratul Shashank's added safety filters. 11,059,355 tokens.

Tokens: 15,094,203 in all (small run 1,347,423 + legacy 2,687,425 + teach 11,059,355). Dollars from the Nebius billing page: not yet checked.

Uploaded to the private dataset `pqc-migration-model/pqc-migration-data`: `b/legacy.jsonl` (824 rows), `b/answers.jsonl` (2,472 rows) and `general.jsonl` (450 rows from `mix_ultrachat.py`).

kt_b_handover and sig_b_payments run in shard 2/2 (Sarthak Jain). The class fix in `work` (74a9f068) lets kt_b_handover generate; it was not part of this shard.
