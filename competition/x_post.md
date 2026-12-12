# X post (draft)

Goes in `finetune.post` of `submission.yaml` once it is up. Replace `<WRITEUP LINK>` with the public Space address. Post it
only after the Space and the Hugging Face repos are public.

## Main post

We post-trained Ministral 3 14B with Halo to move Python crypto code to post-quantum algorithms (ML-KEM, ML-DSA, hybrid HPKE) and leave safe code alone.

On 215 unseen modules: 3.3% passed before training, 78.6% after. Writeup, model, data: <WRITEUP LINK>

## Reply 1

How it works: scenarios with hidden behaviour tests, data written by gpt-oss-120b and kept only when the migrated code passes those tests in a sandbox, then LoRA SFT with Halo on 8 H100s.

## Reply 2

Still weak: key transport (59%) and keeping old data readable (46 of 96). Coding on HumanEval+ fell from 84.8 to 76.2. It suggests a migration; a person still has to review it.

## Reply 3

Built for the White Circle Halo Competition (track ft-mistral). Trained with Halo on Modal, data from Nebius Token Factory, hosted on Hugging Face.
