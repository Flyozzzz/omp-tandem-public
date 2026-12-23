"""A reviewer opens committed files beyond the capture instead of ending partial."""

import json
import subprocess
import tempfile
import threading
import time
import unittest
from contextlib import closing
from pathlib import Path
from uuid import uuid4

from omp_rpc import HostToolContext

from omp_tandem.bridge import Bridge
from omp_tandem.prompts import INSTRUCTIONS_LIMIT, coordinator_instructions
from omp_tandem.reviews import ReviewRequest


class RepositoryReadTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        home = Path(temporary.name)
        self.root = home / "project"
        self.root.mkdir()
        self.git("init", "-q")
        self.git("config", "user.email", "review@example.invalid")
        self.git("config", "user.name", "Review")
        (self.root / "caller.py").write_text("import module\nmodule.run(None)\n")
        (self.root / "module.py").write_text("def run(value): ...\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        (self.root / "module.py").write_text("def run(value): return value.x\n")
        self.git("commit", "-qam", "change")
        self.bridge = Bridge(
            home / "state", "unused", "local/peer", project_root=self.root
        )
        self.addCleanup(self.bridge.shutdown)
        self.review_id = self.bridge.reviews.create(
            ReviewRequest(
                requirements="No caller may break",
                source="commit",
                commit="HEAD",
                base="HEAD~1",
            )
        )["review_id"]
        self.task_id, self.conversation_id = str(uuid4()), str(uuid4())
        lease = self.bridge.tasks.lock(self.conversation_id)
        self.addCleanup(lease.close)
        now = time.time()
        with closing(self.bridge.tasks.connect()) as db, db:
            db.execute(
                "INSERT INTO tasks(task_id,conversation_id,created,updated,cwd,mode,model,"
                "prompt,status,deadline,review_id,review_stage) "
                "VALUES (?,?,?,?,?,'think','unused','Review','running',?,?,'independent')",
                (
                    self.task_id,
                    self.conversation_id,
                    now,
                    now,
                    str(self.root),
                    now + 60,
                    self.review_id,
                ),
            )
        self.tools = {
            tool.name: tool
            for tool in self.bridge.runtime.worker.worker_tools(
                self.bridge.tasks.get(self.task_id)
            )
        }

    def git(self, *args):
        subprocess.run(
            ["git", "-c", "core.hooksPath=/dev/null", *args],
            cwd=self.root,
            check=True,
            capture_output=True,
            timeout=15,
        )

    def call(self, name, **arguments):
        tool = self.tools[name]
        context = HostToolContext("review", threading.Event(), lambda _: None)
        return tool.execute(tool.parse_params(arguments), context)

    def ask(self, *paths):
        return json.loads(
            self.call(
                "tandem_ask",
                question="Need context",
                context=json.dumps({"requested_paths": list(paths)}),
            )
        )

    def finding(self, path):
        return {
            "title": "Caller passes None",
            "description": "run() dereferences its argument",
            "location": {"path": path, "start_line": 2},
            "reproduction_conditions": ["Import caller"],
            "evidence": ["caller.py line 2"],
            "reason": "The changed function rejects None",
            "validity": "confirmed",
        }

    def finish(self, **fields):
        return self.call(
            "tandem_finish",
            outcome="success",
            summary="Reviewed",
            answer="One caller breaks",
            **fields,
        )

    def test_a_readable_file_is_offered_and_the_review_can_still_succeed(self):
        answer = self.ask("caller.py", "generated/schema.py")
        self.assertEqual(answer["readable_now"], ["caller.py"])
        self.assertEqual(answer["not_readable"], ["generated/schema.py"])
        page = json.loads(
            self.call("tandem_review_read", section="repository", path="caller.py")
        )
        self.assertIn("module.run(None)", page["content"])
        self.finish(findings=[self.finding("caller.py")])
        saved = self.bridge.tasks.get(self.task_id)
        self.assertEqual(json.loads(saved["report_json"])["outcome"], "success")
        self.assertEqual(
            self.bridge.reviews.info(self.review_id)["repository_reads"], ["caller.py"]
        )

    def test_material_outside_the_commit_still_closes_the_stage(self):
        answer = self.ask("generated/schema.py")
        self.assertTrue(answer["clarification_requires_new_snapshot"])
        with self.assertRaisesRegex(ValueError, "blocked or partial"):
            self.finish()

    def test_asking_again_for_a_file_already_read_is_a_real_request(self):
        self.call("tandem_review_read", section="repository", path="caller.py")
        self.assertTrue(self.ask("caller.py")["clarification_requires_new_snapshot"])

    def test_a_finding_needs_a_file_the_reviewer_actually_opened(self):
        with self.assertRaisesRegex(ValueError, "outside the captured"):
            self.finish(findings=[self.finding("caller.py")])


class InstructionBudgetTests(unittest.TestCase):
    def test_everything_a_coordinator_must_know_fits_the_client_limit(self):
        for channels in (False, True):
            text = coordinator_instructions(channels)
            self.assertLessEqual(len(text), INSTRUCTIONS_LIMIT)
        self.assertTrue(coordinator_instructions(False).startswith("No complementary"))
