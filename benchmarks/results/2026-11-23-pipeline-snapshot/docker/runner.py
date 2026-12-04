"""Trusted container entrypoint; never used on the host for repository execution."""

import json
import os
import shutil
import sys
import tempfile
import pytest


class Report:
    def __init__(self):
        self.data = dict(collected=0, passed=0, failed=0, skipped=0, errors=0, nodeids=[])

    def pytest_collection_finish(self, session):
        self.data["collected"] = len(session.items)
        self.data["nodeids"] = [item.nodeid for item in session.items]

    def pytest_collectreport(self, report):
        if report.failed:
            self.data["errors"] += 1

    def pytest_runtest_logreport(self, report):
        if report.skipped:
            self.data["skipped"] += 1
        elif report.when == "call":
            self.data["passed" if report.passed else "failed"] += 1
        elif report.failed:
            self.data["errors"] += 1


workspace = tempfile.mkdtemp(prefix="bugtrace-", dir="/tmp")
shutil.copytree("/repo", workspace, dirs_exist_ok=True, ignore=shutil.ignore_patterns(".git"))
os.chdir(workspace)
sys.path.insert(0, workspace)
plugin = Report()
code = pytest.main([*sys.argv[4:], "-p", "no:cacheprovider", "--override-ini=addopts="], plugins=[plugin])
print("BUGTRACE_REPORT=" + json.dumps(plugin.data), flush=True)
sys.exit(code)
