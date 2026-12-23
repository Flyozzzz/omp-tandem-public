"""Reviewers open files beyond the capture, and their verdicts close findings."""

import json
import sqlite3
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
from omp_tandem.findings import FindingStore
from omp_tandem.prompts import INSTRUCTIONS_LIMIT, coordinator_instructions
from omp_tandem.reviews import ReviewRequest


class ReviewerCase(unittest.TestCase):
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
        self.assign(self.review_id)

    def assign(self, review_id):
        """A running independent reviewer of this snapshot, with its real host tools."""
        self.review_id = review_id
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
            **{
                "outcome": "success",
                "summary": "Reviewed",
                "answer": "One caller breaks",
                **fields,
            },
        )

    def complete(self):
        with closing(self.bridge.tasks.connect()) as db, db:
            db.execute(
                "UPDATE tasks SET status='completed' WHERE task_id=?", (self.task_id,)
            )


class RepositoryReadTests(ReviewerCase):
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


class FindingClosureTests(ReviewerCase):
    def setUp(self):
        super().setUp()
        self.finish(
            findings=[
                self.finding("module.py"),
                {**self.finding("module.py"), "title": "Second defect"},
            ]
        )
        self.complete()
        self.first_review = self.review_id
        self.records = self.bridge.findings.list(review_id=self.review_id)
        (self.root / "module.py").write_text(
            "def run(value): return value and value.x\n"
        )
        self.git("commit", "-qam", "fix")

    def capture(self, corrective=None):
        return self.bridge.reviews.create(
            ReviewRequest(
                requirements="No caller may break",
                source="commit",
                commit="HEAD",
                base="HEAD~1",
                corrective=corrective,
            )
        )["review_id"]

    def corrective(self):
        """The second review, declared exactly as carryover proposes it."""
        carried = self.bridge.findings.carryover(self.capture())
        self.assertEqual(carried["total"], 2)
        (group,) = carried["groups"]
        self.assertTrue(all(row["file_changed_since"] for row in group["findings"]))
        self.assign(self.capture(group["corrective"]))

    def verdict(self, record, assessment, **change):
        return {
            "finding_id": record["finding_id"],
            "expected_revision": record["revision"],
            "change": {
                "action": "note",
                "review_id": self.review_id,
                "reason": "The argument is guarded",
                "evidence": ["module.py line 1"],
                "fix_assessment": assessment,
                **change,
            },
        }

    def followup(self):
        return self.bridge.findings.followup(self.review_id, [self.task_id])

    def test_a_verdict_closes_its_finding_in_one_call_and_keeps_the_rest(self):
        self.corrective()
        first, second = self.records
        self.finish(
            finding_updates=[
                self.verdict(first, "holds"),
                self.verdict(second, "incomplete"),
            ]
        )
        with self.assertRaisesRegex(ValueError, "completed task"):
            self.bridge.findings.settle(self.task_id)
        self.assertEqual(self.followup()["next_requests"], [])
        self.complete()
        followup = self.followup()
        self.assertEqual(
            [followup[key] for key in ("declared", "holds", "incomplete")], [2, 1, 1]
        )
        self.assertEqual(followup["without_verdict"], 0)
        (request,) = followup["next_requests"]
        self.assertEqual(
            request["arguments"], {"action": "settle", "task_id": self.task_id}
        )
        result = self.bridge.findings.settle(self.task_id)
        self.assertEqual(
            [item["finding_id"] for item in result["settled"]], [first["finding_id"]]
        )
        self.assertEqual(
            result["skipped"],
            [
                {
                    "finding_id": second["finding_id"],
                    "reason": "reviewer_said_incomplete",
                }
            ],
        )
        closed = self.bridge.findings.get(first["finding_id"])
        self.assertEqual(closed["resolution"], "verified_fixed")
        self.assertEqual(
            [entry["action"] for entry in closed["history"]],
            ["create", "note", "claim_fixed", "verify_fixed"],
        )
        self.assertEqual(closed["history"][-1]["verification_task_id"], self.task_id)
        self.assertEqual(self.bridge.findings.settle(self.task_id)["settled"], [])
        self.assertEqual(self.followup()["next_requests"], [])

    def test_an_unfinished_review_cannot_close_anything(self):
        self.corrective()
        self.finish(
            outcome="partial",
            blockers=["No runtime"],
            finding_updates=[self.verdict(self.records[0], "holds")],
        )
        self.complete()
        self.assertEqual(self.followup()["next_requests"], [])
        with self.assertRaisesRegex(ValueError, "successful structured outcome"):
            self.bridge.findings.settle(self.task_id)
        self.assertEqual(
            self.bridge.findings.get(self.records[0]["finding_id"])["resolution"],
            "open",
        )

    def test_a_finding_that_moved_on_since_the_verdict_is_left_alone(self):
        self.corrective()
        record = self.records[0]
        self.finish(finding_updates=[self.verdict(record, "holds")])
        self.complete()
        self.bridge.findings.update(
            record["finding_id"],
            {
                "action": "note",
                "review_id": self.review_id,
                "reason": "Still reproduces",
            },
            record["revision"] + 1,
        )
        result = self.bridge.findings.settle(self.task_id)
        self.assertEqual(result["settled"], [])
        self.assertEqual(result["skipped"][0]["reason"], "changed_since_the_review")

    def test_a_plain_review_of_the_same_file_points_to_earlier_findings(self):
        self.assign(self.capture())
        self.finish()
        self.complete()
        followup = self.followup()
        self.assertEqual(followup["earlier_open_in_same_files"], 2)
        self.assertEqual(
            followup["next_requests"][0]["arguments"]["action"], "carryover"
        )
        page = self.bridge.findings.carryover(self.review_id, limit=1)
        self.assertEqual(page["next_offset"], 1)

    def test_a_verdict_belongs_to_a_note(self):
        with self.assertRaisesRegex(ValueError, "only valid for note"):
            self.bridge.findings.update(
                self.records[0]["finding_id"],
                self.verdict(self.records[0], "holds", action="claim_fixed")["change"],
                self.records[0]["revision"],
            )


class MixedVersionTests(unittest.TestCase):
    def test_an_older_history_table_gains_the_verdict_and_keeps_its_writers(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "tasks.sqlite3"
            FindingStore(path)
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("ALTER TABLE finding_history DROP COLUMN fix_assessment")
            FindingStore(path)
            FindingStore(path)
            with closing(sqlite3.connect(path)) as db, db:
                # The statement a 3.22.0 server that is still running executes.
                db.execute(
                    "INSERT INTO finding_history "
                    "(finding_id,revision,action,actor,task_id,review_id,reason,evidence_json,"
                    "verification_task_id,validity,resolution,created) "
                    "VALUES ('f',1,'note','worker',NULL,'r','x','[]',NULL,'confirmed','open',1)"
                )
                self.assertEqual(
                    db.execute("SELECT fix_assessment FROM finding_history").fetchall(),
                    [(None,)],
                )


class InstructionBudgetTests(unittest.TestCase):
    def test_everything_a_coordinator_must_know_fits_the_client_limit(self):
        for channels in (False, True):
            text = coordinator_instructions(channels)
            self.assertLessEqual(len(text), INSTRUCTIONS_LIMIT)
        self.assertTrue(coordinator_instructions(False).startswith("No complementary"))
