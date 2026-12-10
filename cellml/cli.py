"""Command-line interface: ``buildcellml <command> ...``."""

from __future__ import annotations

import argparse
import logging
import sys
from collections.abc import Sequence

from . import __version__
from .analyser import analyse_model_full, get_mtype, parse_model
from .coder import convert_to_cellml2, generate_code, write_flat_cellml
from .graph import build_model_graph
from .issues import CellMLError, IssueLog
from .utilities import base_dir_of, write_text


def _add_common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("model", help="CellML file path or HTTP(S) URL")
    parser.add_argument(
        "--base-dir",
        help="directory that imports are resolved against (default: the model's directory)",
    )
    parser.add_argument(
        "--lenient",
        action="store_true",
        help="allow CellML 1.x files when parsing/importing (default: strict CellML 2.0)",
    )


def _report(issues: IssueLog, verbose: bool) -> None:
    shown = issues if verbose else IssueLog(i for i in issues if i.level.name != "MESSAGE")
    if shown:
        print(shown.to_text(), file=sys.stderr)


def _load(args: argparse.Namespace):
    model, issues = parse_model(args.model, strict_mode=not args.lenient)
    if model is None:
        raise CellMLError(f"Unable to parse {args.model}.", issues)
    base_dir = args.base_dir or base_dir_of(args.model)
    return model, base_dir, issues


def _cmd_check(args: argparse.Namespace) -> int:
    model, base_dir, issues = _load(args)
    analyser_model, more = analyse_model_full(model, base_dir, strict_mode=not args.lenient)
    issues += more
    _report(issues, args.verbose)
    if analyser_model is None:
        print("FAILED", file=sys.stderr)
        return 1
    print(f"OK: model '{model.name()}' is valid (type: {get_mtype(analyser_model)})")
    return 0


def _cmd_flatten(args: argparse.Namespace) -> int:
    model, base_dir, issues = _load(args)
    _report(issues, args.verbose)
    path = write_flat_cellml(
        model, args.output, base_dir, strict_mode=not args.lenient, overwrite=args.force
    )
    print(f"Flattened model written to {path}")
    return 0


def _cmd_codegen(args: argparse.Namespace) -> int:
    model, base_dir, issues = _load(args)
    analyser_model, more = analyse_model_full(model, base_dir, strict_mode=not args.lenient)
    issues += more
    _report(issues, args.verbose)
    if analyser_model is None:
        raise CellMLError("Unable to analyse the model.", IssueLog())
    path = write_text(args.output, generate_code(analyser_model, args.language), args.force)
    print(f"{args.language} code written to {path}")
    return 0


def _cmd_graph(args: argparse.Namespace) -> int:
    model, base_dir, issues = _load(args)
    graph, more = build_model_graph(model, base_dir, strict_mode=not args.lenient)
    issues += more
    _report(issues, args.verbose)
    path = graph.write_html(args.output, overwrite=args.force)
    print(f"Graph ({', '.join(graph.views)}) written to {path}")
    for view, reason in graph.unavailable.items():
        print(f"No {view} view: {reason}", file=sys.stderr)
    return 1 if graph.unavailable else 0


def _cmd_convert(args: argparse.Namespace) -> int:
    issues = convert_to_cellml2(
        args.model,
        args.output,
        strict_mode=not args.lenient,
        py_full_path=args.python,
        base_dir=args.base_dir,
        overwrite=args.force,
    )
    _report(issues, args.verbose)
    print(f"CellML 2.0 model written to {args.output}")
    if issues.has_errors:
        print("Analysis of the converted model FAILED", file=sys.stderr)
        return 1
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="buildcellml", description="Validate, flatten, convert, draw and generate code from CellML models."
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    verbose_help = "show all issues and log output"
    parser.add_argument("-v", "--verbose", action="store_true", help=verbose_help)
    # Also accept -v after the subcommand. SUPPRESS keeps a subparser from
    # resetting a -v that was given before the subcommand.
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "-v", "--verbose", action="store_true", default=argparse.SUPPRESS, help=verbose_help
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("check", parents=[common], help="parse, validate, flatten and analyse a model")
    _add_common(p)
    p.set_defaults(func=_cmd_check)

    p = sub.add_parser("flatten", parents=[common], help="write a flattened (import-free) copy of a model")
    _add_common(p)
    p.add_argument("output", help="output CellML file")
    p.add_argument("-f", "--force", action="store_true", help="overwrite the output file")
    p.set_defaults(func=_cmd_flatten)

    p = sub.add_parser("codegen", parents=[common], help="generate simulation code from a model")
    _add_common(p)
    p.add_argument("output", help="output source file")
    p.add_argument("-l", "--language", choices=["python", "c"], default="python")
    p.add_argument("-f", "--force", action="store_true", help="overwrite the output file")
    p.set_defaults(func=_cmd_codegen)

    p = sub.add_parser(
        "graph", parents=[common], help="write an interactive HTML graph of a model's structure"
    )
    _add_common(p)
    p.add_argument("output", help="output HTML file")
    p.add_argument("-f", "--force", action="store_true", help="overwrite the output file")
    p.set_defaults(func=_cmd_graph)

    p = sub.add_parser("convert", parents=[common], help="convert a CellML 1.x model to CellML 2.0")
    p.add_argument("model", help="CellML 1.x file path or URL")
    p.add_argument("output", help="output CellML 2.0 file")
    p.add_argument("--python", help="also write generated Python code to this file")
    p.add_argument(
        "--base-dir",
        help="directory that imports are resolved against (default: the model's directory)",
    )
    p.add_argument("--lenient", action="store_true", help="allow CellML 1.x imported models")
    p.add_argument("-f", "--force", action="store_true", help="overwrite output files")
    p.set_defaults(func=_cmd_convert)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verbose else logging.WARNING, format="%(levelname)s: %(message)s"
    )
    try:
        return args.func(args)
    except CellMLError as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as err:
        print(f"Error: {err}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
