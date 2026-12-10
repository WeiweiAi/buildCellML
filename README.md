# buildCellML

Python tools for working with [CellML](https://www.cellml.org/) models, built on
[libcellml](https://libcellml.org/). With it you can:

- **parse** CellML 2.0 files, and CellML 1.0/1.1 files, from a local path or a URL
- **download** a model together with every file it imports
- **validate** models, **resolve imports** (local or over HTTP) and **flatten** them
- **analyse** models (ODE, algebraic, DAE, ...), including models with external variables
- **generate** Python or C simulation code
- **convert** CellML 1.x models to CellML 2.0
- **annotate** models (assign or deduplicate IDs, look up elements by ID)
- **inspect** component hierarchies and groups of connected (equivalent) variables
- **draw** a model's structure as an interactive graph: components, variable
  connections and equation dependencies, in one HTML file
- **classify** variables into bond-graph energy domains and roles (effort, flow, quantity, ...)
  using units annotated with [OPB](https://bioportal.bioontology.org/ontologies/OPB) terms

The distribution is named `buildcellml` and the import package is `cellml`.

## Installation

Requires Python ≥ 3.12. Dependencies (`libcellml`, `rdflib`) install automatically.

With [uv](https://docs.astral.sh/uv/), recommended for development:

```bash
git clone <this repository>
cd buildCellML
uv sync              # creates .venv with the package + dev tools
uv run pytest        # run the test suite (add -m "not network" to stay offline)
```

With pip:

```bash
pip install .                  # from a checkout
pip install git+<repo-url>     # straight from git
```

## Quick start

```python
from cellml import parse_model, analyse_model_full, get_mtype, write_python_code, base_dir_of

path = "models/my_model.cellml"

model, issues = parse_model(path)            # path or http(s) URL
if model is None:
    raise SystemExit(issues)                 # IssueLog prints as readable text

analyser_model, issues = analyse_model_full(model, base_dir_of(path))
print(issues)                                # warnings/messages, if any
if analyser_model is not None:
    print(get_mtype(analyser_model))         # e.g. "ode"
    write_python_code(analyser_model, "out/my_model.py")
```

Runnable scripts that take a real model from the Physiome Model Repository
through every feature are in [examples/](examples/).

### Conventions

| Kind of function | Returns | On failure |
|---|---|---|
| Pipeline steps: `parse_model`, `validate_model`, `resolve_imports`, `flatten_model`, `analyse_model`, `analyse_model_full` | `(result, IssueLog)` | `result` is `None` and `issues.has_errors` is `True` |
| Actions that write files: `write_cellml`, `write_flat_cellml`, `write_python_code`, `convert_to_cellml2` | the written `Path`, or an `IssueLog` for `convert_to_cellml2` | raise `CellMLError` (carrying `.issues`) or `FileExistsError` |

- **Only errors make a step fail.** Warnings and messages, such as "this is a
  CellML 1.0 model", are reported but never fail a step.
- **Existing files are not overwritten** unless you pass `overwrite=True`.
  The library never prompts for input.
- `IssueLog` prints as plain text with `print(issues)`, renders as HTML in
  Jupyter, offers `issues.to_html()` for web pages, and can be iterated to get
  structured `CellMLIssue` objects (`source`, `level`, `description`,
  `element_type`, `reference`).

### Imports and flattening

```python
from cellml import parse_model, flatten_model, write_flat_cellml

model, _ = parse_model("models/composite.cellml")
flat, issues = flatten_model(model, base_dir="models")        # import-free copy
write_flat_cellml(model, "out/composite_flat.cellml", "models", overwrite=True)
```

Imports are resolved relative to `base_dir`, which can be a folder or a URL
prefix; `base_dir_of(path_or_url)` gives the right value for a model. Imported
files are read by this package, one level at a time, so:

- a model on a web server can import files that sit next to it on that server;
- imported files that have imports of their own are flattened first. libcellml
  0.7.2 can crash when asked to flatten those in one go;
- pass `strict_mode=False` when the imported files are CellML 1.x.

If a component is imported more than once, its IDs are repeated in the
flattened model. `flatten_model` replaces them with new unique IDs and reports
a warning that lists them.

To work offline, copy a remote model and all its imports to a folder first.
The files keep their layout relative to each other:

```python
from cellml import download_model

path = download_model("https://example.org/models/Experiments/model.cellml", "local_copy")
# local_copy/Experiments/model.cellml, local_copy/Components/..., ...
```

### External variables

Name each external variable by its component and variable in the **flattened** model:

```python
external = {
    "stim": {"component": "membrane", "name": "i_stim"},
}
analyser_model, issues = analyse_model_full(model, "models", external)
```

A list of `{"component": ..., "name": ...}` dicts is also accepted.

### Converting CellML 1.x to 2.0

```python
from cellml import convert_to_cellml2

issues = convert_to_cellml2(
    "legacy/model_v1.cellml",
    "converted/model.cellml",
    py_full_path="converted/model.py",   # optional: also generate Python code
)
print(issues)
```

### Annotating and inspecting

```python
from cellml.annotator import get_annotator, assign_all_ids, get_element_by_id
from cellml.viewer import format_component_tree, group_variables, list_equivalent_variables

annotator = assign_all_ids(get_annotator(model))   # duplicate IDs are fixed first
kind, element = get_element_by_id(annotator, "some_id")   # ("VARIABLE", <Variable>)

print(format_component_tree(model))
groups = group_variables(model)        # [[ [name, component, units, initial_value], ...], ...]
```

### Graph view

`build_model_graph` draws the structure of a model as one self-contained HTML
page. The page works offline, and the graph also displays inline in Jupyter.

```python
from cellml import parse_model, build_model_graph, base_dir_of

path = "models/my_model.cellml"
model, _ = parse_model(path)
graph, issues = build_model_graph(model, base_dir_of(path))

graph.write_html("out/my_model.html", overwrite=True)
graph                      # in a notebook: shows the interactive graph
graph.to_dict()            # plain nodes and edges, for your own analysis
```

The page has three views:

| View | Shows | Built from |
|---|---|---|
| Components | Components as boxes nested by encapsulation. A line joins two components that share connected variables. Imported components are dashed and carry their source URL. | the model as written |
| Variables | Variables inside their components. A line joins two connected (equivalent) variables. Variables with resets are diamonds. | the flattened model |
| Equations | An arrow from A to B means A is used to compute B. Colour shows the kind of variable: state, constant, algebraic, and so on. | the analysed model |

Click a box, circle or line to see its details and neighbours. You can search
by name, switch layouts, and turn the component boxes off. Adding `#variables`
or `#equations` to the page address opens that view.

Notes:

- A graph is always returned. If the model cannot be flattened or analysed,
  the views that need it are left out. `graph.unavailable` gives the reason for
  each, and `issues` has the details.
- In the Equations view a set of connected variables is one node, shown under
  the variable libcellml uses to represent the set. The others are listed
  under "also known as".
- For a state, the arrows point at what its rate depends on. A state whose
  rate depends on its own value has an arrow to itself.
- A connection between a component and one it encapsulates is not drawn as a
  line, because the boxes are already nested. Click the component to list it.
- The page includes [Cytoscape.js](https://js.cytoscape.org/) (MIT licence),
  which adds about 370 kB to each file.

### Bond-graph classification

`SemanticUnitClassifier` needs two files:

1. a **baseline CellML file** that defines reference units, and
2. a **Turtle (RDF) file** that links each baseline unit to an OPB term with
   `SIO_000222` ("is unit of"):

```turtle
@prefix sio: <http://semanticscience.org/resource/> .
@prefix opb: <http://identifiers.org/opb/> .
<./baseline_units.cellml#J_per_mol> sio:SIO_000222 opb:OPB_00378 .
```

The classifier compares each variable's units with the baseline units, using
libcellml's unit compatibility check. The first compatible baseline unit gives
the variable its domain and role.

#### How an OPB term becomes a domain and role

The mapping is read from the OPB ontology (`cellml/OPB.owl`, shipped with the
package), not from a hand-written list of terms:

- **Role** comes from the class hierarchy. The classifier walks up
  `rdfs:subClassOf` to the nearest anchor class: *Force property* → effort,
  *Flow rate property* → flow, *Amount property* → quantity,
  *Momentum property* → momentum.
- **Domain** comes from OPB's `hasPhysicalDomain` axioms, inherited from the
  nearest ancestor that has one. For example, *Charge flow rate* has the
  *Electrical domain*.

Subclasses are covered automatically. *Membrane potential*, for instance, is
classified as electrical effort because it is a kind of *Electrical potential*.

A few facts are not in OPB and are listed explicitly in
[cellml/opb.py](cellml/opb.py):

- `DOMAIN_SUPPLEMENTS` covers classes where OPB has no domain axiom, such as
  *Electrical potential* and *Fluid volume*, and the rotational/translational
  split, which OPB does not make.
- `ROLE_SUPPLEMENTS` covers bond-graph conventions for thermodynamic
  properties, such as temperature as effort and entropy flow as flow.

OPB domains with no counterpart in `Domain` (diffusion, electrochemical, heat,
thermodynamical) give `Domain.UNKNOWN`. The OPB domain is still available as
`OpbTerm.opb_domain_label`.

```python
from cellml.opb import default_ontology, OpbOntology

term = default_ontology().classify("OPB_01058")
# OpbTerm(opb_id='OPB_01058', label='Membrane potential',
#         domain=Domain.ELECTRICAL, role=PhysicalRole.EFFORT, ...)

newer = OpbOntology("path/to/newer/OPB.owl")       # use another OPB release
```

Pass it to the classifier as
`SemanticUnitClassifier("my_units.ttl", "my_baseline_units.cellml", opb=newer)`.

Both files can be local paths or URLs. By default the classifier uses the
reference annotations at
[`nickerso/cellml-to-fc/rdf_unit_cellml.ttl`](https://raw.githubusercontent.com/nickerso/cellml-to-fc/refs/heads/main/rdf_unit_cellml.ttl)
(`cellml.classifier.DEFAULT_TTL_URL`). If you leave out the baseline CellML
file, the classifier uses the document named in the TTL subjects, resolved
relative to the TTL location. For the default TTL that is `baseline_units.cellml`
in the same repository.

```python
from cellml import SemanticUnitClassifier, SemanticVariableClassifier

units_clf = SemanticUnitClassifier()   # default remote TTL + its baseline_units.cellml
# or: SemanticUnitClassifier("my_units.ttl", "my_baseline_units.cellml")
var_clf = SemanticVariableClassifier(units_clf, analyser_model)
signatures = var_clf.classify_variables()
var_clf.save_variable_signatures_to_json(signatures, "out/signatures.json", overwrite=True)
```

## Command line

Installing the package adds a `buildcellml` command:

```bash
buildcellml check   model.cellml                     # validate + analyse, prints model type
buildcellml flatten model.cellml flat.cellml         # write an import-free copy
buildcellml codegen model.cellml model.py            # generate Python (or --language c)
buildcellml convert old_v1.cellml new.cellml --python new.py
buildcellml graph   model.cellml model.html          # interactive graph of the structure
```

Common options:

- `--base-dir DIR` sets the directory imports are resolved against. The default
  is the directory of the input model, for every command.
- `--lenient` accepts CellML 1.x files. For `convert`, it applies to the
  imported files; the model itself is always read leniently.
- `-f/--force` overwrites existing output files.
- `-v` shows all issues and log output. It can go before or after the command.

Exit code 0 means success, 1 means a CellML failure, and 2 means an I/O or usage
error. `graph` still writes the page when it exits with 1: the page then has
only the views that could be built.

## Package layout

```
cellml/
├── analyser.py    parse / validate / resolve imports / flatten / analyse
├── annotator.py   IDs and lookup by ID
├── classifier.py  bond-graph classification of variables
├── opb.py         OPB term → (Domain, PhysicalRole), derived from the ontology
├── OPB.owl        the OPB ontology (package data)
├── coder.py       CellML serialisation, code generation, 1.x → 2.0 conversion
├── viewer.py      component trees, equivalent-variable groups (text)
├── graph.py       interactive graph view (HTML)
├── assets/        page template and Cytoscape.js for the graph view
├── issues.py      IssueLog, CellMLIssue, CellMLError
├── utilities.py   file/URL reading, safe output paths
└── cli.py         `buildcellml` command
examples/          runnable scripts using a model from the Physiome Model Repository
tests/             pytest suite with small CellML fixtures in tests/data/
```

## Migrating from 0.1

- **Issues are now an `IssueLog` object, not an HTML string.** `print(issues)`
  still works. Use `issues.to_html()` where HTML was expected, and
  `issues.has_errors` to check for failure. An empty log is falsy and prints
  as "No issues found."
- **Writers no longer ask before overwriting.** They raise `FileExistsError`
  unless you pass `overwrite=True`.
- **`analyse_model_full` now flattens the model before analysing it.** Before,
  models with imports came back with type `unknown`. Names in
  `external_variables_info` refer to the flattened model.
- **Function names are now snake_case, and the old names are removed:**

  | Old name | New name |
  |---|---|
  | `writeCellML` | `write_cellml` |
  | `writeCellML_flat` | `write_flat_cellml` |
  | `writePythonCode` | `write_python_code` |
  | `toCellML2` | `convert_to_cellml2` |
  | `getAnnotator` | `get_annotator` |
  | `removeDuplicateIds` | `remove_duplicate_ids` |
  | `assignID2all` | `assign_all_ids` |
  | `assignID2vars` | `assign_variable_ids` |
  | `assignID2units` | `assign_units_ids` |
  | `getElementByID` | `get_element_by_id` |
  | `getVariableInfo` | `get_variable_by_id` |
  | `view_equivalent_variables` | `list_equivalent_variables` |
  | `print_component_only_to_terminal` | `format_component_tree` |
  | `SemanticVariableClassifier(..., analyserModel=...)`, `.analyserModel` | `analyser_model` |

- **`get_mtype` takes an `AnalyserModel`**, which is what `analyse_model*` returns.
- **`list_equivalent_variables(None)` raises `ValueError`** instead of printing.
- **`classify_variables` now includes external variables and the variable of
  integration.**
- **`convert_to_cellml2` resolves imports against the source model's
  directory** unless you pass `base_dir`.
- **The OPB mapping is derived from `OPB.owl`.** It reproduces the old
  hard-coded table with one exception: the Faraday constant now has domain
  `ELECTRICAL`, as OPB states, where the table had `UNKNOWN`.
  `cellml.opb.OPB_ROLE_MAP` still exists and now covers every classifiable OPB
  term.

## License

Apache 2.0 — see [LICENSE](LICENSE).
