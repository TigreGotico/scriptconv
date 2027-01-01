import re
from pathlib import Path

WORKFLOW = Path(__file__).parents[1] / ".github/workflows/release_workflow.yml"


def test_the_merge_of_a_fork_pull_request_gets_a_write_token():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert re.findall(r"^  (pull_request\w*):", text, re.MULTILINE) == ["pull_request_target"]
