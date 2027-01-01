"""The command line. It imports scriptconv only after it puts the tree on the path."""
import argparse
import json
import logging
import os
import sys
from importlib import metadata
from pathlib import Path

import differential
from differential import files

REPOSITORY = Path(__file__).resolve().parent.parent.parent


def _parser():
    parser = argparse.ArgumentParser(prog="differential", description=differential.__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    record = commands.add_parser("record", help="write the records of one tree")
    record.add_argument("--corpus")
    record.add_argument("--backends", help="comma-separated stub names or registry ids")
    record.add_argument("--pinned", action="store_true", help="only what depends on scriptconv and linguatag")
    symbols = commands.add_parser("symbols", help="write the keys of the tables of one tree")
    for command in (record, symbols):
        command.add_argument("--out", required=True)
        command.add_argument("--tree", default=REPOSITORY, help="the tree whose scriptconv is read")
    two = commands.add_parser("compare", help="compare two record files")
    two.add_argument("a")
    two.add_argument("b")
    return parser


def _import_tree(tree):
    """The ``scriptconv`` package of *tree*; stops when Python imports another copy."""
    wanted = Path(tree).resolve() / "scriptconv"
    sys.path.insert(0, str(wanted.parent))
    import scriptconv
    found = Path(scriptconv.__file__).resolve().parent
    if found != wanted:
        raise SystemExit(f"differential: Python imports scriptconv from {found}, not from {wanted}. "
                         "Nothing is recorded.")
    return found


def main(argv=None):
    args = _parser().parse_args(argv)
    if args.command == "compare":
        try:
            return files.compare(args.a, args.b)
        except files.RecordFileError as e:
            print(f"differential: {e}", file=sys.stderr)
            return 2
    # no record downloads a model; set before a backend imports huggingface_hub
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    logging.disable(logging.CRITICAL)
    found = _import_tree(args.tree)
    if args.command == "symbols":
        from differential.symbols import tables
        Path(args.out).write_text(json.dumps(tables(), ensure_ascii=False, sort_keys=True, indent=1) + "\n",
                                  encoding="utf-8")
        print(f"tables of scriptconv from {found}")
        return 0
    from differential.corpus import CORPUS, read_corpus
    from differential.records import records
    lines = read_corpus(args.corpus or CORPUS)
    backends = args.backends.split(",") if args.backends else None
    header = {"linguatag": metadata.version("linguatag")}
    count = files.write(args.out, records(lines, backends, args.pinned), header)
    print(f"{len(lines)} corpus lines, {count} records, scriptconv from {found}")
    return 0
