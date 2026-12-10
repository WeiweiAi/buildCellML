"""Reproduce a crash in libcellml 0.7.2 when flattening nested imports.

Run:  uv run python examples/libcellml_flatten_crash.py

This script is EXPECTED TO CRASH: Python stops with a segmentation fault
(exit code 139 in Git Bash, -1073741819 in PowerShell) and no traceback.

It uses libcellml directly, the way cellml.flatten_model did before it had a
workaround. The model imports the component 'EC_uSMC' from a file that has
imports of its own; asking libcellml to flatten that in one go crashes.

cellml.flatten_model avoids this by reading each imported file itself and
flattening it on its own first, so libcellml only flattens one level of
imports at a time. See 02_flatten_and_analyse.py for the working version.
"""

import os

import libcellml
from common import local_model_path
from libcellml import Importer, Parser

path = local_model_path()
print("libcellml", libcellml.versionString())
print("model:", path)

model = Parser(False).parseModel(path.read_text(encoding="utf-8"))  # False: accept CellML 1.x
importer = Importer(False)
importer.resolveImports(model, str(path.parent) + os.sep)
print("unresolved imports?", model.hasUnresolvedImports(), flush=True)  # False: all found

print("calling Importer.flattenModel ...", flush=True)
flat_model = importer.flattenModel(model)  # libcellml 0.7.2 crashes here

# Only reached if a later libcellml version has fixed the crash.
print("no crash: flattened =", flat_model is not None)
