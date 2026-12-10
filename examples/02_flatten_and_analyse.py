"""Resolve imports, flatten, fix a CellML 1.x leftover, and analyse the model.

Run:  uv run python examples/02_flatten_and_analyse.py
"""

from collections import Counter

from common import OUTPUT_DIR, local_model_path

from cellml import (
    analyse_model,
    analyse_model_full,
    analyser_variables,
    base_dir_of,
    flatten_model,
    get_mtype,
    parse_model,
    validate_model,
    write_cellml,
)

path = local_model_path()
base_dir = base_dir_of(path)  # the folder that imports are relative to
model, _ = parse_model(path)

# --- Strict mode: imported files must be CellML 2.0 --------------------------
# Every pipeline step returns (result, IssueLog). The result is None when the
# step failed; only errors make a step fail.
flat_model, issues = flatten_model(model, base_dir)  # strict_mode=True
print("strict flatten:", "ok" if flat_model is not None else "failed")
print(issues.errors[0].description, "\n")  # the imported files are CellML 1.1

# --- Lenient mode: accept CellML 1.x imports ---------------------------------
model, _ = parse_model(path)
flat_model, issues = flatten_model(model, base_dir, strict_mode=False)
print("lenient flatten:", "ok" if flat_model is not None else "failed")
for issue in issues.warnings:  # one ID was repeated by the imports and renamed
    print(issue)
print("components at the top level:", flat_model.componentCount())
print("still has imports?", flat_model.hasImports())
print("valid?", validate_model(flat_model)[0], "\n")

# --- Analyse: this model needs one fix ---------------------------------------
analyser_model, issues = analyse_model(flat_model)
print("analysed?", analyser_model is not None)
for description in sorted({issue.description for issue in issues.errors}):
    print("  error:", description)

# CellML 1.x allowed an initial value on the variable of integration; CellML
# 2.0 (and so libcellml) does not. Remove it from the flattened model.
time = flat_model.component("time_s", True).variable("time")
print(f"\n'time' has initial value {time.initialValue()!r}; removing it")
time.removeInitialValue()

analyser_model, issues = analyse_model(flat_model)
print("analysed?", analyser_model is not None)
print("model type:", get_mtype(analyser_model))  # ode
print("warnings:", len(issues.warnings), "(units that libcellml cannot prove equivalent)")

# --- What did the analyser find? ---------------------------------------------
variables = analyser_variables(analyser_model)
print("\nVariables by kind:")
for kind, count in Counter(v.typeAsString(v.type()) for v in variables).items():
    print(f"  {kind:<24}{count}")

print("\nStates:")
for state in analyser_model.states():
    variable = state.variable()
    # Here the initial value is the name of another variable, not a number.
    initial = state.initialisingVariable().initialValue()
    print(f"  {variable.parent().name()}.{variable.name()} [{variable.units().name()}], starts at {initial}")

# --- Save the fixed, import-free CellML 2.0 model ----------------------------
flat_path = write_cellml(flat_model, OUTPUT_DIR / "Vm_stim_experiment_flat.cellml", overwrite=True)
print("\nFlattened CellML 2.0 model written to:", flat_path)

# From here on the saved file needs no fixing and no imports: one call
# resolves, validates, flattens and analyses it.
saved_model, _ = parse_model(flat_path, strict_mode=True)
analyser_model, issues = analyse_model_full(saved_model, base_dir_of(flat_path))
print("saved model analyses as:", get_mtype(analyser_model))
