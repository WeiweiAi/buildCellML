"""Generate Python and C code from the model, then run the Python code.

Run:  uv run python examples/03_generate_code.py
"""

from common import OUTPUT_DIR, load_analysed_model

from cellml import generate_code, write_python_code
from cellml.utilities import write_text

flat_model, analyser_model = load_analysed_model()

# --- Write the code -----------------------------------------------------------
python_path = write_python_code(analyser_model, OUTPUT_DIR / "Vm_stim_experiment.py", overwrite=True)
c_path = write_text(
    OUTPUT_DIR / "Vm_stim_experiment.c", generate_code(analyser_model, "c"), overwrite=True
)
print("Python code:", python_path)
print("C code:     ", c_path)

# --- Use the generated Python module ------------------------------------------
# The module has no dependencies. It describes the variables and provides
# functions that fill plain lists.
namespace: dict = {}
exec(python_path.read_text(encoding="utf-8"), namespace)

print("\nVariable of integration:", namespace["VOI_INFO"])
print("States:")
for info in namespace["STATE_INFO"]:
    print(f"  {info['component']}.{info['name']} [{info['units']}]")

states = namespace["create_states_array"]()
rates = namespace["create_states_array"]()
constants = namespace["create_constants_array"]()
computed_constants = namespace["create_computed_constants_array"]()
algebraic = namespace["create_algebraic_variables_array"]()
arrays = (states, rates, constants, computed_constants, algebraic)

namespace["initialise_arrays"](*arrays)
namespace["compute_computed_constants"](0.0, *arrays)

# --- A minimal simulation -----------------------------------------------------
# Forward Euler with a small step, to show how the functions fit together.
# For real work, hand compute_rates to a proper ODE solver (e.g. SciPy).
names = [info["name"] for info in namespace["STATE_INFO"]]
algebraic_names = [info["name"] for info in namespace["ALGEBRAIC_VARIABLE_INFO"]]
step, end, report_every = 0.001, 20.0, 5.0

print(f"\n{'time (s)':>9}" + "".join(f"{name:>12}" for name in names) + f"{'V (mV)':>12}")
time, next_report = 0.0, 0.0
while time <= end + 1e-9:
    namespace["compute_rates"](time, *arrays)
    if time >= next_report - 1e-9:
        namespace["compute_variables"](time, *arrays)
        membrane_potential = algebraic[algebraic_names.index("V")]
        print(f"{time:9.1f}" + "".join(f"{v:12.4g}" for v in states) + f"{membrane_potential:12.3f}")
        next_report += report_every
    for i in range(len(states)):
        states[i] += step * rates[i]
    time += step
