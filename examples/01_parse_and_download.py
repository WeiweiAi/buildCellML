"""Read a CellML model from a URL, look at what it contains, and keep a local copy.

Run:  uv run python examples/01_parse_and_download.py
"""

from common import MODEL_DIR, MODEL_URL

from cellml import download_model, parse_model
from cellml.viewer import format_component_tree

# --- Parse straight from a URL ----------------------------------------------
# parse_model takes a local path or an http(s) URL. It returns the model and
# an IssueLog; the model is None if parsing failed.
model, issues = parse_model(MODEL_URL)
print(issues)  # a MESSAGE: this is a CellML 1.1 model, converted in memory
print("errors?", issues.has_errors)

# In strict mode only CellML 2.0 is accepted, so this model is refused.
strict_model, strict_issues = parse_model(MODEL_URL, strict_mode=True)
print("\nstrict mode:", "parsed" if strict_model is not None else "refused")
print(strict_issues)

# --- What is in the file? ---------------------------------------------------
print("\nModel name:", model.name())
print(format_component_tree(model))

# Five of the eight components are imported from other files. Until the
# imports are resolved they are empty placeholders.
print("\nFiles this model imports:")
for href in model.importRequirements():
    print("  ", href)

for i in range(model.componentCount()):
    component = model.component(i)
    if component.isImport():
        print(
            f"  component '{component.name()}' is '{component.importReference()}'"
            f" from {component.importSource().url()}"
        )

# --- Issues are structured objects, not only text ---------------------------
for issue in issues:
    print("\nlevel:", issue.level.name, "| source:", issue.source)
    print("description:", issue.description)

# --- Keep a local copy -------------------------------------------------------
# download_model fetches the model and every file it imports (here nine more),
# keeping their folders, so the relative imports still work offline.
path = download_model(MODEL_URL, MODEL_DIR, overwrite=True)
print("\nDownloaded to:", path)
for file in sorted(MODEL_DIR.rglob("*.cellml")):
    print("  ", file.relative_to(MODEL_DIR))
