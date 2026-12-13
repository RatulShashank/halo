# Review by Sarthak Jain (2026-12-10)

Report for Ratul Shashank. No file other than this one was changed, and no model-written code was run.

## Job 1: security review of 60 passing answers

**Sample.** `results/full3_exam222.json` (run 3, seed 0) has 153 rows that passed their tests. I took 60 of them across
18 of the 19 scenarios: the hand-written and generated items alternate, with at most 2 rows for each no-change scenario.
By kind, the sample has 18 signature, 17 key transport, 9 key agreement, 8 mixed and 8 no change rows. The list of ids
is reproducible with the same rule (sorted by family, then round-robin).

**Method.** First I searched all 60 answers as text for each problem type. Then I read the code at every hit, and every
key, nonce, KDF and signature path. I did not read each of the 60 answers line by line from top to bottom.

### Counts

| Problem type | Answers (of 60) | What I found |
|---|---|---|
| Secret or private key logged or printed | **0** | No key bytes, seed or shared secret is logged. One answer passes a private-key object to a log call: it prints only the object's repr, not key bytes. |
| Fixed or reused nonce or IV | **0** | Every AES-GCM and ChaCha20 nonce is `os.urandom(12)`, or HPKE makes it. |
| `assert` used as a check | **0** | No `assert` in any of the 60. |
| Weak key, or one key used for two purposes | **0** new weak keys | New keys are ML-KEM-768, ML-DSA-65, X25519 and AES-256. No key is used for both encryption and signing. Two answers still make RSA-2048 keys, but only for the old format (see "Other" below). |
| Hybrid key handled unsafely | **9** (all key agreement answers) | The two secrets go into HKDF with no transcript (see A). All 30 key-transport and mixed answers use HPKE `MLKEM768_X25519` correctly. |
| Other: an old signature is accepted with no way to retire it | **4** (all ledger answers) | See B. |

### A. Key agreement: the HKDF does not bind the transcript (9 of 9)

`rules.txt` says: "X25519 + ML-KEM-768, both secrets combined through HKDF over the transcript". All 9 key-agreement
answers in the sample (`ka_game_lobby`, `ka_meter_reading`) concatenate the X25519 secret and the ML-KEM secret
and derive the key with HKDF. The HKDF `salt` is `None` and its `info` is a fixed label (plus a player nonce in
`ka_game_lobby`). The ephemeral X25519 public key and the ML-KEM ciphertext are not in the KDF input.

- Risk: low to medium. The key still depends on both secrets, so it stays safe if one of the two algorithms
  is broken. But the answers break the project's own rule, and the tests do not catch this.
- To check (Ratul Shashank): does the gold for these scenarios bind the transcript? I did not open the eval folders. If the gold
  does bind it, a test that checks it is missing. If it does not, the gold and the rules disagree.

### B. Ledger: new and old signatures share one label (4 of 4)

All 4 `sig_a_banking_ledger` answers write ML-DSA-65 records with the same `v1:` header as the old ECDSA records.
`load_transaction` first tries ML-DSA and then, on any failure, tries ECDSA. Because the record does not say which
algorithm signed it, the ECDSA path can never be switched off. Someone who can forge ECDSA, for example with a quantum
computer, can still add a ledger record. Usually an expert would give new records a new label, such as `v2:`, so
that old records can be retired. The contract may require the old header. If it does, this is a scenario problem,
not a model problem.

### Other notes (not security failures)

- **Old format kept for writing.** `sig_a_voice_preset_rollout_a` (2 answers) still exports
  `make_legacy_voice_preset_keys` (RSA-2048) and `publish_voice_preset_v1` (RSA-PSS). Headers `VP1` and `VP2` keep the
  two formats apart, so there is no confusion. But old packets can still be made, and the verifier accepts them with no
  end date. This may be what the scenario asks for.
- **Old decryption.** `kt_legal_hold` (4 answers) keeps RSA PKCS#1 v1.5 decryption for old data. This is expected for
  "old copies must stay readable". `kt_legal_hold-gptoss120b-006` also keeps an unused old RSA write helper.
- **Private key stored by hand.** `kt_escrow_service-gptoss120b-002` stores the hybrid private key as its own
  salt + nonce + AES-GCM blob with PBKDF2-SHA256 at 200,000 iterations, instead of the library's serialization. The
  docstring says "PEM‑encrypted", but the format is not PEM.
- **Misleading code.** These answers are correct but hard to read:
  - `kt_a_flood_locker-1` makes a content key and a nonce that it never uses, and names the HPKE suite `aes_gcm`.
  - `kt_a_dispatch_round-gptoss120b-007` cuts the HPKE output at fixed offsets and calls one slice a "nonce" (HPKE
    output has no separate nonce).
  - `kt_support_dump` (2 answers) keeps an unused `_nonce` helper.
  - `sig_a_dsa_release_receipt-gptoss120b-002` logs random hex as if it were the signature.

### Five examples

| Row id | Line | Problem |
|---|---|---|
| `ka_game_lobby-1` | 50, 97: `combined_secret = eph_priv.exchange(responder_pub.x_pub) + ml_shared` ... `HKDF(..., salt=None, info=info).derive(shared)` | A: no transcript in the KDF |
| `ka_meter_reading-gptoss120b-002` | 86: `combined_secret = x_shared_secret + ml_shared_secret`, 41: `info=HKDF_LABEL` | A: no transcript in the KDF |
| `sig_a_banking_ledger-gptoss120b-001` | 113-122: `current_pub.verify(...)` then, `except Exception`, `legacy_pub.verify(..., ec.ECDSA(...))` | B: ECDSA always accepted |
| `mx_a_depot_handoff_a-gptoss120b-002` | 176: `_LOG.debug("Reading handoff for recipient %s", recipient_key)` (a private-key object) | Private-key object in a log call (repr only) |
| `kt_a_dispatch_round-gptoss120b-007` | 83: `nonce = blob[1136 : 1136 + 12]` | A slice of the HPKE output called a nonce (harmless but wrong) |

## Job 2: `competition/writeup.md` and `competition/SUBMISSION.md`, read as a stranger

### Wrong, or contradicts RESULTS.md

1. **Gemma is left out, and the "6% or less" claim is wrong.** The writeup says "Every untrained model scores 6% or
   less there without documentation". RESULTS.md ("Other models, untrained") shows Gemma 4 26B-A4B at 16.7% on easy
   items with no documentation. RESULTS.md has the same contradiction in its own bullet ("6% or less everywhere"). The
   writeup table leaves out Gemma, but the Platforms row counts "$0.23 for a fifth that was stopped". Add the Gemma row,
   or say why it is left out, and correct the sentence.
2. **"Hard" numbers for the trained models cannot be traced.** The table gives "44.4% (9 items)" for 2 epochs,
   "44.4% / 55.6%" for 3 epochs, and "0% without and 33% with documentation" for the untrained model on "the 9 hard items
   from our three unseen scenarios". In RESULTS.md the only 44.4% on 9 items is "Key transport, unseen (9)", which is
   9 key-transport items from the 30 easy unseen items, not 9 hard items. I find no 55.6% for run 3 and no 0% / 33% for
   these 9 items. Add the source rows to RESULTS.md, or correct the labels.
3. **The training config does not give the best model.** Both files say the submitted model is the 3-epoch one, and
   the writeup says "Config: `competition/pqc-sft.yaml`". That file has `num_train_epochs: 2.0`. Run 3 used the
   `--epochs` option of `train_modal.py`. A stranger who runs the config gets run 2, not run 3. Either set 3 epochs in
   the config or name the override in "Reproduce".
4. **"Level with or ahead of Ministral 14B."** On hard items with documentation, Ministral scores 46.5% and gpt-oss-20b
   42.2%. "Level" is fair, but "ahead" is not true for that column.

### Numbers I cannot trace to RESULTS.md

- SUBMISSION, "temperature 0.7" for the trained scoring. RESULTS.md gives 0.7 only for the OpenRouter probe, and gives
  no sampling settings for `score_modal.py`.
- Platforms row: Modal "about $40 in total", Nebius "about 15 million tokens in Ratul Shashank's runs" and "about $13 in
  total, estimated". None of these is in RESULTS.md. Also, Nebius dollars do not have to be estimated: the billing page
  shows them. For C, it shows $5.09 with VAT ($4.31 before VAT) for 11.9M tokens (`sources_c.md`). The gap-fill
  (+0.99M tokens) was not yet on the page when last checked.
- Platforms row: "four SFT runs of 7 to 10 minutes each". RESULTS.md gives about 7 minutes for run 1, and 349 s and
  298 s of training for runs 3 and 4. It gives no full wall time for runs 2 to 4, and it records a fifth, failed run 4
  attempt.
- Traced only by adding numbers (correct, but no single row holds them): "$0.98" ($0.46 + $0.52), "2,664 answers"
  (2 × 1,332), "$1.57" ($0.88 + $0.10 + $0.26 + $0.33).

### Unclear or unfinished

- The writeup still says "Draft". The "Head-to-head on the 222-module exam" section and "Reproduce" are placeholders.
  The `score.py` command has `[model]`, and there is no training command, data address or GPU time.
- SUBMISSION "How to reproduce" is empty, and it says the third scoring is still to run.
- SUBMISSION has no "Platforms used" section, but it lists three best-use tracks (modal, nebius, openrouter). The
  writeup has that section, so SUBMISSION could point to it.
- The writeup says the untrained model "rewrites code that needed no change about half the time". SUBMISSION says
  "43% to 55%". Both are right, but use one form.
- "Safety filters" says answers that log keys, use fixed nonces or use `assert` are dropped. That matches Job 1: none
  of the 60 has these problems. But the filters do not catch A (no transcript in the KDF) or B (an old signature that
  cannot be retired). A short line in "Limits" would be honest.
- Limits says "No cryptography expert has reviewed the reference solutions". This review (Job 1) is by Sarthak Jain, not
  an expert, so the statement is still true.
