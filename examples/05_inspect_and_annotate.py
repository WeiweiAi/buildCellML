"""Look inside a model as text, and work with element IDs.

Run:  uv run python examples/05_inspect_and_annotate.py
"""

from common import OUTPUT_DIR, load_analysed_model

from cellml import write_cellml
from cellml.annotator import (
    assign_all_ids,
    get_annotator,
    get_element_by_id,
    get_variable_by_id,
)
from cellml.viewer import format_component_tree, group_variables, list_equivalent_variables

flat_model, _ = load_analysed_model()

# --- Component hierarchy --------------------------------------------------------
# After flattening, the imported components are real: the tree is much deeper
# than the one printed in example 01.
tree = format_component_tree(flat_model)
print("\n".join(tree.splitlines()[:15]))
print(f"  ... ({len(tree.splitlines())} lines in total)\n")

# --- Connected variables ---------------------------------------------------------
# Variables joined by connections are "equivalent": the same quantity seen
# from different components. A record is [name, component, units, initial value].
calcium = flat_model.component("Cai", True).variable("Cai")
print("Cai.Cai is the same quantity as:")
for name, component, units, initial_value in list_equivalent_variables(calcium)[1:]:
    print(f"  {component}.{name} [{units}]")

groups = group_variables(flat_model)
print(f"\n{sum(len(g) for g in groups)} variables form {len(groups)} groups of connected variables")
largest = max(groups, key=len)
print(f"largest group ({len(largest)} variables):", ", ".join(f"{r[1]}.{r[0]}" for r in largest[:6]), "...")
alone = [g[0] for g in groups if len(g) == 1]
print(f"{len(alone)} variables are not connected to anything, e.g. {alone[0][1]}.{alone[0][0]}\n")

# --- IDs ---------------------------------------------------------------------------
# IDs are what annotations (RDF) point at. get_annotator makes duplicated IDs
# unique; assign_all_ids gives an ID to everything that has none.
annotator = get_annotator(flat_model)
print("Cai.Cai id before:", repr(calcium.id()))
assign_all_ids(annotator)
print("Cai.Cai id after: ", repr(calcium.id()))

kind, element = get_element_by_id(annotator, calcium.id())
print("looked up by id ->", kind, element.name())
print("as a variable   ->", get_variable_by_id(annotator, calcium.id()).name())

kind, element = get_element_by_id(annotator, flat_model.component("Cai", True).id())
print("a component id  ->", kind, element.name())

try:
    get_element_by_id(annotator, "no_such_id")
except ValueError as err:
    print("unknown id      ->", err)

path = write_cellml(flat_model, OUTPUT_DIR / "Vm_stim_experiment_with_ids.cellml", overwrite=True)
print("\nModel with IDs written to:", path)
