"""Composition facade for the project-scoped tandem runtime."""

import time
from contextlib import closing
from pathlib import Path
from uuid import UUID, uuid4

from . import migration
from .artifacts import ArtifactStore
from .automation_budget import AutomationBudget
from .channel import ChannelDelivery
from .context_transfer import ContextTransfer
from .decisions import DecisionService
from .desktop import DesktopQA, DesktopQAConfig
from .diagnostics import Diagnostics
from .findings import FindingStore
from .focus import FocusEngine, FocusPolicy
from .jev_audit import JevAudit
from .jev_client import JevConfig
from .jev_recommend import JevRecommendations
from .model_routing import ModelRouter
from .model_routing_state import RoutingPolicy
from .native_worker import NativeWorker
from .presentation import ResultPresentation
from .project_context import ProjectContextStore
from .receipts import ReceiptStore
from .recovery import RecoveryOverview
from .review_runs import ReviewRuns
from .reviews import ReviewStore
from .runtime_models import ACTIVE, PublishRequest
from .task_contracts import TaskMessages
from .task_interaction import TaskInteraction
from .task_results import TaskResults
from .task_runtime import TaskRuntime
from .task_store import TaskStore, initialize_database
from .team_runs import TeamRuns
from .team_selection import TeamSelection
from .work_access import perform_work, read_work_token
from .work_items import WorkStore
from .workspace import WorkerSlots, resolve_scope


class Bridge:
    def __init__(
        self,
        state_dir: Path,
        executable: str,
        model: str | None,
        *,
        channel_enabled=True,
        webhook_enabled=True,
        webhook_port=0,
        project_root: Path | None = None,
        project_source: str | None = None,
        migrate_legacy=True,
        work_participant="claude",
        work_token_file: Path | None = None,
        jev_config: JevConfig | None = None,
        routing_policy: RoutingPolicy | None = None,
        focus_policy: FocusPolicy | None = None,
        desktop_config: DesktopQAConfig | None = None,
    ):
        jev_config = JevConfig.from_environment() if jev_config is None else jev_config
        self.scope = resolve_scope(state_dir, project_root, source=project_source)
        slots = WorkerSlots(self.scope.base)
        # Identity validation must precede every store that can write to the DB.
        database = initialize_database(self.scope)
        self.artifacts = ArtifactStore(database)
        self.automation = AutomationBudget(database)
        self.projects = ProjectContextStore(database)
        self.transfers = ContextTransfer(self.scope, self.projects, self.artifacts)
        self.channel = ChannelDelivery(
            database,
            enabled=channel_enabled,
            webhook_enabled=webhook_enabled,
            webhook_port=webhook_port,
            project_root=self.scope.root,
        )
        self.desktop = DesktopQA(desktop_config, self.scope.key, self.channel)
        self.migration = (
            migration.migrate_legacy(self.scope, database)
            if migrate_legacy
            else {"status": "disabled"}
        )
        self.tasks = TaskStore(self.scope, self.channel)
        self.reviews = ReviewStore(database, self.scope, self.artifacts)
        self.findings = FindingStore(database)
        self.receipts = ReceiptStore(database)
        self.work_items = WorkStore(database, self.scope)
        if work_participant not in ("claude", "omp"):
            raise ValueError("Work participant must be claude or omp")
        self.work_participant = work_participant
        self.work_token = read_work_token(work_token_file) if work_token_file else None
        if self.work_token:
            self.work_participant = self.work_items.authenticate(self.work_token)[
                "actor"
            ]
        self._work_claims = {}
        self.wake_acknowledgments = {}
        self._wake_acknowledgment = {
            "work_id": None,
            "revision": None,
            "at": None,
            "acknowledged": 0,
            "outcome": "not_attempted",
            "reason": None,
        }
        messages = TaskMessages(self.scope, self.projects, self.reviews)
        self.interaction = TaskInteraction(
            self.tasks,
            self.artifacts,
            self.projects,
            self.findings,
            self.work_items,
            self.reviews,
        )
        self.model_routing = ModelRouter(self.tasks, routing_policy, jev_config)
        self.focus = FocusEngine(
            self.tasks,
            self.projects,
            self.artifacts,
            self.work_items,
            policy=focus_policy,
            config=jev_config,
        )
        self.results = TaskResults(
            self.tasks,
            self.artifacts,
            self.projects,
            self.work_items,
            model_routing=self.model_routing,
            focus=self.focus,
        )
        self.jev = JevAudit(self.tasks, self.artifacts, self.results, jev_config)
        self.jev_recommend = JevRecommendations(self.tasks, jev_config)
        worker = NativeWorker(
            self.tasks,
            self.artifacts,
            self.interaction,
            messages,
            executable,
            work_items=self.work_items,
            model_routing=self.model_routing,
            focus=self.focus,
        )
        self.runtime = TaskRuntime(
            self.tasks,
            worker,
            messages,
            self.artifacts,
            self.projects,
            self.scope,
            slots,
            model,
            model_routing=self.model_routing,
            focus=self.focus,
        )
        self.diagnostics = Diagnostics(self)
        self.review_runs = ReviewRuns(
            self.tasks,
            self.reviews,
            self.start,
            self.view,
            self.reply,
            self.cancel,
            self.channel.owner,
            self.findings,
        )
        self.team_selection = TeamSelection(self.scope, executable, model, jev_config)
        self.team_runs = TeamRuns(
            self.tasks,
            self.scope,
            self.start,
            self.view,
            self.cancel,
            self.team_selection,
            self.channel.owner,
        )
        self.presentation = ResultPresentation(self)
        self.decisions = DecisionService(self)
        self.overview = RecoveryOverview(self)

    def work_observation(self, request):
        from .work_access import observation_token
        from .work_items import WorkCommand

        command = WorkCommand.model_validate(request)
        token = observation_token(
            self.work_items,
            command,
            actor=self.work_participant,
            attempt_token=self.work_token,
            claims=self._work_claims,
        )
        return self.work_items.progress(
            command.work_id,
            actor=self.work_participant,
            attempt_token=token,
            step_id=command.step_id,
        )

    def work(self, request, *, presentation=None):
        result = perform_work(
            self.work_items,
            request,
            actor=self.work_participant,
            attempt_token=self.work_token,
            claims=self._work_claims,
            presentation=presentation,
            origin={"host_owner": self.channel.owner},
        )
        if result.get("work_id") and result.get("revision") is not None:
            acknowledgment = self.channel.store.acknowledge_work(
                self.channel.owner, result["work_id"], result["revision"]
            )
            record = {
                **acknowledgment,
                "work_id": result["work_id"],
                "revision": result["revision"],
                "at": time.time(),
            }
            self.wake_acknowledgments[result["work_id"]] = record
            self._wake_acknowledgment = record
        return result

    def channel_status(self):
        return {
            **self.channel.status(),
            "wake_acknowledgment": dict(self._wake_acknowledgment),
        }

    def start(
        self,
        prompt=None,
        cwd=None,
        mode="analyze",
        conversation_id=None,
        timeout_seconds=None,
        contract=None,
        project_context_id=None,
        question_timeout_seconds=None,
        granted_roots=(),
        execution=None,
        review_id=None,
        review_stage=None,
        reserved_task_id=None,
        review_run_id=None,
        team_run_id=None,
        work_attempt_id=None,
        continuation="resume",
        handoff=None,
        dry_run=False,
    ):
        previous = (
            self.tasks.latest(conversation_id) if conversation_id is not None else None
        )
        if previous is not None:
            if previous.get("team_run_id"):
                raise ValueError(
                    "Team steps cannot be continued outside their run; start a new explicit plan"
                )
            with closing(self.tasks.connect()) as db:
                run_binding = db.execute(
                    "SELECT review_run_id FROM tasks WHERE conversation_id=? "
                    "AND review_run_id IS NOT NULL LIMIT 1",
                    (conversation_id,),
                ).fetchone()
            if run_binding and (
                review_run_id != run_binding["review_run_id"]
                or reserved_task_id is None
            ):
                raise ValueError(
                    "Review run continuation requires its private stage reservation"
                )
            effective_mode = previous["mode"]
            if continuation == "fresh" and previous.get("review_id"):
                raise ValueError(
                    "Snapshot reviews use a new explicit review/corrective capture, "
                    "not a generic conversation handoff"
                )
            effective_review = (
                review_id if review_id is not None else previous.get("review_id")
            )
            effective_stage = review_stage
            if effective_stage is None and effective_review == previous.get(
                "review_id"
            ):
                effective_stage = previous.get("review_stage")
        else:
            effective_mode, effective_review, effective_stage = (
                mode,
                review_id,
                review_stage,
            )
        if effective_review is not None:
            self.reviews.info(effective_review)
            if effective_mode != "think":
                raise ValueError(
                    "Snapshot review requires think mode and the saved-material reader; start a separate work conversation for live edits"
                )
            effective_stage = effective_stage or "independent"
            if effective_stage not in ("independent", "comparison"):
                raise ValueError("review_stage must be independent or comparison")
        elif effective_stage is not None:
            raise ValueError("review_stage requires a review_id")
        # A nested turn belongs to the review run or work attempt that was
        # already admitted, and never spends a second admission. A preflight
        # spends nothing because it starts no worker.
        if not dry_run and review_run_id is None and work_attempt_id is None:
            self.automation.admit("team_step" if team_run_id else "task", str(uuid4()))
        dispatch = self.runtime.preflight if dry_run else self.runtime.start
        return dispatch(
            prompt,
            cwd,
            mode,
            conversation_id,
            timeout_seconds,
            contract,
            project_context_id,
            question_timeout_seconds,
            granted_roots,
            execution=execution,
            review_id=effective_review,
            review_stage=effective_stage,
            reserved_task_id=reserved_task_id,
            review_run_id=review_run_id,
            team_run_id=team_run_id,
            work_attempt_id=work_attempt_id,
            continuation=continuation,
            handoff=handoff,
        )

    def view(self, task_id, details=False, *, refresh=True):
        result = self.results.view(task_id, details, refresh=refresh)
        if result.get("review") and result["status"] not in ACTIVE:
            result["review"]["applicability"] = self.reviews.assess(
                result["review"]["review_id"]
            )
        if result["status"] not in ACTIVE:
            result["receipt"] = self.receipts.status(task_id)
            result["findings"] = self.findings.for_task(task_id)
            result["findings_next_offset"] = (
                50 if len(result["findings"]) == 50 else None
            )
            # Recorded entries on this page, not verified defects. It survives
            # compaction so findings are never mistaken for absent when a result
            # is incomplete and the bodies had to move to a reader.
            result["findings_count"] = len(result["findings"])
        return result

    def recent(self, limit=20):
        return self.results.recent(limit)

    def wait_snapshot(self, task_ids):
        return self.results.wait_snapshot(task_ids)

    def reply(self, task_id, question_id, answer):
        return self.interaction.reply(task_id, question_id, answer)

    def cancel(self, task_id):
        self.tasks.cancel(task_id)
        return self.results.view(task_id)

    def publish(self, conversation_id, name, content, media_type="text/plain"):
        conversation_id = str(UUID(conversation_id))
        # Coordinator and native participants share one publication contract:
        # reserved names are recorded only by the server itself.
        request = PublishRequest(name=name, content=content, media_type=media_type)
        task = self.tasks.latest(conversation_id)
        if task is None:
            raise ValueError("Unknown conversation_id; start a conversation first")
        return self.artifacts.publish(
            conversation_id,
            task["task_id"],
            request.name,
            request.content,
            request.media_type,
        )

    def shutdown(self):
        try:
            self.team_runs.close()
        finally:
            try:
                self.review_runs.close()
            finally:
                self.runtime.shutdown()
