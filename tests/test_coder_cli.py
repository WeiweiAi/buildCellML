import pytest

from cellml import (
    CellMLError,
    analyse_model_full,
    convert_to_cellml2,
    generate_code,
    parse_model,
    write_cellml,
    write_flat_cellml,
    write_python_code,
)
from cellml.cli import main


@pytest.fixture
def analysed(decay_model, data_dir):
    analyser_model, issues = analyse_model_full(decay_model, data_dir)
    assert analyser_model is not None, issues
    return analyser_model


def test_write_cellml_roundtrip(decay_model, tmp_path):
    out = write_cellml(decay_model, tmp_path / "sub" / "out.cellml")
    model, issues = parse_model(out, strict_mode=True)
    assert model is not None, issues
    assert model.name() == "decay"


def test_write_refuses_overwrite(decay_model, tmp_path):
    out = tmp_path / "out.cellml"
    write_cellml(decay_model, out)
    with pytest.raises(FileExistsError):
        write_cellml(decay_model, out)
    write_cellml(decay_model, out, overwrite=True)


def test_write_flat_cellml(data_dir, tmp_path):
    model, _ = parse_model(data_dir / "importer.cellml")
    out = write_flat_cellml(model, tmp_path / "flat.cellml", data_dir)
    assert "<import" not in out.read_text(encoding="utf-8")


def test_write_flat_cellml_raises_on_failure(data_dir, tmp_path):
    model, _ = parse_model(data_dir / "broken_import.cellml")
    with pytest.raises(CellMLError) as excinfo:
        write_flat_cellml(model, tmp_path / "flat.cellml", data_dir)
    assert excinfo.value.issues.has_errors


def test_generate_python_code(analysed, tmp_path):
    out = write_python_code(analysed, tmp_path / "decay.py")
    code = out.read_text(encoding="utf-8")
    assert "def compute_rates" in code
    compile(code, str(out), "exec")


def test_generate_c_code(analysed):
    assert "computeRates" in generate_code(analysed, "c")


def test_generate_unknown_language(analysed):
    with pytest.raises(ValueError):
        generate_code(analysed, "fortran")


def test_convert_cellml1_to_2(data_dir, tmp_path):
    new = tmp_path / "decay_v2.cellml"
    py = tmp_path / "decay_v2.py"
    issues = convert_to_cellml2(data_dir / "decay_v1.cellml", new, py_full_path=py)
    assert not issues.has_errors, issues
    assert "cellml/2.0#" in new.read_text(encoding="utf-8")
    assert py.exists()


def test_convert_missing_source_raises(tmp_path):
    with pytest.raises(CellMLError):
        convert_to_cellml2(tmp_path / "missing.cellml", tmp_path / "out.cellml")


def test_cli_check(decay_path, capsys):
    assert main(["check", str(decay_path)]) == 0
    assert "type: ode" in capsys.readouterr().out


def test_cli_check_failure(data_dir):
    assert main(["check", str(data_dir / "broken_import.cellml")]) == 1


def test_cli_codegen_and_flatten(data_dir, tmp_path):
    importer = str(data_dir / "importer.cellml")
    assert main(["codegen", importer, str(tmp_path / "m.py")]) == 0
    assert main(["flatten", importer, str(tmp_path / "flat.cellml")]) == 0
    # refuses to overwrite without --force
    assert main(["flatten", importer, str(tmp_path / "flat.cellml")]) == 2
    assert main(["flatten", importer, str(tmp_path / "flat.cellml"), "--force"]) == 0


def test_cli_convert(data_dir, tmp_path):
    rc = main(["convert", str(data_dir / "decay_v1.cellml"), str(tmp_path / "v2.cellml")])
    assert rc == 0


def test_convert_resolves_imports_next_to_the_source(data_dir, tmp_path):
    # Regression: imports used to be resolved against the output directory.
    issues = convert_to_cellml2(
        data_dir / "importer_v1.cellml", tmp_path / "elsewhere" / "v2.cellml", strict_mode=False
    )
    assert not issues.has_errors, issues


@pytest.mark.parametrize("position", ["before", "after"])
def test_cli_verbose_before_or_after_subcommand(decay_path, position):
    args = ["check", str(decay_path)]
    args = ["-v", *args] if position == "before" else [*args, "-v"]
    assert main(args) == 0


def test_cli_codegen_c(decay_path, tmp_path):
    out = tmp_path / "m.c"
    assert main(["codegen", str(decay_path), str(out), "-l", "c"]) == 0
    assert "computeRates" in out.read_text(encoding="utf-8")
