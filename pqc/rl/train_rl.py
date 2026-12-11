"""Launches Halo's environmental GRPO with the PQC environment registered.

usage (on the training host, from the repository root):
    torchrun --nproc_per_node=4 pqc/rl/train_rl.py pqc/rl/pqc-rl.yaml

Importing pqc_env registers `pqc_migration` in this process; Halo sends the factory to each Ray actor, so the module must
import on every node. Everything else is the stock script. RL output goes only to `pqc-rl-*` folders and
`gptoss-20b-pqc-rl-*` repositories, never to a Run 2 or Run 3 location.
"""

import pathlib
import sys

sys.path[:0] = [str(pathlib.Path(__file__).resolve().parent)]
import pqc_env  # noqa: E402, F401 — registers the environment

from halo.entrypoints.script import with_distributed_teardown  # noqa: E402
from scripts.training.grpo.environmental import main  # noqa: E402

with_distributed_teardown(main)()
