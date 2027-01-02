"""docs/img/frontend-length.png: the process time of phonemize_flat against the length of the text.

    python docs/img/plot_frontend_length.py

The values come from benchmarks/results/frontend.json.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from plot_style import save  # noqa: E402

RESULT = Path(__file__).resolve().parents[2] / "benchmarks" / "results" / "frontend.json"


def lengths() -> dict[str, list[list[float]]]:
    measured = json.loads(RESULT.read_text(encoding="utf-8"))["length"]
    return {name: [[row["chars"], row["ms"]] for row in rows] for name, rows in measured.items()}


def draw(fig, theme, measured):
    ax = fig.subplots()
    for (name, rows), colour in zip(measured.items(), theme["series"]):
        chars, ms = zip(*rows)
        ax.plot(chars, ms, marker="o", color=colour, label=name)
        ax.annotate(f"{ms[-1]:,.0f} ms", (chars[-1], ms[-1]), xytext=(9, 0), textcoords="offset points",
                    va="center", color=theme["text"], fontsize=9)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlim(60, 30000)
    ax.set_xlabel("Characters of English prose (log scale)")
    ax.set_ylabel("Process time in ms (log scale)")
    ax.set_title("Time to phonemize a text")
    ax.legend(loc="upper left")


if __name__ == "__main__":
    save("docs/img/frontend-length", draw, lengths())
