"""Ask the metro analyst a question from the terminal.

  python -m agents.ask "Which 5 stations had the most riders in 2025?"
  python -m agents.ask            (interactive: type questions, empty line to quit)
"""
import sys
from agents.analyst import Analyst


def show(r):
    print("\nAnswer:", r["answer"])
    print("\nSQL used:\n" + (r["sql"] or "-"))
    if r["result"] is not None:
        print("\nData:\n" + r["result"].head(10).to_string(index=False))
    print("\nNumbers verified against the data:", "yes" if r["verified"] else "NO")


if __name__ == "__main__":
    a = Analyst()
    if len(sys.argv) > 1:
        show(a.ask(" ".join(sys.argv[1:]), verbose=True))
    else:
        while (q := input("\nQuestion (empty to quit): ").strip()):
            show(a.ask(q, verbose=True))
