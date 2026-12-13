# X post (draft)

Goes in `finetune.post` of `submission.yaml` once it is up. Send the post's address to the team lead. The writeup link is filled in. Post it
only after the Space and the Hugging Face repos are public.

## Main post

We post-trained gpt-oss-20b with Halo to move Python crypto code to post-quantum algorithms (ML-KEM, ML-DSA, hybrid HPKE) and leave safe code alone.

On 215 unseen modules: 12.7% passed before training, 73.0% after. Writeup, model, data: https://huggingface.co/spaces/pqc-migration-model/pqc-gptoss-writeup

## Reply 1

How it works: scenarios with hidden behaviour tests, data written by gpt-oss-120b and kept only when the migrated code passes those tests in a sandbox, then LoRA SFT with Halo on 8 H100s. Answers that log private keys or use a fixed nonce are dropped even when the tests pass.

## Reply 2

Still weak: key transport, where a hybrid key must stay a pair (41%). General ability fell: IFEval 74.3 to 40.9. The untrained model with the API docs in its prompt reaches 56% on the whole exam. 215 modules from 18 scenarios are not 215 independent tests.

## Reply 3

Built for the White Circle Halo Competition (track ft-gpt-oss). Trained with Halo on Modal, data from Nebius Token Factory, baselines on OpenRouter, everything hosted on Hugging Face.
