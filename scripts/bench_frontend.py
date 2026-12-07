"""Measure the frontend timings that docs/performance.md shows.

    python scripts/bench_frontend.py           # measure, write benchmarks/results/frontend.json, rewrite the tables
    python scripts/bench_frontend.py --write   # rewrite the tables of docs/performance.md from the file
    python scripts/bench_frontend.py --check   # exit 1 when a table differs from the file

Every time is process time (``time.process_time``) in milliseconds, the median of
RUNS runs. The first call is measured in a fresh interpreter: it holds the import,
the construction of the backend and the first read. The length table runs
``TextFrontend.phonemize_flat`` on English prose cut at a sentence end, with the
graphemes backend and with dizione. The lazy row reads the longest text with
``phonemize_lazy`` and the graphemes backend, which reads one sentence at a time.
Both backends need no extra beyond ``scriptconv[phonemizers]``.
"""
import json
import os
import platform
import re
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULT = ROOT / "benchmarks" / "results" / "frontend.json"
PAGE = ROOT / "docs" / "performance.md"
RUNS = 5
BACKENDS = ("graphemes", "dizione")
LENGTHS = (100, 1_000, 5_000, 10_000)
SENTENCES = (
    "The keeper lit the lamp.",
    "Ships passed far out at sea.",
    "The storm came in the night.",
    "The gulls returned in spring.",
    "He wrote in a small green book.",
    "Nobody on the shore waved.",
)
FIRST_CALL = """
import time
start = time.process_time()
from scriptconv.phonemizers import Phonemizer, get_phonemizer
backend = get_phonemizer(Phonemizer({name!r}))
backend.phonemize_string("The keeper lit the lamp.", "en-US")
first = time.process_time() - start
start = time.process_time()
backend.phonemize_string("The keeper lit the lamp.", "en-US")
print(first * 1000, (time.process_time() - start) * 1000)
"""


def prose(target: int) -> str:
    """The sentences in a ring, cut at the last sentence end that fits in *target* characters."""
    text = ""
    while True:
        for sentence in SENTENCES:
            if len(text) + len(sentence) + bool(text) > target:
                return text
            text += (" " if text else "") + sentence


def process_ms(call) -> float:
    start = time.process_time()
    call()
    return (time.process_time() - start) * 1000


def median_ms(call) -> float:
    call()
    return statistics.median(process_ms(call) for _ in range(RUNS))


def first_call(name: str) -> dict:
    runs = [subprocess.run([sys.executable, "-c", FIRST_CALL.format(name=name)], cwd=ROOT, check=True,
                           capture_output=True, text=True).stdout.split() for _ in range(RUNS)]
    return {"first_ms": round(statistics.median(float(r[0]) for r in runs), 3),
            "warm_ms": round(statistics.median(float(r[1]) for r in runs), 3)}


def measure() -> dict:
    from scriptconv.frontend import FrontendConfig, TextFrontend
    from scriptconv.phonemizers import Phonemizer

    frontends = {name: TextFrontend(FrontendConfig("en-US", Phonemizer(name))) for name in BACKENDS}
    result = {"runs": RUNS, "python": platform.python_version(), "cpus": os.cpu_count(), "load1": round(os.getloadavg()[0], 1),
              "first_call": {name: first_call(name) for name in BACKENDS}, "length": {}}
    for name, frontend in frontends.items():
        result["length"][name] = [
            {"target": target, "chars": len(prose(target)),
             "ms": round(median_ms(lambda text=prose(target): frontend.phonemize_flat(text)), 3)}
            for target in LENGTHS]
    text = prose(LENGTHS[-1])
    frontend = frontends["graphemes"]
    stamps = []

    def read_lazily():
        start = time.process_time()
        stamps[:] = [(time.process_time() - start) * 1000 for _ in frontend.phonemize_lazy(text)]

    read_lazily()
    runs = [(read_lazily(), list(stamps))[1] for _ in range(RUNS)]
    result["lazy"] = {"backend": "graphemes", "chars": len(text), "lists": len(runs[0]),
                      "first_ms": round(statistics.median(r[0] for r in runs), 3),
                      "last_ms": round(statistics.median(r[-1] for r in runs), 3)}
    return result


def fmt(ms: float) -> str:
    if ms >= 1000:
        return f"{ms / 1000:.2f} s"
    return f"{ms:.0f} ms" if ms >= 10 else f"{ms:.2f} ms"


def tables(result: dict) -> dict:
    first = ["| Backend | First call | Warm call |", "|---|---|---|"]
    first += [f"| `{name}` | {fmt(v['first_ms'])} | {fmt(v['warm_ms'])} |" for name, v in result["first_call"].items()]
    names = list(result["length"])
    length = [f"| Characters | {' | '.join(f'`{n}`' for n in names)} |", "|---|" + "---|" * len(names)]
    for i, row in enumerate(result["length"][names[0]]):
        length.append(f"| {row['chars']:,} | " + " | ".join(fmt(result["length"][n][i]["ms"]) for n in names) + " |")
    lazy = result["lazy"]
    lazy_rows = ["| Characters | Lists | First list | Last list |", "|---|---|---|---|",
                 f"| {lazy['chars']:,} | {lazy['lists']} | {fmt(lazy['first_ms'])} | {fmt(lazy['last_ms'])} |"]
    top = {name: rows[-1] for name, rows in result["length"].items()}
    alt = (f"Process time to phonemize {next(iter(top.values()))['chars']:,} characters of English prose: "
           + ", ".join(f"{name} {fmt(row['ms'])}" for name, row in top.items()) + ". Each curve rises with the length.")
    busy = result["load1"] > result["cpus"]
    machine = (f"The run used Python {result['python']} on {result['cpus']} CPUs, with a one-minute load average of "
               f"{result['load1']} at the start. "
               + ("The machine was under load, so only the shape of the numbers is reliable." if busy else
                  "The machine was not under load.")
               + f" Each time is the median of {result['runs']} runs.\n")
    return {"alt": alt, "machine": machine, "first": "\n".join(first) + "\n", "length": "\n".join(length) + "\n", "lazy": "\n".join(lazy_rows) + "\n"}


def sync(result: dict, check: bool) -> int:
    text = PAGE.read_text(encoding="utf-8")
    found = tables(result)
    alt = found.pop("alt")
    text = re.sub(r'!\[[^\]]*\]\(img/frontend-length\.png\)', lambda _: f'![{alt}](img/frontend-length.png)', text)
    for key, table in found.items():
        start, end = f"<!-- bench:{key}:start -->\n", f"<!-- bench:{key}:end -->"
        if text.count(start) != 1 or text.count(end) != 1:
            print(f"{PAGE} needs one {start.strip()} line and one {end} line")
            return 1
        head, _, rest = text.partition(start)
        text = head + start + table + end + rest.partition(end)[2]
    if check:
        if text != PAGE.read_text(encoding="utf-8"):
            print(f"{PAGE} differs from {RESULT.name}: run python scripts/bench_frontend.py --write")
            return 1
        return 0
    PAGE.write_text(text, encoding="utf-8")
    return 0


def main(argv) -> int:
    if argv not in ([], ["--write"], ["--check"]):
        print(__doc__)
        return 2
    if not argv:
        RESULT.write_text(json.dumps(measure(), indent=1) + "\n", encoding="utf-8")
    return sync(json.loads(RESULT.read_text(encoding="utf-8")), argv == ["--check"])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
