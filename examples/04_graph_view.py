"""Draw the structure of the model as an interactive HTML page.

Run:  uv run python examples/04_graph_view.py
Then open examples/output/*.html in a browser.
"""

from collections import Counter

from common import OUTPUT_DIR, load_analysed_model, local_model_path

from cellml import base_dir_of, build_model_graph, parse_model

# --- 1. The model as written ---------------------------------------------------
# build_model_graph always returns a graph. Views it cannot build are left out
# and explained in graph.unavailable.
path = local_model_path()
model, _ = parse_model(path)
graph, issues = build_model_graph(model, base_dir_of(path), strict_mode=False)

print("views:", list(graph.views))
for view, reason in graph.unavailable.items():
    print(f"no {view} view: {reason}")
# The Components view shows the imports as dashed boxes. The Equations view
# is missing because of the initial value on "time" (see example 02).
page = graph.write_html(OUTPUT_DIR / "graph_as_written.html", overwrite=True)
print("written:", page, "\n")

# --- 2. The fixed, flattened model: all three views -----------------------------
flat_model, _ = load_analysed_model()
graph, issues = build_model_graph(flat_model, OUTPUT_DIR)  # no imports left to resolve
print("views:", list(graph.views))
page = graph.write_html(OUTPUT_DIR / "graph_flattened.html", overwrite=True)
print("written:", page)
print("open it with '#equations' after the address to start on that view\n")

# In a Jupyter notebook, a cell that ends with `graph` shows the page inline.

# --- 3. The graph is also plain data --------------------------------------------
for name, view in graph.views.items():
    kinds = Counter(node.kind for node in view.nodes)
    print(f"{name:<11}{dict(kinds)}, {len(view.edges)} edges")

# Encapsulation: which components sit inside which?
components = graph.views["components"]
children = Counter(node.parent for node in components.nodes if node.parent)
print("\nComponents that contain others:")
for parent, count in children.most_common():
    print(f"  {parent}: {count}")

# Equations: an edge A -> B means "A is used to compute B".
equations = graph.views["equations"]
used_by = Counter(edge.source for edge in equations.edges)
depends_on = Counter(edge.target for edge in equations.edges)
print("\nVariables used by the most equations:")
for node_id, count in used_by.most_common(5):
    print(f"  {node_id}: {count}")
print("\nVariables that depend on the most others:")
for node_id, count in depends_on.most_common(5):
    print(f"  {node_id}: {count}")

# What does the intracellular calcium concentration depend on, directly?
target = "Cai/Cai"
print(f"\n{target} is computed from:")
for edge in equations.edges:
    if edge.target == target:
        print("  ", edge.source)

# to_dict() / to_json() give the same data for other tools.
data = graph.to_dict()
print("\nto_dict() keys:", list(data), "| first node:", data["views"]["equations"]["nodes"][0]["id"])
