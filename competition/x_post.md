# X post (draft)

Goes in `finetune.post` of `submission.yaml` once it is up. Replace `<WRITEUP LINK>` with the public Space address. Post it
only after the Space and the Hugging Face repos are public.

## Main post

We post-trained gpt-oss-20b with Halo to move Python crypto code to post-quantum algorithms (ML-KEM, ML-DSA, hybrid HPKE) and leave safe code alone.

On 215 unseen modules: 12.7% passed before training, 70.2% after. Writeup, model, data: <WRITEUP LINK>

## Reply 1

How it works: scenarios with hidden behaviour tests, data written by gpt-oss-120b and kept only when the migrated code passes those tests in a sandbox, then LoRA SFT with Halo on 8 H100s. Answers that log private keys or use a fixed nonce are dropped even when the tests pass.

## Reply 2

Still weak: hybrid HPKE key transport, where the key must stay a pair. 39% at best. The untrained model with the API docs in its prompt reaches 55%. The exam has 18 scenarios, not 215 independent tests, and a rerun moves the score by about 3 points.

## Reply 3

Built for the White Circle Halo Competition (track ft-gpt-oss). Trained with Halo on Modal, data from Nebius Token Factory, baselines on OpenRouter, everything hosted on Hugging Face.
