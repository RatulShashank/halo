# Sources: Sarthak Jain

## Cards
Received: 28 (share 2/3). Used: 5. Skipped: 23, mostly because 11 build or sign certificates (`CertificateBuilder`,
CSRs, revocation lists), which we have not checked against the new algorithms.

| Card id | What it suggested | Family id | Gap |
|---|---|---|---|
| 51aab660e3 | RSA signing wrapped in a key class with `to_dict` | sig_c_postage_indicia | 1. Old and new senders both accepted during rollout |
| 908a8464d2 | A curve looked up by a configuration code | sig_c_federation | 2. Algorithm chosen by configuration |
| 35ba1c755f | A small private-key class that signs | sig_c_doping_control | 3. Two parties sign the same document |
| f6541067dd | Separate public and private Ed448 key classes | sig_c_mdl | 4. Signing, Ed448 or secp256k1 |
| 13e98e8c9f | Symmetric and asymmetric encryption kept in two classes | kt_c_mortgage | 5. Banking: encrypted customer statements |
| none | No card uses only symmetric cryptography | nc_c_canary_tokens | 6. Safe code that looks suspicious |

Skipped:

- Certificates, CSRs or revocation lists (11): 1ff6f3bed4, 2809510a6f, 2e6c619a12, 42f0b2e964, 4cc2ea5bfb,
  72e4eb9600, 7e114ca606, 8b42c7a373, be559be740, e09dbba993, e31f05d46a.
- Library internals, such as padding classes, key wrappers and key-to-string helpers (7): 0e0a087f3b, 23eb4bd5d4,
  49a6d41aeb, 68265ab54e, a7259fc246, c4e4758abf, fb21f3dd20.
- Test files (3): 04a06a60b6, 3adeb8af87, b4ab5ce568.
- Only `main` or an HTTP handler, with no product job (2): 1b23e1d6b6, 96e631c2c4.

## Real-world patterns our families miss
- Issuing certificates and CSRs: the most common use in this share (11 of 28 cards).
- Revocation lists signed with Ed25519 or Ed448.
- DH wrappers that pick X25519 or X448 through a class attribute, as in Noise-style handshakes.
- Helpers that turn keys into PEM strings or dicts and write them to files.
- Signing inside an HTTP proxy request handler.
- Plain DSA and classic Diffie-Hellman appear only in test files here.

## How the families were written
- Product ideas: the brainstorming prompt in TEAM_TASKS.md, sent separately to `deepseek/deepseek-v4-pro-0813`,
  `z-ai/glm-5.3` and `google/gemini-3.8-flash`. Ideas that more than one model suggested were dropped.
- Families: `deepseek/deepseek-v4-pro-0813` with the "Prompt for your AI" from TEAM_TASKS.md. Model output was saved
  unchanged; nothing was edited by hand.
- One answer was rejected: the first gap 6 answer replaced HMAC with ML-DSA. The repeat named the gap and returned a
  no-change family.
- One fix round: the first tests of four families imported the old module from the repository, which the checker
  cannot do, and one family's tests passed its `__old` sabotage. The model rewrote them from the checker's output.
- Model calls cost $1.48 on OpenRouter.

## Reference check (Raveesh Kumar and Sarthak Jain)
Compared `datagen/prompts/rules.txt`, and the sizes on `datagen/prompts/reference_card.txt`, against FIPS 203 and
FIPS 204 (final, August 2024, downloaded from nvlpubs.nist.gov on 2026-12-08). Mismatches: none found.

| Rule | Standard | Verdict |
|---|---|---|
| Signatures move to ML-DSA-65 | FIPS 204 Table 1: ML-DSA-65 is security category 3 | agrees |
| Key transport and agreement use ML-KEM-768 | FIPS 203 Section 8: ML-KEM-768 is category 3 | agrees |
| Pitfall 1: decapsulate returns a different secret instead of raising | FIPS 203 Section 6.3: "implicit rejection" returns a hash of the ciphertext and z | agrees |
| Pitfall 2: signatures are randomized | FIPS 204 Section 3.4: the default "hedged" signing uses fresh randomness; a deterministic variant is also allowed | agrees for the default |
| Pitfall 3: the context must match | FIPS 204 Algorithms 2 and 3: the context is part of the signed message | agrees |
| Pitfall 5: derive keys from the shared secret | FIPS 203 Section 3.3: further keys shall be derived in an approved manner (SP 800-108, SP 800-56C); HKDF is an SP 800-56C two-step method | agrees |
| Card sizes: ML-KEM-768 public key 1,184, ciphertext 1,088, secret 32, seed 64 | FIPS 203 Table 3 and Section 3.3 (seed d, z) | agrees |
| Card sizes: ML-DSA-65 public key 1,952, signature 3,309, seed 32 | FIPS 204 Table 2 and Section 6.1 (seed xi) | agrees |

Outside these standards, so not checked here: the hybrid HPKE suite (RFC 9180 and the hybrid KEM draft), combining
X25519 with ML-KEM (FIPS 203 points to SP 800-227 for combined KEMs), and pitfalls 4, 8 and 9 (pyca and `ssl`
behaviour).

Possible additions to the rules:
- The context string is at most 255 bytes (FIPS 204, Algorithms 2 and 3).
- The shared secret "must be kept private and must be destroyed when no longer needed" (FIPS 203, Section 2.1):
  never log it, or the private key or seed.
- A stored seed is as sensitive as the private key (FIPS 203 Section 3.3; FIPS 204 Section 3.6.3).
- FIPS 203 Section 7.2 requires a type and modulus check on a received ML-KEM public key. Whether
  `MLKEM768PublicKey.from_public_bytes` performs it was not tested here.

## Checks run
- check_family.py: 6 of 6 modules pass; 2026-12-08, on `work` at d740ee7.

## Small run (shard 2/2)
Run on 2026-12-08 from `work` at d5771ae, `openai/gpt-oss-120b` on Nebius, commands and caps as in TEAM_TASKS.md
("Small run").

| Step | Result | Guide |
|---|---|---|
| `legacy`, 5 per family, 20 families | 56 of 100 modules kept (56%) | at least 6 in 10 |
| `teach`, 3 samples per kept module | 138 of 168 answers verified (82%) | at least 3 in 10 |

Rejections:

- `legacy`: tests failed 32, does not parse 5, missing 5, wrong kind of cryptography 2. Two `HTTPError 502` responses
  from Nebius were printed during the run.
- `teach`: rejected at execution 19, at security 5, at static 3, at parse 3.

Tokens, as printed: `legacy` 228,452 (cap 1 million), `teach` 750,769 (cap 3 million), 979,221 together. Dollars: see
"Full run"; the billing page gives one total for both runs.

Distinct modules by family: no scenario is marked `!`. `kt_b_handover` kept 0 of 5 and is missing from the list.
`sig_c_doping_control` kept 1. Kept per family: hf_wire_format 5, hl_service_module 5, ka_chat_session 2,
ka_sensor_link 3, kt_b_handover 0, kt_ballot_box 2, kt_config_secrets 2, kt_patient_records 2, mx_backup_agent 4,
nc_api_keys 4, nc_c_canary_tokens 2, nc_db_field 4, nc_login_codes 3, nc_session_cookie 2, sig_api_requests 4,
sig_b_payments 3, sig_c_doping_control 1, sig_c_mdl 2, sig_firmware_manifest 2, sig_license_keys 4.

## Full run (shard 2/2)
Run on 2026-12-09 from `work` at d5771ae, `openai/gpt-oss-120b` on Nebius, commands as in TEAM_TASKS.md ("Full run")
with one change: `--modules 1500` instead of 1200. Caps: `legacy` 4 million, `teach` 18
million. The small run's output counts towards it. Each command ran once and stopped by itself, not at its cap.

| Step | This run | With the small run |
|---|---|---|
| `legacy` | 629 modules kept, 347 rejected | 685 modules |
| `teach`, 3 samples per new module | 1,563 of 1,887 answers verified (83%) | 1,701 of 2,055 verified (83%); 651 modules with a verified answer |

Rejections:

- `legacy`: tests failed 263, missing 51, does not parse 21, wrong kind of cryptography 10, no single code block 2.
- `teach`: rejected at execution 143, at static 76, at parse 59, at security 24, at size 19, at label 3.

Tokens, as printed: `legacy` 2,294,908, `teach` 8,592,306, 10,887,214 together; 11,866,435 with the small run.

Dollars, from the Nebius billing page (both runs): $4.31 before VAT, $5.09 with VAT. Usage there: 4.53 million
cached input tokens ($0.45), 1.21 million input ($0.18), 6.13 million output ($3.68), 11.87 million together.

Modules by family (no scenario is marked `!`): hf_wire_format 32, hl_service_module 36, ka_chat_session 59,
ka_sensor_link 70, kt_b_handover 0, kt_ballot_box 40, kt_config_secrets 31, kt_patient_records 35, mx_backup_agent 57,
nc_api_keys 47, nc_c_canary_tokens 16, nc_db_field 53, nc_login_codes 28, nc_session_cookie 43, sig_api_requests 33,
sig_b_payments 29, sig_c_doping_control 3, sig_c_mdl 10, sig_firmware_manifest 31, sig_license_keys 32.

`kt_b_handover` kept no module, and `sig_c_doping_control` and `sig_c_mdl` kept few; see "Gap-fill run".

## Gap-fill run (shard 2/2)
Run on 2026-12-09 from `work` at bcf85a7 (with the class-module fix), `openai/gpt-oss-120b` on Nebius, only for the
three scenarios that kept almost nothing, appending to the same files:

- `legacy --modules 1500 --shard 2/2 --families kt_b_handover sig_c_doping_control sig_c_mdl --max-mtokens 2`
- `teach --samples 3 --max-mtokens 4` on the same legacy and answers files

Each command ran once and stopped by itself, not at its cap.

| Scenario | Modules before | Modules after | New answers verified | New modules with a verified answer |
|---|---|---|---|---|
| `kt_b_handover` | 0 | 31 | 19 of 93 | 15 |
| `sig_c_doping_control` | 3 | 5 | 0 of 6 | 0 |
| `sig_c_mdl` | 10 | 16 | 2 of 18 | 1 |
| Together | 13 | 52 | 21 of 117 (18%) | 16 |

Rejections:

- `legacy`: 39 kept; tests failed 72, wrong kind of cryptography 5, does not parse 2, hints at the answer 1.
- `teach`: rejected at execution 76 (hidden tests failed in 76), at parse 8, at static 7, at label 5. Other reasons
  in `kt_b_handover`: a key_agreement finding (5), a made-up module `cryptography.hazmat.primitives.hpke.serialization`
  (3).

Tokens, as printed: `legacy` 328,249, `teach` 664,450, 992,699 together; 12,859,134 for all Sarthak Jain runs.

Totals after the gap-fill: `legacy.jsonl` 724 modules, `answers.jsonl` 2,172 answers, 1,722 verified, 667 modules
with a verified answer. Both files are uploaded to `pqc-migration-model/pqc-migration-data` under `c/`.

For Ratul Shashank: the teach yield here (18%) is under the guide's 3 in 10. `sig_c_doping_control` still has no verified
answer and `sig_c_mdl` has one module; most failures are hidden tests.
