"""Shared settings for the examples: which model to use and where output goes."""

from pathlib import Path

from cellml import (
    analyse_model,
    base_dir_of,
    download_model,
    flatten_model,
    parse_model,
)

# A CellML 1.1 model of a uterine smooth muscle cell from the Physiome Model
# Repository. It imports components and units from nine other files.
MODEL_URL = (
    "https://models.physiomeproject.org/workspace/6bb/rawfile/"
    "e7aa3b86ede67a786b2f703dbed9b010c0f40211/Experiments/Vm_stim_experiment.cellml"
)

HERE = Path(__file__).parent
MODEL_DIR = HERE / "models"  # local copy of the model and its imports
OUTPUT_DIR = HERE / "output"  # everything the examples write


def local_model_path() -> Path:
    """Return the local copy of the model, downloading it on first use."""
    path = MODEL_DIR / "Experiments" / "Vm_stim_experiment.cellml"
    if not path.exists():
        print(f"Downloading the model and its imports to {MODEL_DIR} ...")
        download_model(MODEL_URL, MODEL_DIR, overwrite=True)
    return path


def load_analysed_model():
    """Return ``(flat_model, analyser_model)`` for the example model.

    This is the short version of what 02_flatten_and_analyse.py walks through.
    """
    path = local_model_path()
    model, issues = parse_model(path)  # lenient by default: accepts CellML 1.x
    if model is None:
        raise SystemExit(issues)

    # strict_mode=False because the imported files are CellML 1.1 as well.
    flat_model, issues = flatten_model(model, base_dir_of(path), strict_mode=False)
    if flat_model is None:
        raise SystemExit(issues)

    # CellML 2.0 does not let the variable of integration have an initial
    # value; this CellML 1.1 model gives "time" one. See example 02.
    flat_model.component("time_s", True).variable("time").removeInitialValue()

    analyser_model, issues = analyse_model(flat_model)
    if analyser_model is None:
        raise SystemExit(issues)
    return flat_model, analyser_model
