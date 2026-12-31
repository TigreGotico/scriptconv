import re
from pathlib import Path

import pytest

WORKFLOW = Path(__file__).parents[1] / ".github/workflows/release_workflow.yml"


@pytest.mark.xfail(strict=True, raises=AssertionError, reason="scriptconv#615")
def test_the_merge_of_a_fork_pull_request_gets_a_write_token():
    text = WORKFLOW.read_text(encoding="utf-8")
    assert re.findall(r"^  (pull_request\w*):", text, re.MULTILINE) == ["pull_request_target"]
