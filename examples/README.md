# Examples

Six short scripts that take one real model through everything `buildcellml`
does. Run them in order the first time: each prints what it is doing, and the
comments in the script explain why.

```bash
uv sync                                          # once, from the repository root
uv run python examples/01_parse_and_download.py
```

| Script | Shows |
|---|---|
| [01_parse_and_download.py](01_parse_and_download.py) | Parse from a URL, read the issue log, list components and imports, download the model with its imports |
| [02_flatten_and_analyse.py](02_flatten_and_analyse.py) | Strict and lenient import resolution, flattening, fixing a CellML 1.x leftover, analysing, saving a CellML 2.0 file |
| [03_generate_code.py](03_generate_code.py) | Generate Python and C code, then run the Python code in a small simulation |
| [04_graph_view.py](04_graph_view.py) | Write the interactive graph page, and query the graph as data |
| [05_inspect_and_annotate.py](05_inspect_and_annotate.py) | Component tree, connected variables, assigning IDs and looking elements up by ID |
| [06_classify_variables.py](06_classify_variables.py) | Classify variables into bond-graph domains and roles, save as JSON |

[common.py](common.py) holds the model URL, the folders, and a helper the later
scripts use to load the analysed model.

## The model

The scripts use
[`Vm_stim_experiment.cellml`](https://models.physiomeproject.org/workspace/6bb/rawfile/e7aa3b86ede67a786b2f703dbed9b010c0f40211/Experiments/Vm_stim_experiment.cellml)
from the Physiome Model Repository: a uterine smooth muscle cell driven by a
membrane-potential protocol. It is a good test because it is not tidy:

- It is **CellML 1.1**, so it must be read in lenient mode (the default for
  `parse_model`; `strict_mode=False` for the steps that resolve imports).
- It **imports nine other files**, some of which import further files, using
  relative paths such as `../Components/EC_uSMC.cellml`.
- One component is imported twice, so the flattened model has a **repeated
  ID**. `flatten_model` renames it and reports a warning.
- The variable of integration, `time`, has an **initial value**. CellML 1.1
  allowed that; CellML 2.0 does not, so libcellml refuses to analyse the model
  until the value is removed. Script 02 shows the error and the one-line fix.

Once fixed, the model is an ODE system with 5 states, 34 constants, 1 computed
constant and 15 algebraic variables.

## A libcellml crash, reproduced

[libcellml_flatten_crash.py](libcellml_flatten_crash.py) is not a usage
example. It runs libcellml 0.7.2 directly on this model, in a separate Python
process, and reports that the process crashed in `Importer.flattenModel`
(an access violation, also called a segmentation fault). The cause is that the
model imports a component from a file that has imports of its own.
`cellml.flatten_model` works around this by flattening each imported file on
its own first. The script is kept as a reproduction for a libcellml bug
report, and to check whether a later libcellml release fixes it.

## Files the scripts create

Both folders are ignored by git.

- `examples/models/` is the local copy of the model and its imports. Script 01
  downloads it; the other scripts download it if it is missing, and otherwise
  work offline. Only script 06 needs the network every time, for the reference
  unit annotations.
- `examples/output/` holds what the scripts write:

  | File | Written by |
  |---|---|
  | `Vm_stim_experiment_flat.cellml` | 02, the fixed, import-free CellML 2.0 model |
  | `Vm_stim_experiment.py`, `Vm_stim_experiment.c` | 03 |
  | `graph_as_written.html`, `graph_flattened.html` | 04, open these in a browser |
  | `Vm_stim_experiment_with_ids.cellml` | 05 |
  | `variable_signatures.json` | 06 |

## The same steps from the command line

Run these from the repository root, after script 02 has written the flattened
model.

```bash
# The model as published: flattening works, analysis reports the "time" problem
buildcellml flatten examples/models/Experiments/Vm_stim_experiment.cellml examples/output/flat.cellml --lenient
buildcellml check   examples/models/Experiments/Vm_stim_experiment.cellml --lenient     # exit code 1

# A URL works the same way; the imports are fetched from the server
buildcellml flatten https://models.physiomeproject.org/workspace/6bb/rawfile/e7aa3b86ede67a786b2f703dbed9b010c0f40211/Experiments/Vm_stim_experiment.cellml examples/output/flat_from_url.cellml --lenient

# The fixed model from script 02
buildcellml check   examples/output/Vm_stim_experiment_flat.cellml
buildcellml codegen examples/output/Vm_stim_experiment_flat.cellml examples/output/model.c --language c
buildcellml graph   examples/output/Vm_stim_experiment_flat.cellml examples/output/graph.html
```

Add `-f` to overwrite a file that already exists, and `-v` to see every
message. `check` and `codegen` print three warnings for this model, about
units libcellml cannot prove equivalent; they do not stop anything.

## In a notebook

Everything works the same in Jupyter. Two things display on their own: an
`IssueLog` renders as a formatted list, and a cell that ends with a graph
shows the interactive page inline.

```python
from cellml import parse_model, build_model_graph, base_dir_of

path = "examples/output/Vm_stim_experiment_flat.cellml"
model, issues = parse_model(path)
graph, issues = build_model_graph(model, base_dir_of(path))
graph
```
