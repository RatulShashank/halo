"""Writes api_names.json: every public name per cryptography module in the pinned version.

The static checker reads this file, so it gives the same verdict where cryptography
is old or missing.
"""

import importlib
import json
import pathlib
import pkgutil

import cryptography

names = {}
modules = ["cryptography"] + [
    m.name
    for m in pkgutil.walk_packages(cryptography.__path__, "cryptography.")
    if ".bindings" not in m.name
]
for module in modules:
    loaded = importlib.import_module(module)
    names[module] = {n for n in dir(loaded) if not n.startswith("_")}
for module in modules:  # submodules count as names of their parent
    parent, _, child = module.rpartition(".")
    if parent in names:
        names[parent].add(child)

out = pathlib.Path(__file__).with_name("api_names.json")
data = {"version": cryptography.__version__, "modules": {m: sorted(n) for m, n in sorted(names.items())}}
out.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
print(f"{len(names)} modules from cryptography {cryptography.__version__}")
