# Sources: teammate C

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

## Reference check (B and C)
- Not done yet: `datagen/prompts/rules.txt` against FIPS 203 and FIPS 204.

## Checks run
- check_family.py: 6 of 6 modules pass; 2026-12-08, on `work` at d740ee7.
