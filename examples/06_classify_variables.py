"""Classify variables into bond-graph domains and roles from their units.

Run:  uv run python examples/06_classify_variables.py

Needs internet access: by default the classifier reads its reference unit
annotations from GitHub (cellml.classifier.DEFAULT_TTL_URL).
"""

import json
from collections import Counter

from common import OUTPUT_DIR, load_analysed_model

from cellml import SemanticUnitClassifier, SemanticVariableClassifier
from cellml.opb import default_ontology

flat_model, analyser_model = load_analysed_model()

# --- The reference units ---------------------------------------------------------
# Each baseline unit is annotated with an OPB (Ontology of Physics for Biology)
# term. The OPB class hierarchy turns the term into a domain and a role.
unit_classifier = SemanticUnitClassifier()
print(f"{len(unit_classifier.signatures)} annotated baseline units, for example:")
for signature in unit_classifier.signatures[:5]:
    print(
        f"  {signature.unit_name:<14}{signature.opb_id}  "
        f"{signature.domain.name:<14}{signature.role.name}"
    )

# To use your own files instead:
#   SemanticUnitClassifier("my_units.ttl", "my_baseline_units.cellml")

# --- One OPB term ------------------------------------------------------------------
term = default_ontology().classify("OPB_01058")
print(f"\n{term.opb_id} '{term.label}': domain {term.domain.name}, role {term.role.name}")

# --- Every variable of the model ----------------------------------------------------
# A variable gets the domain and role of the first baseline unit that its
# units are compatible with.
variable_classifier = SemanticVariableClassifier(unit_classifier, analyser_model)
signatures = variable_classifier.classify_variables()

print(f"\n{len(signatures)} variables classified:")
for (domain, role), count in Counter((s.domain, s.role) for s in signatures).most_common():
    print(f"  {domain:<14}{role:<14}{count}")

print("\nStates and the variable of integration:")
for s in signatures:
    if s.variable_type in ("state", "variable_of_integration"):
        print(
            f"  {s.component_name}.{s.variable_name} [{s.units}] -> "
            f"{s.domain} {s.role} {s.opb_id}"
        )

# Units alone cannot tell everything apart. Here the dimensionless cross-bridge
# fractions (AMp, AM, Mp, M) match the baseline unit for an angle, so they come
# out as rotational quantities. Treat the result as a first pass to review.

# --- Save as JSON -------------------------------------------------------------------
path = variable_classifier.save_variable_signatures_to_json(
    signatures, OUTPUT_DIR / "variable_signatures.json", overwrite=True
)
print("\nSaved to:", path)
print(json.dumps(json.loads(path.read_text(encoding="utf-8"))[1], indent=2)[:400])
