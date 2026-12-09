"""A refused data-branch push must fail loudly (Dec 9 2026: a 243 MB export made GitHub reject the push
while the run stayed green and no issue opened)."""
import importlib.util

from lmm.core import REPO_ROOT

spec = importlib.util.spec_from_file_location("alert", REPO_ROOT / "scripts" / "alert.py")
alert = importlib.util.module_from_spec(spec)
spec.loader.exec_module(alert)


def test_push_error_leads_the_issue():
    report = {"status": "failed", "gate": "passed",
              "push_error": "remote: error: File public/v1/x.json is 243.27 MB; this exceeds GitHub's file size limit"}
    title, body, signature = alert.describe(report)
    assert title.startswith("Data pipeline failed: data push rejected")
    assert body.startswith("**Data push rejected: nothing was published.**") and "243.27 MB" in body
    assert signature


def test_no_push_error_no_mention():
    title, body, _ = alert.describe({"status": "degraded", "gate": "passed"})
    assert "push" not in title + body
