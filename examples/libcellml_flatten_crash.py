"""Reproduce a crash in libcellml 0.7.2 when flattening nested imports.

Run:  uv run python examples/libcellml_flatten_crash.py

The model imports the component 'EC_uSMC' from a file that has imports of its
own. Asking libcellml to flatten that in one go makes it read invalid memory,
which kills the Python process on the spot: no exception, no traceback.

A process that dies that way prints nothing itself, and PowerShell does not
report it either. So this script runs the libcellml calls in a separate
Python process, with Python's fault handler switched on, and then reports
what happened to it. Expect to see:

    Windows fatal exception: access violation      (or "Segmentation fault")
    ... File "...libcellml/importer.py", line ... in flattenModel
    RESULT: libcellml crashed while flattening ...

cellml.flatten_model avoids the crash by reading each imported file itself
and flattening it on its own first, so libcellml only flattens one level of
imports at a time. See 02_flatten_and_analyse.py for the working version.
"""

import subprocess
import sys

from common import local_model_path

# The reproduction itself: libcellml only, nothing from this package. This is
# what cellml.flatten_model did before it had the workaround.
REPRODUCTION = """
import os, sys
import libcellml
from libcellml import Importer, Parser

path = sys.argv[1]
print("libcellml", libcellml.versionString())

with open(path, encoding="utf-8") as file:
    model = Parser(False).parseModel(file.read())  # False: accept CellML 1.x
importer = Importer(False)
importer.resolveImports(model, os.path.dirname(path) + os.sep)
print("unresolved imports?", model.hasUnresolvedImports())  # False: all found

print("calling Importer.flattenModel ...", flush=True)
flat_model = importer.flattenModel(model)  # libcellml 0.7.2 crashes here
print("flattened:", flat_model is not None)
"""

path = local_model_path()
print("model:", path, "\n", flush=True)  # flush: keep this above the child's output

child = subprocess.run(
    [sys.executable, "-X", "faulthandler", "-c", REPRODUCTION, str(path)], check=False
)

print()
if child.returncode == 0:
    print("RESULT: no crash. This libcellml version flattens the model.")
else:
    code = child.returncode
    shown = f"0x{code:08X}" if code > 0xFFFF else str(code)
    print(f"RESULT: libcellml crashed while flattening (exit code {shown}).")
    print("        0xC0000005 on Windows (PowerShell shows it as -1073741819) and")
    print("        -11 on Linux/macOS both mean the process read memory it should")
    print("        not have: an access violation, or segmentation fault.")
