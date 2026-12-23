"""MCP tool surface and client-granted workspace access."""

# Eager annotations preserve model types in FastMCP's Context-injection wrappers.
import asyncio
from contextlib import asynccontextmanager
from typing import Annotated, Literal

from anyio import CancelScope
from fastmcp import Context
from pydantic import Field

from .binding import BridgeBinding, RuntimeOptions
from .bridge import Bridge
from .channel import ChannelFastMCP
from .decisions import DecisionRequest
from .desktop import DesktopRequest
from .errors import ProtocolError, require_fields
from .execution import ExecutionOptions, profile_catalog
from .findings import FindingChange, FindingDraft
from .jev_recommend import JevRecommendationRequest
from .models import ArtifactInfo, ConversationHandoff, TaskContract, TurnContract
from .observation import MAX_WAIT_SECONDS, Observation
from .presentation import MAX_READ_BYTES
from .project_context import ContextReadRequest, ProjectContext, read_task_context
from .prompts import coordinator_instructions
from .reviews import PublicationBusy, ReviewRequest, publication_lock
from .runtime_identity import register_schemas, runtime_identity
from .runtime_models import ACTIVE, Mode, TaskSummary
from .team_models import TeamAssignment, TeamPlan
from .team_presentation import TeamPresentation
from .team_runs import ACTIVE_TEAM
from .work_items import WorkCommand, WorkPresentation
from .workspace import client_root_paths


async def granted_roots(ctx: Context):
    params = ctx.session.client_params
    if params is None or params.capabilities.roots is None:
        return ()
    # Re-read grants on each new turn, including after a client revokes a root.
    async with asyncio.timeout(5):
        return client_root_paths(await ctx.list_roots())


def _review_seen(bridge, observations):
    # Notification acknowledgements must not turn a responsive status/cancel
    # into a wait behind snapshot publication. Later observations can ack again.
    try:
        with publication_lock(bridge.reviews.scope, blocking=False):
            for task_id, status, question_id in observations:
                bridge.channel.seen(task_id, status, question_id)
    except PublicationBusy:
        pass


def build_server(configuration: Bridge | RuntimeOptions):
    runtime = BridgeBinding(configuration)
    channels_enabled = (
        configuration.channel.enabled
        if isinstance(configuration, Bridge)
        else configuration.channel_enabled
    )
    restricted_work = bool(
        configuration.work_token
        if isinstance(configuration, Bridge)
        else configuration.work_token_file
    )

    @asynccontextmanager
    async def lifespan(_server):
        await runtime.start()
        tools = await _server.get_tools()
        register_schemas("mcp", {name: tool.parameters for name, tool in tools.items()})
        try:
            yield {}
        finally:
            # FastMCP cancels its transport scope before exiting this lifespan.
            # Finish cleanup before returning ownership of the project directory.
            with CancelScope(shield=True):
                await runtime.close()

    mcp = ChannelFastMCP(
        "omp-tandem",
        version=runtime_identity()["package_version"],
        instructions=coordinator_instructions(channels_enabled),
        lifespan=lifespan,
        binding=runtime,
    )

    @mcp.tool()
    async def tandem_work(
        request: WorkCommand,
        ctx: Context,
        wait_seconds: Annotated[int, Field(ge=0, le=MAX_WAIT_SECONDS)] = 0,
        after_revision: Annotated[int | None, Field(ge=0)] = None,
        view: Literal["summary", "plan", "step", "full"] = "summary",
        format: Literal["json", "markdown"] = "json",
        limit: Annotated[int, Field(ge=1, le=200)] = 50,
        cursor: str | None = None,
        include_snapshots: bool = False,
        section: str | None = None,
    ) -> dict:
        """Maintain one durable shared task and its role-bound checklist.

        To create, send action="create", expected_revision=0, a unique operation_id,
        and plan; omit work_id. The plan must have one final integration step that
        depends directly or transitively on every other step, including investigations.
        For later mutations, get the card first and use its current revision as
        expected_revision. Use a new operation_id for a new or corrected request;
        reuse an ID only for an exact retry. list/get/history need no operation_id.
        Plan agreement, worker submission and independent acceptance are separate.
        Progress defaults to a bounded summary. Follow returned section/cursor
        pointers for omitted material; choose plan/step/full only when needed.
        Waiting observes committed changes, not permission to start an agent.
        Give after_revision the revision you last read: a card already past it returns at
        once instead of waiting for the next change. It is an observation baseline, never
        expected_revision, a claim, or permission to replay work.
        Autonomous grants and uncertain-attempt reconciliation are operator CLI actions.
        """
        bridge = await runtime.get(ctx)
        if not restricted_work:
            await bridge.channel.bind(ctx)
        options = WorkPresentation(
            view=view,
            format=format,
            limit=limit,
            cursor=cursor,
            include_snapshots=include_snapshots,
            section=section,
        )
        observation, reason = Observation(wait_seconds), None
        if after_revision is not None and not (
            wait_seconds and request.action == "get" and request.work_id
        ):
            raise ValueError(
                "after_revision only qualifies a waiting get of one work_id"
            )
        if wait_seconds and request.action == "get" and request.work_id:
            # The read is authorized before the baseline is compared, so an
            # observation baseline can never disclose a card this seat cannot read.
            state = await asyncio.to_thread(bridge.work_observation, request)
            observation.observed()
            if after_revision is not None:
                if after_revision > state["revision"]:
                    raise ValueError(
                        f"after_revision {after_revision} is ahead of the current "
                        f"revision {state['revision']}; reread the card"
                    )
                if after_revision < state["revision"]:
                    reason = "revision_changed"
            while reason is None and not observation.expired:
                await observation.pause()
                observed = await asyncio.to_thread(bridge.work_observation, request)
                observation.observed()
                if observed != state:
                    reason = "revision_changed"
            reason = reason or "deadline_elapsed"
        result = await asyncio.to_thread(bridge.work, request, presentation=options)
        # Each session observes the same durable card; channel delivery only hints.
        result["delivery"] = bridge.channel.delivery
        result["delivery_instructions"] = (
            "Read current shared-task state after a wake. Use bounded tandem_work get "
            "waiting when idle; do not replay claims or launches. Explicit pause remains sticky."
        )
        return result if reason is None else observation.record(result, reason)

    if restricted_work:

        @mcp.tool()
        async def tandem_review_read(
            ctx: Context,
            section: Literal[
                "manifest",
                "requirements",
                "criteria",
                "diff",
                "selected",
                "base",
                "staged",
                "checks",
                "repository",
                "author",
            ] = "manifest",
            path: str | None = None,
            offset: Annotated[int, Field(ge=0)] = 0,
            limit: Annotated[int, Field(ge=1, le=50000)] = 16000,
        ) -> dict:
            """Read the immutable snapshot pinned to this review attempt, never live files.

            section=repository reads any other committed file of the reviewed commit, or
            lists a directory; use it before reporting missing context.
            The author section opens only after the attempt's independent report was
            recorded and comparison was opened through tandem_work; the stage is taken
            from the stored attempt, not from a request argument.
            """
            bridge = await runtime.get(ctx)
            attempt = await asyncio.to_thread(
                bridge.work_items.authenticate, bridge.work_token
            )
            review_id = attempt.get("review_id")
            if attempt.get("kind") != "review" or not review_id:
                raise ValueError("This attempt has no pinned review snapshot")
            reveal = bool(attempt.get("comparison_opened_at"))
            return await asyncio.to_thread(
                bridge.reviews.read,
                review_id,
                section=section,
                path=path,
                offset=offset,
                limit=limit,
                reveal_author=reveal,
            )

        return mcp

    @mcp.tool()
    async def tandem_read_result(
        target: Literal["task", "review_run"],
        identifier: str,
        section: Literal[
            "result", "answer", "report", "contract", "independent", "comparison"
        ],
        ctx: Context,
        offset_bytes: Annotated[int, Field(ge=0)] = 0,
        max_bytes: Annotated[int, Field(ge=4, le=MAX_READ_BYTES)] = MAX_READ_BYTES,
        expected_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")] | None = None,
    ) -> dict:
        """Recover a complete task or review section through digest-bound UTF-8 pages.

        Follow the returned next_request unchanged and concatenate content before
        decoding a JSON section. A stale digest requires a new read, never combining
        pages from different observations. Reads do not rerun, accept or apply work.
        """
        bridge = await runtime.get(ctx)
        return await asyncio.to_thread(
            bridge.presentation.read,
            target,
            identifier,
            section,
            offset_bytes=offset_bytes,
            max_bytes=max_bytes,
            expected_sha256=expected_sha256,
        )

    @mcp.tool()
    async def tandem_overview(
        ctx: Context,
        limit: Annotated[int, Field(ge=1, le=100)] = 20,
        cursor: Annotated[str, Field(max_length=2048)] | None = None,
    ) -> dict:
        """Read this project's paged inbox of questions, results and recovery needs.

        Follow exact reader descriptors for complete evidence. This observation
        never acquires a claim, grants permission, reconciles or restarts execution.
        """
        bridge = await runtime.get(ctx)
        return await asyncio.to_thread(bridge.overview.get, limit=limit, cursor=cursor)

    @mcp.tool()
    async def tandem_decision(request: DecisionRequest, ctx: Context) -> dict:
        """Record and answer a pending clarification against an explicitly pinned brief.

        Policy is opt-in. Prepare returns a read-only coordination consultation,
        never starts it. Record its source-backed basis before reply. Approval,
        scope, cost, irreversible effects and contradictions remain with the user.
        Source identity and quotes are checked, not semantic entailment. Independent
        review requires recapture, and expired questions cannot be answered.
        """
        bridge = await runtime.get(ctx)
        return await asyncio.to_thread(bridge.decisions.perform, request)

    @mcp.tool()
    async def tandem_team(
        ctx: Context,
        action: Literal[
            "models", "start", "status", "list", "assign", "cancel", "read"
        ],
        request_key: str | None = None,
        plan: TeamPlan | None = None,
        run_id: str | None = None,
        assignments: dict[str, TeamAssignment] | None = None,
        wait_seconds: Annotated[int | None, Field(ge=0, le=MAX_WAIT_SECONDS)] = None,
        details: bool = False,
        limit: Annotated[int, Field(ge=1, le=100)] = 20,
        section: Literal["run", "plan", "selection", "step"] | None = None,
        step_id: str | None = None,
        offset_bytes: Annotated[int, Field(ge=0)] = 0,
        max_bytes: Annotated[int, Field(ge=4, le=MAX_READ_BYTES)] = MAX_READ_BYTES,
        expected_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")] | None = None,
        cursor: Annotated[str, Field(max_length=2048)] | None = None,
    ) -> dict:
        """Run a bounded team for development, research, analysis or review.

        models reads only OMP-available openai-codex subscription models, excluding
        OpenRouter, ordinary OpenAI API and other providers, without a model turn. start
        requires a stable request_key and a complete plan with one final integration
        step. Independent steps run concurrently; declared file conflicts serialize.
        Work requires plan.allow_work; this is a live workspace, NOT an OS sandbox.
        The whole run owns one deadline and stops with its MCP owner, not detached.
        Auto selection uses Jev when configured, exporting goal/title summaries and
        public model facts only. Choose a model/thinking pair per step; explicit
        model and thinking choices win. Unassigned actionable steps are returned as
        pending_models, even while assigned workers run. Read selection for frozen
        eligible pairs, consult the OMP partner, compare once, then assign exactly
        every current pending step's model, thinking and reason. Never ask the user
        to route routine subtasks or invent model/reasoning availability.
        status observes the same run; never start again to wait. Worker questions use
        tandem_reply(task_id, question_id, answer). Cancel stops pending and active
        steps. Partial evidence unlocks only an explicitly opted-in read-only final
        synthesis. Completed reports are claims, not independent acceptance.
        Every response is bounded, including details. Follow readers for complete
        plan, selection, run errors, questions and structured results. read returns
        digest-bound UTF-8 byte pages; send next_request unchanged. models returns
        UTF-8 catalog pages from one immutable metadata observation; cursor pages
        never probe again. list has complete cursor continuation over run metadata.
        """
        bridge = await runtime.get(ctx)
        await bridge.channel.bind(ctx)
        presentation = TeamPresentation(bridge.tasks, bridge.team_runs)
        if action != "read" and (
            section is not None
            or step_id is not None
            or offset_bytes
            or expected_sha256 is not None
        ):
            raise ValueError("Section and digest paging fields are only valid for read")
        if cursor is not None and action not in ("models", "list"):
            raise ValueError("cursor is only valid for models/list")
        if action in ("models", "list"):
            if any(
                value is not None for value in (request_key, plan, run_id, assignments)
            ):
                raise ValueError("models/list do not accept run or creation fields")
            if action == "models":
                return await asyncio.to_thread(
                    presentation.models,
                    bridge.channel,
                    cursor=cursor,
                    max_bytes=max_bytes,
                )
            return await asyncio.to_thread(
                presentation.recent, bridge.channel, limit=limit, cursor=cursor
            )
        if action == "start":
            require_fields(action, {"request_key": request_key, "plan": plan})
            if run_id is not None or assignments is not None:
                raise ProtocolError(
                    "unexpected_fields",
                    "start does not accept run_id or assignments",
                    fields=("run_id", "assignments"),
                    allowed_fix="Start a new logical run with its plan and request_key, or inspect the existing run by run_id.",
                )
            result = await asyncio.to_thread(bridge.team_runs.start, request_key, plan)
            return presentation.present(result, bridge.channel, details=details)
        require_fields(
            action,
            {"run_id": run_id},
            next_request={"tool": "tandem_team", "arguments": {"action": "list"}},
        )
        if plan is not None or request_key is not None:
            raise ProtocolError(
                "unexpected_fields",
                "Existing-run operations do not accept creation fields",
                fields=("plan", "request_key"),
                allowed_fix="Use the existing run_id; do not start a replacement run to observe it.",
            )
        if action == "read":
            require_fields(action, {"section": section})
            if assignments is not None:
                raise ProtocolError(
                    "unexpected_fields",
                    "read does not accept assignments",
                    fields=("assignments",),
                    allowed_fix="Follow the current reader request without mutation fields.",
                )
            return await asyncio.to_thread(
                presentation.read,
                run_id,
                section,
                bridge.channel,
                step_id=step_id,
                offset_bytes=offset_bytes,
                max_bytes=max_bytes,
                expected_sha256=expected_sha256,
            )
        if action == "assign":
            require_fields(
                action,
                {"assignments": assignments or None},
                next_request={
                    "tool": "tandem_team",
                    "arguments": {
                        "action": "read",
                        "run_id": run_id,
                        "section": "selection",
                    },
                },
            )
            result = await asyncio.to_thread(
                bridge.team_runs.assign,
                run_id,
                {
                    key: value.model_dump(mode="json")
                    for key, value in assignments.items()
                },
            )
            return presentation.present(result, bridge.channel, details=details)
        if assignments is not None:
            raise ValueError("Model assignments are only valid for assign")
        if action == "cancel":
            result = await asyncio.to_thread(bridge.team_runs.cancel, run_id)
            return presentation.present(result, bridge.channel, details=details)
        if wait_seconds is None:
            wait_seconds = MAX_WAIT_SECONDS if action == "status" else 25
        observation = Observation(wait_seconds)
        while True:
            state = await asyncio.to_thread(bridge.team_runs.observation, run_id)
            observation.observed()
            if not (
                state["questions"]
                or state["pending_models"]
                or state["status"] not in ACTIVE_TEAM
                or observation.expired
            ):
                await observation.pause()
                continue
            result = await asyncio.to_thread(bridge.team_runs.view, run_id, details)
            observation.observed()
            # The full view may follow a concurrent answer, assignment or completion.
            # Resolve the reason from that final observation, not the earlier trigger.
            if any(item["action"] == "reply" for item in result.get("actions", [])):
                reason = "question"
            elif result.get("pending_models"):
                reason = "model_agreement"
            elif result["status"] not in ACTIVE_TEAM:
                reason = "terminal"
            elif observation.expired:
                reason = "deadline_elapsed"
            else:
                await observation.pause()
                continue
            break
        for step in result.get("steps", []):
            if step.get("task_id"):
                question = step.get("question") or {}
                bridge.channel.seen(
                    step["task_id"], step["status"], question.get("question_id")
                )
        observation.record(result, reason)
        return presentation.present(result, bridge.channel, details=details)

    @mcp.tool()
    async def tandem_desktop(request: DesktopRequest, ctx: Context) -> dict | list:
        """Hand off live UI tests to an already authorized desktop client.

        The operator configures the external desktop-qa queue; the bound project
        selects its scope. This tool neither launches a model nor grants GUI access.
        Submit uses a stable request_id. An available native GUI worker calls next
        with worker_id, a fresh claim_id and exact eligible apps; wait_seconds=null
        holds the MCP call until work arrives without model polling. Only execute=true
        authorizes the returned claim, within the user's existing test permissions.
        Repeated/lost claims never authorize replay. Finish requires its claim_token
        and a real passed/failed/blocked report. Cancel requires job_id and a nonblank
        reason and only retires queued work before execution; running and completed
        tests cannot be cancelled. Cancelled is an administrative record, not a GUI
        result. Get waits for the result by default; wait_seconds=0 peeks.
        Claude Channels can announce terminal results when confirmed. Host tool
        timeouts still apply; keep the desktop session open, do not promise auto-wake.
        """
        bridge = await runtime.get(ctx)
        await bridge.channel.bind(ctx)
        return await bridge.desktop.perform(request)

    @mcp.tool()
    async def tandem_scope(ctx: Context) -> dict:
        """Inspect the immutable project boundary and available computation profile defaults.

        Separate launch folders have separate data even with one user-wide MCP registration.
        Additional client-granted directories permit working there, not reading their MCP history.
        This is data isolation, not an OS filesystem sandbox. execution_profiles describes defaults,
        not effective/actual settings after overrides; deep means more time, not higher thinking.
        """
        bridge = await runtime.get(ctx)
        return bridge.channel.decorate(
            {
                **bridge.scope.info(),
                "migration": bridge.migration,
                "execution_profiles": profile_catalog(),
                "runtime_identity": runtime_identity(),
                "host_owner": bridge.channel.owner,
                "jev_audit": bridge.jev.status(),
                "jev_recommend": bridge.jev_recommend.status(),
                "model_routing": bridge.model_routing.status(),
                "focus": bridge.focus.status(),
                "team": {
                    "available": True,
                    "max_parallel": 3,
                    "max_requested_parallel": 4,
                    "coordination_slots": 1,
                    "max_steps": 16,
                    "lifecycle": "mcp_owner",
                    "model_selection": bridge.team_selection.status(),
                    "os_sandbox": False,
                },
                "review_checks": {
                    "available": True,
                    "policy": "supervisor_checks_v1",
                    "requires_operator_authorization": True,
                    "reviewer_shell": False,
                    "os_sandbox": False,
                    "executor": "docker",
                    "process_boundary": "docker_pid_namespace",
                    "requires_local_engine": True,
                    "requires_pinned_image": True,
                    "default_network": "none",
                },
                "capacity": bridge.runtime.slots.capacity(),
                "result_delivery": {
                    "max_response_bytes": 16384,
                    "reader": "tandem_read_result",
                    "complete_recovery": "digest-bound UTF-8 pages",
                },
                "overview": {"available": True, "tool": "tandem_overview"},
                "decisions": {
                    "available": True,
                    "tool": "tandem_decision",
                    "requires_pinned_policy": True,
                    "semantic_entailment": "not_verified",
                    "grants_permissions": False,
                },
            }
        )

    @mcp.tool()
    async def tandem_context_read(
        task_id: str,
        ctx: Context,
        pointer: str = "",
        offset_bytes: Annotated[int, Field(ge=0)] = 0,
        max_bytes: Annotated[int, Field(ge=4, le=16384)] = 8192,
        view: Literal["raw", "focused"] = "raw",
    ) -> dict:
        """Page omitted product data from this task's immutable pinned snapshot.

        Follow capsule pointers rather than repeatedly loading the whole product.
        This does not select another context, read files, or grant execution rights.
        Independent review uses its pinned review reader instead.
        Focused view is optional, task-bound, nonexhaustive and export-consented;
        mixed/required context retains the raw view. Raw paging remains unchanged.
        """
        bridge = await runtime.get(ctx)
        task = await asyncio.to_thread(bridge.tasks.get, task_id, refresh=False)
        if bridge.interaction._independent(task_id, task):
            raise ValueError(
                "Independent review reads declared context through tandem_review_read; "
                "generic product-context expansion is withheld"
            )
        request = ContextReadRequest(
            pointer=pointer, offset_bytes=offset_bytes, max_bytes=max_bytes, view=view
        )
        if view == "focused":
            return await asyncio.to_thread(
                bridge.runtime.worker._read_context, task_id, request
            )
        return await asyncio.to_thread(
            read_task_context, task, bridge.projects, request
        )

    @mcp.tool()
    async def tandem_audit(
        task_id: str,
        ctx: Context,
        offset: Annotated[int, Field(ge=0)] = 0,
        limit: Annotated[int, Field(ge=1, le=10)] = 5,
        preview: bool = False,
        expected_input_sha256: Annotated[
            str | None, Field(pattern=r"^[0-9a-f]{64}$")
        ] = None,
    ) -> dict:
        """Explicitly ask Jev about gaps in a completed task's reported evidence.

        preview=true shows the exact bounded export without a key, network call or
        reservation. Sending requires operator opt-in and an OpenRouter key.
        expected_input_sha256 refuses changed input before sending. The request
        includes selected criteria, goal, report prose and check descriptions.
        No source files, commands, task context, artifact bodies or history are read
        for export; report prose itself may still contain sensitive information.
        Advice is not verification, acceptance, a finding or permission to act.
        Ordinary results and waiting never call Jev. Exact repeated pages reuse the
        saved attempt, including failures; changed/overlapping pages may incur cost.
        No automatic retry after a timeout, cancellation or unresolved attempt.
        """
        bridge = await runtime.get(ctx)
        return await bridge.jev.audit(
            task_id,
            offset=offset,
            limit=limit,
            preview=preview,
            expected_input_sha256=expected_input_sha256,
        )

    @mcp.tool()
    async def tandem_recommend(
        request: JevRecommendationRequest,
        ctx: Context,
        preview: bool = True,
        expected_input_sha256: Annotated[
            str | None, Field(pattern=r"^[0-9a-f]{64}$")
        ] = None,
    ) -> dict:
        """Suggest one skill or review direction from an explicit small candidate list.

        Coordinator-only advisory operation, available before any task exists.
        No skill discovery, file/context/history reads, launches or permission changes.
        Preview is the default: exact bounded payload without a key or provider call.
        Sending needs separate recommendation enablement, an OpenRouter key,
        preview=false and the approved preview's matching expected_input_sha256.
        The hash binds input; it does not establish human approval. Supplied goal
        and candidate descriptions may contain secrets; this is not redaction.
        Send retains the exact request and result/failure in this project's journal.
        Exact duplicates reuse the attempt; uncertainty never authorizes replay.
        Candidate, none and unclear are distinct from provider/protocol failure.
        Advice and confidence never authorize execution or alter required checks.
        Do not inject this advice into an independent snapshot-review stage.
        """
        bridge = await runtime.get(ctx)
        return await bridge.jev_recommend.recommend(
            request,
            preview=preview,
            expected_input_sha256=expected_input_sha256,
        )

    @mcp.tool()
    async def tandem_start(
        cwd: str,
        ctx: Context,
        prompt: str | None = None,
        contract: TaskContract | None = None,
        mode: Mode = "analyze",
        timeout_seconds: Annotated[int | None, Field(ge=1, le=7200)] = None,
        project_context_id: str | None = None,
        question_timeout_seconds: Annotated[int, Field(ge=1, le=1800)] = 300,
        execution: ExecutionOptions | None = None,
        review_id: str | None = None,
        review_stage: Literal["independent", "comparison"] | None = None,
        preflight: bool = False,
    ) -> dict:
        """Start a task with exactly one of prompt or structured contract. Returns immediately.

        Base constraints/owned files stay fixed; each follow-up has a new goal and criteria.
        project_context_id pins product rules/decisions. Only the coordinator sets question timeout.
        Think: collaboration; analyze: read/search; work: edits/shell, NOT sandboxed.
        Use preflight=true to inspect admission without launching a worker. Structured
        requirements declare exact entry/boundary paths and shell/write needs;
        verification declares the agreed check ladder, never permission to execute it.
        """
        bridge = await runtime.get(ctx)
        if not preflight:
            await bridge.channel.bind(ctx)
        result = await asyncio.to_thread(
            bridge.start,
            prompt,
            cwd,
            mode,
            timeout_seconds=timeout_seconds,
            contract=contract,
            project_context_id=project_context_id,
            question_timeout_seconds=question_timeout_seconds,
            granted_roots=await granted_roots(ctx),
            execution=execution,
            review_id=review_id,
            review_stage=review_stage,
            dry_run=preflight,
        )
        if preflight:
            return {**result, "runtime_identity": runtime_identity()}
        return bridge.presentation.task(result)

    @mcp.tool()
    async def tandem_continue(
        conversation_id: str,
        ctx: Context,
        prompt: str | None = None,
        contract: TurnContract | None = None,
        timeout_seconds: Annotated[int | None, Field(ge=1, le=7200)] = None,
        project_context_id: str | None = None,
        question_timeout_seconds: Annotated[int | None, Field(ge=1, le=1800)] = None,
        execution: ExecutionOptions | None = None,
        review_id: str | None = None,
        review_stage: Literal["independent", "comparison"] | None = None,
        continuation: Literal["resume", "fresh"] = "resume",
        handoff: ConversationHandoff | None = None,
        preflight: bool = False,
    ) -> dict:
        """Start a NEW current goal after completion; supply exactly one of prompt or turn contract.

        History/base policy/mode/cwd persist, but old goals/acceptance do not. The product snapshot
        stays pinned unless explicitly changed to another revision of the same project.
        Question timeout is inherited unless explicitly set here. For waiting_input use tandem_reply.
        continuation=fresh requires an explicit handoff and starts a new context without
        replaying native history or transferring claims/grants. The source remains intact.
        Use preflight=true to inspect the same admission without a model or worker.
        """
        bridge = await runtime.get(ctx)
        if not preflight:
            await bridge.channel.bind(ctx)
        result = await asyncio.to_thread(
            bridge.start,
            prompt,
            conversation_id=conversation_id,
            timeout_seconds=timeout_seconds,
            contract=contract,
            project_context_id=project_context_id,
            question_timeout_seconds=question_timeout_seconds,
            granted_roots=await granted_roots(ctx),
            execution=execution,
            review_id=review_id,
            review_stage=review_stage,
            continuation=continuation,
            handoff=handoff,
            dry_run=preflight,
        )
        if preflight:
            return {**result, "runtime_identity": runtime_identity()}
        return bridge.presentation.task(result)

    @mcp.tool()
    async def tandem_result(
        task_id: str,
        ctx: Context,
        wait_seconds: Annotated[
            int, Field(ge=0, le=MAX_WAIT_SECONDS)
        ] = MAX_WAIT_SECONDS,
        details: bool = False,
        wait_mode: Literal["auto", "bounded"] = "bounded",
    ) -> dict:
        """Wait for the actual answer or a question, with a bounded response.

        Default: one bounded wait up to 1200 seconds. Questions and completion return
        earlier. Use wait_seconds=0 for one observation, or wait_mode="auto" while
        doing complementary work. A client's background handoff is not a failed
        launch: retain that handle rather than starting another wait or worker.
        Completion is not acceptance. details=true adds bounded report metadata;
        follow readers/next_request for complete answer, report and contract.
        """
        bridge = await runtime.get(ctx)
        await bridge.channel.bind(ctx)
        observation = Observation(wait_seconds, wait_mode)
        while True:
            task = await asyncio.to_thread(bridge.tasks.get, task_id)
            observation.observed()
            if task["status"] == "waiting_input":
                reason = "question"
            elif task["status"] not in ACTIVE:
                reason = "terminal"
            elif observation.follows_delivery and bridge.channel.can_await([task_id]):
                reason = "event_delivery_available"
            elif observation.expired:
                reason = "deadline_elapsed"
            else:
                await observation.pause()
                continue
            result = await asyncio.to_thread(bridge.view, task_id, True)
            # A task that ends while the response is being built has ended; the
            # predicate that released the wait must not outrank what was read.
            if result["status"] == "waiting_input":
                reason = "question"
            elif result["status"] not in ACTIVE:
                reason = "terminal"
            await asyncio.to_thread(
                bridge.channel.seen,
                task_id,
                result["status"],
                result.get("question", {}).get("question_id"),
            )
            return bridge.presentation.task(
                observation.record(result, reason), details=details
            )

    @mcp.tool()
    async def tandem_reply(
        task_id: str, question_id: str, answer: str, ctx: Context
    ) -> dict:
        """Answer exactly the pending clarification, resuming the same worker. Expired/stale IDs fail.

        Duplicate identical answers are idempotent; different second answers are rejected.
        """
        bridge = await runtime.get(ctx)
        await bridge.channel.bind(ctx)
        result = await asyncio.to_thread(bridge.reply, task_id, question_id, answer)
        await asyncio.to_thread(
            bridge.channel.seen, task_id, "waiting_input", question_id
        )
        return bridge.presentation.task(result)

    @mcp.tool()
    async def tandem_cancel(task_id: str, ctx: Context) -> dict:
        """Stop a task, including while it waits for clarification. Does not undo edits."""
        bridge = await runtime.get(ctx)
        await bridge.channel.bind(ctx)
        return bridge.presentation.task(await asyncio.to_thread(bridge.cancel, task_id))

    @mcp.tool()
    async def tandem_list(
        ctx: Context,
        limit: Annotated[int, Field(ge=1, le=100)] = 20,
    ) -> list[TaskSummary]:
        """List recent task/conversation IDs, statuses, outcomes and next actions without large bodies."""
        bridge = await runtime.get(ctx)
        return await asyncio.to_thread(bridge.recent, limit)

    @mcp.tool()
    async def tandem_publish_artifact(
        conversation_id: str,
        name: str,
        content: str,
        ctx: Context,
        media_type: Literal[
            "text/plain", "text/markdown", "application/json"
        ] = "text/plain",
    ) -> ArtifactInfo:
        """Publish immutable shared context; each same-name publication creates a new version.

        Return artifact_id to the partner in a follow-up or contract.artifact_ids. Content max 4MiB UTF8.
        Logical names are not filesystem paths; no file is read or modified by this tool.
        """
        bridge = await runtime.get(ctx)
        return ArtifactInfo.model_validate(
            await asyncio.to_thread(
                bridge.publish, conversation_id, name, content, media_type
            )
        )

    @mcp.tool()
    async def tandem_read_artifact(
        artifact_id: str,
        ctx: Context,
        offset: Annotated[int, Field(ge=0)] = 0,
        limit: Annotated[int, Field(ge=1, le=50000)] = 16000,
    ) -> dict:
        """Read an immutable artifact version shared by the coordinator and OMP; page using next_offset.

        Offsets count Unicode characters; limit 1..50000. IDs never resolve arbitrary local files.
        """
        bridge = await runtime.get(ctx)
        return await asyncio.to_thread(
            bridge.artifacts.read, artifact_id, offset, limit
        )

    @mcp.tool()
    async def tandem_wait(
        task_ids: Annotated[list[str], Field(min_length=1, max_length=32)],
        ctx: Context,
        wait_seconds: Annotated[
            int, Field(ge=0, le=MAX_WAIT_SECONDS)
        ] = MAX_WAIT_SECONDS,
        wait_mode: Literal["auto", "bounded"] = "bounded",
    ) -> dict:
        """Wait for ANY selected task to finish or ask a question, not for each in turn.

        Like tandem_result, this defaults to a long bounded wait: the first task to
        finish or ask returns it. Pass wait_seconds=0 to peek at which tasks are
        already ready, and wait_mode="auto" when you have complementary work.

        wait_seconds: 0..1200, served in full by the server; a client may stop holding the call in the
        foreground first; if it says it moved the request to a background task, read that result. wait_mode
        works as in tandem_result: "auto" also returns once event delivery covers every
        pending task, "bounded" waits for one of them to become ready. Returns ready
        IDs/questions, not full answers. Read ready terminal results with tandem_result
        and remove them from later wait sets; reply directly to a returned question. Does not
        acknowledge terminal events or rerun work. Await events only with a live independent watchdog.
        """
        bridge = await runtime.get(ctx)
        await bridge.channel.bind(ctx)
        observation = Observation(wait_seconds, wait_mode)
        while True:
            result = await asyncio.to_thread(bridge.wait_snapshot, task_ids)
            observation.observed()
            if result["ready"]:
                reason = "ready"
            elif observation.follows_delivery and bridge.channel.can_await(
                result["pending"]
            ):
                reason = "event_delivery_available"
            elif observation.expired:
                reason = "deadline_elapsed"
            else:
                await observation.pause()
                continue
            return bridge.channel.decorate(observation.record(result, reason))

    @mcp.tool()
    async def tandem_project_context(
        ctx: Context,
        action: Literal["publish", "get", "list"],
        context: ProjectContext | None = None,
        context_id: str | None = None,
        project_id: str | None = None,
        expected_revision: Annotated[int | None, Field(ge=0)] = None,
        limit: Annotated[int, Field(ge=1, le=100)] = 20,
    ) -> dict:
        """Coordinator-only product knowledge: source-backed rules, examples and settled decisions.

        publish creates an immutable snapshot; updating a project requires its current expected_revision.
        get uses an exact context_id; list optionally filters project_id. Pass context_id to
        tandem_start/continue explicitly. Publishing never changes active tasks. Workers may propose
        changes in their answer but do not get this publishing tool. Do not approve invented rules.
        """
        bridge = await runtime.get(ctx)
        if action == "publish":
            if context is None:
                raise ValueError("publish requires context")
            for identifier in (
                *context.artifact_ids,
                *(
                    identifier
                    for decision in context.decisions
                    for identifier in decision.evidence_artifact_ids
                ),
            ):
                await asyncio.to_thread(bridge.artifacts.info, identifier)
            return await asyncio.to_thread(
                bridge.projects.publish,
                context,
                expected_revision,
                publisher="coordinator:" + bridge.channel.owner,
            )
        if action == "get":
            if context_id is None:
                raise ValueError("get requires context_id")
            return await asyncio.to_thread(bridge.projects.get, context_id)
        return {
            "contexts": await asyncio.to_thread(bridge.projects.list, project_id, limit)
        }

    @mcp.tool()
    async def tandem_export_context(
        context_id: str, target_project_root: str, ctx: Context
    ) -> dict:
        """Explicitly offer this project's selected rules and referenced evidence to one recipient.

        Use only when the user intends cross-project sharing. No tasks/history are shared.
        The returned transfer_id is a private capability, not a public link. The recipient must
        separately call tandem_import_context in its own coordinator session. This grants no permissions.
        """
        bridge = await runtime.get(ctx)
        return await asyncio.to_thread(
            bridge.transfers.export, context_id, target_project_root
        )

    @mcp.tool()
    async def tandem_import_context(
        transfer_id: str,
        ctx: Context,
        expected_revision: Annotated[int | None, Field(ge=0)] = None,
    ) -> dict:
        """Explicitly accept a product snapshot offered to this launch project.

        Only recipient-bound exports can be imported; no foreign database is browsed.
        Creates fresh local context/evidence IDs, preserving source provenance, not granting approval.
        Existing product revisions require expected_revision. Retrying one transfer is idempotent.
        """
        bridge = await runtime.get(ctx)
        return await asyncio.to_thread(
            bridge.transfers.import_context,
            transfer_id,
            expected_revision,
            publisher="coordinator:" + bridge.channel.owner,
        )

    @mcp.tool()
    async def tandem_channel(
        ctx: Context,
        action: Literal["status", "probe", "ack", "pending", "recover"] = "status",
        event_id: str | None = None,
        probe_token: str | None = None,
        watchdog_token: str | None = None,
        task_id: str | None = None,
        include_previous: bool = False,
        limit: Annotated[int, Field(ge=1, le=20)] = 10,
    ) -> dict:
        """Manage optional Claude Code Channels push delivery; ordinary polling always remains available.

        probe sends a receipt challenge only through the channel; ack with its probe_token confirms
        delivery. watchdog_token acknowledges an actual independent hook wake, never a tool-response
        assertion. ack with event_id acknowledges a webhook. pending lists unacknowledged events
        (include_previous explicitly includes earlier sessions). recover replays one event_id or a
        completed task_id; never changes task outcomes or reruns work. Token-file contents are secret.
        """
        bridge = await runtime.get(ctx)
        await bridge.channel.bind(ctx, auto_probe=False)
        if action == "status":
            return bridge.channel_status()
        if action == "probe":
            return await bridge.channel.probe(resend=True)
        if action == "ack":
            if (
                sum(
                    value is not None
                    for value in (event_id, probe_token, watchdog_token)
                )
                != 1
            ):
                raise ValueError(
                    "ack requires exactly one of event_id, probe_token or watchdog_token"
                )
            if watchdog_token is not None:
                return await bridge.channel.confirm_watchdog(watchdog_token)
            if probe_token is not None:
                return await bridge.channel.confirm(probe_token)
            changed = await asyncio.to_thread(
                bridge.channel.store.acknowledge, bridge.channel.owner, event_id
            )
            return bridge.channel.decorate(
                {
                    "acknowledged": True,
                    "new_acknowledgment": changed,
                    "event_id": event_id,
                }
            )
        if action == "pending":
            events = await asyncio.to_thread(
                bridge.channel.store.pending,
                None if include_previous else bridge.channel.owner,
                limit,
            )
            return bridge.channel.decorate({"events": events})
        if (event_id is None) == (task_id is None):
            raise ValueError("recover requires exactly one of event_id or task_id")
        if event_id is not None:
            event = await asyncio.to_thread(bridge.channel.store.get, event_id)
            task_id = event["task_id"]
        if task_id is not None:
            task = await asyncio.to_thread(bridge.tasks.get, task_id)
            if task["status"] in ACTIVE:
                raise ValueError(
                    "Cannot recover events of an active task; use its owning session"
                )
        if event_id is not None:
            recovered = await asyncio.to_thread(
                bridge.channel.store.adopt_event, event_id, bridge.channel.owner
            )
            result = {"recovered": 1, "event_id": recovered["event_id"]}
        else:
            count = await asyncio.to_thread(
                bridge.channel.store.adopt, task_id, bridge.channel.owner
            )
            result = {"recovered": count, "task_id": task_id}
        bridge.channel.signal()
        return bridge.channel.decorate(result)

    @mcp.tool()
    async def tandem_review(
        ctx: Context,
        action: Literal["create", "prepare", "read", "assess"],
        request: ReviewRequest | None = None,
        review_id: str | None = None,
        section: Literal[
            "manifest",
            "requirements",
            "criteria",
            "diff",
            "selected",
            "base",
            "staged",
            "checks",
            "repository",
            "author",
        ] = "manifest",
        path: str | None = None,
        offset: Annotated[int, Field(ge=0)] = 0,
        limit: Annotated[int, Field(ge=1, le=50000)] = 16000,
        reveal_author: bool = False,
    ) -> dict:
        """Capture or read an immutable review bundle, or compare it with current selected files.

        request.source selects base-to-worktree (default) or base-to-staged Git index material.
        Staged captures exclude unstaged/untracked content; source also governs applicability checks.
        Capture includes requirements, supplied checks and boundaries without executing tests. Bind review_id
        to a think task for snapshot-only review. Author rationale is withheld unless explicitly
        revealed in a comparison turn. Read pages by next_offset, not the live working directory.
        section=repository reads other committed files of the reviewed commit; repository_reads
        lists the ones reviewers opened beyond the capture.
        assess reports applicability at observation time, not whole-system correctness.
        prepare classifies the same request without saving anything: it reports every
        repairable selection conflict at once and proposes the corrected paths, which
        the caller decides whether to apply. It reserves nothing, so capture classifies
        the files again and a repaired request is a new request, not a retry.
        """
        bridge = await runtime.get(ctx)
        if action in ("create", "prepare"):
            require_fields(action, {"request": request})
            if review_id is not None:
                raise ProtocolError(
                    "unexpected_fields",
                    f"{action} does not accept review_id",
                    fields=("review_id",),
                    allowed_fix="Prepare or create a new explicit selection; read an existing snapshot by review_id.",
                )
            worker = (
                bridge.reviews.create if action == "create" else bridge.reviews.prepare
            )
            return await asyncio.to_thread(worker, request)
        require_fields(action, {"review_id": review_id})
        if request is not None:
            raise ProtocolError(
                "unexpected_fields",
                "read/assess do not accept a new capture request",
                fields=("request",),
                allowed_fix="Read the existing review_id, or prepare a separate explicitly expanded capture.",
            )
        if action == "assess":
            return await asyncio.to_thread(bridge.reviews.assess, review_id)
        return await asyncio.to_thread(
            bridge.reviews.read,
            review_id,
            section=section,
            path=path,
            offset=offset,
            limit=limit,
            reveal_author=reveal_author,
        )

    @mcp.tool()
    async def tandem_review_run(
        ctx: Context,
        action: Literal["start", "status", "reply", "cancel"],
        request_key: Annotated[
            str | None, Field(min_length=1, max_length=200, pattern=r"\S")
        ] = None,
        request: ReviewRequest | None = None,
        request_file: Annotated[
            str | None, Field(min_length=1, max_length=4096, pattern=r"\S")
        ] = None,
        request_sha256: Annotated[str | None, Field(pattern=r"^[0-9a-f]{64}$")] = None,
        run_id: str | None = None,
        execution: ExecutionOptions | None = None,
        budget_seconds: Annotated[int | None, Field(ge=10, le=7200)] = None,
        compare: bool | None = None,
        wait_seconds: Annotated[int | None, Field(ge=0, le=MAX_WAIT_SECONDS)] = None,
        question_id: str | None = None,
        answer: Annotated[str | None, Field(min_length=1, max_length=60000)] = None,
    ) -> dict:
        """Run one read-only review scenario without manually coordinating its native turns.

        start: supply a stable request_key and exactly one of request or request_file. A
        request_file is a project-relative path to the same ReviewRequest written as JSON by
        ordinary code, with request_sha256 of its raw bytes; it is read once, verified and
        frozen, so the contract never has to be retyped into this call and the file may change
        afterwards without affecting the accepted run. Reusing the key returns the same run; a
        different payload conflicts. Code captures the snapshot, runs independent think review,
        then at most one comparison if author material was supplied and the independent report
        succeeded. Total budget defaults to 600 seconds, including startup, both stages and
        questions. It never edits files or runs supplied test commands.
        status/reply/cancel: use the returned run_id, never start again to wait. Replies require
        the current question_id. Full stage answers, findings, applicability and peer-only usage
        are assembled by code. Claims are not automatically accepted or applied. Missing context
        needs an explicit new capture (context_paths), not hidden live reads: read blocked_on of
        the terminal result for what was requested. A capture equivalent to an earlier run that
        ended still needing context is refused before any reviewer starts, because the same
        inputs cannot supply it; other equivalents only report prior_equivalent_run.
        """
        bridge = await runtime.get(ctx)
        await bridge.channel.bind(ctx)
        if action == "start":
            require_fields(action, {"request_key": request_key})
            if (request is None) == (request_file is None):
                raise ProtocolError(
                    "invalid_fields",
                    "start requires exactly one of request and request_file",
                    fields=("request", "request_file"),
                    allowed_fix="Send the request inline, or write it as JSON inside the launch project and name that path with its request_sha256.",
                )
            if (request_file is None) != (request_sha256 is None):
                raise ProtocolError(
                    "invalid_fields",
                    "request_sha256 is required with request_file and forbidden without it",
                    fields=("request_file", "request_sha256"),
                    allowed_fix="Supply the SHA-256 of the request file's raw bytes, or drop both fields and send the request inline.",
                )
            if run_id is not None:
                raise ProtocolError(
                    "unexpected_fields",
                    "start does not accept run_id",
                    fields=("run_id",),
                    allowed_fix="Use status for an existing run; use a new request_key only for a new logical review.",
                )
            if question_id is not None or answer is not None:
                raise ValueError("Question fields are only valid for reply")
            result = await asyncio.to_thread(
                bridge.review_runs.start,
                request_key,
                request,
                execution=execution,
                budget_seconds=600 if budget_seconds is None else budget_seconds,
                compare=True if compare is None else compare,
                request_file=request_file,
                request_sha256=request_sha256,
            )
            run_id = result["run_id"]
        else:
            require_fields(
                action,
                {"run_id": run_id},
                next_request={"tool": "tandem_overview", "arguments": {}},
            )
            if any(
                value is not None
                for value in (
                    request_key,
                    request,
                    request_file,
                    request_sha256,
                    execution,
                    budget_seconds,
                    compare,
                )
            ):
                raise ValueError("Creation options are only valid for start")
            if action == "reply":
                require_fields(
                    action,
                    {"question_id": question_id, "answer": answer},
                    next_request={
                        "tool": "tandem_review_run",
                        "arguments": {
                            "action": "status",
                            "run_id": run_id,
                            "wait_seconds": 0,
                        },
                    },
                )
                result = await asyncio.to_thread(
                    bridge.review_runs.reply,
                    run_id,
                    question_id,
                    answer,
                )
                await asyncio.to_thread(
                    _review_seen,
                    bridge,
                    [(result["replied_task_id"], "waiting_input", question_id)],
                )
            elif question_id is not None or answer is not None:
                raise ValueError("Question fields are only valid for reply")
            elif action == "cancel":
                await asyncio.to_thread(bridge.review_runs.cancel, run_id)
        # Waiting for the state is what status is for. Start and reply hand back
        # an identifier at once; holding those for twenty minutes helps nobody.
        if wait_seconds is None:
            wait_seconds = MAX_WAIT_SECONDS if action == "status" else 25
        observation, reason = Observation(wait_seconds), None
        while action != "cancel":
            status = await asyncio.to_thread(bridge.review_runs.state, run_id)
            observation.observed()
            if status == "waiting_input":
                reason = "question"
            elif status not in ACTIVE:
                reason = "terminal"
            elif observation.expired:
                reason = "deadline_elapsed"
            else:
                await observation.pause()
                continue
            break
        result = await asyncio.to_thread(bridge.review_runs.view, run_id)
        await asyncio.to_thread(
            _review_seen,
            bridge,
            [
                (
                    observed["task_id"],
                    observed["status"],
                    observed.get("question", {}).get("question_id"),
                )
                for stage in ("independent", "comparison")
                if (observed := result.get(stage))
            ],
        )
        if reason is not None:
            if result["status"] == "waiting_input":
                reason = "question"
            elif result["status"] not in ACTIVE:
                reason = "terminal"
            observation.record(result, reason)
        return bridge.presentation.review(result)

    @mcp.tool()
    async def tandem_findings(
        ctx: Context,
        action: Literal[
            "create",
            "update",
            "get",
            "list",
            "pin",
            "project",
            "settle",
            "carryover",
        ],
        conversation_id: str | None = None,
        review_id: str | None = None,
        finding_id: str | None = None,
        number: Annotated[int | None, Field(ge=1)] = None,
        finding: FindingDraft | None = None,
        change: FindingChange | None = None,
        expected_revision: Annotated[int | None, Field(ge=1)] = None,
        task_id: str | None = None,
        offset: Annotated[int, Field(ge=0)] = 0,
        limit: Annotated[int, Field(ge=1, le=200)] = 50,
        set_id: str | None = None,
        finding_ids: Annotated[list[str] | None, Field(max_length=100)] = None,
    ) -> dict:
        """Track version-bound review findings without rewriting their history.

        Validity and resolution are separate. A claimed fix is not verified; verify_fixed needs
        evidence and a completed verification task for its snapshot. Update requires the current
        expected_revision. Get by stable finding_id or conversation_id plus human number.
        pin fixes the membership of a correction set for review_id once, so closure can be
        answered later; a live list cannot, because closing a finding removes it from the list.
        project reads what became of every pinned member of set_id, optionally against a target
        review. It records dispositions and decides nothing: a claimed fix is still unverified,
        and an accounted-for member is not a fix that holds.
        settle closes, in one call, the findings that the completed successful corrective
        review task_id assessed as holds; read its answer first. carryover lists earlier
        unresolved findings in the files of review_id, grouped as ready corrective references.
        """
        bridge = await runtime.get(ctx)
        store = bridge.findings
        if action == "settle":
            require_fields(action, {"task_id": task_id})
            return await asyncio.to_thread(store.settle, task_id)
        if action == "carryover":
            require_fields(action, {"review_id": review_id})
            return await asyncio.to_thread(
                store.carryover, review_id, limit=limit, offset=offset
            )
        if action == "pin":
            require_fields(action, {"review_id": review_id})
            return await asyncio.to_thread(store.pin, review_id, finding_ids)
        if action == "project":
            require_fields(action, {"set_id": set_id})
            return await asyncio.to_thread(store.project, set_id, review_id)
        if action == "create":
            require_fields(
                action,
                {
                    "conversation_id": conversation_id,
                    "review_id": review_id,
                    "finding": finding,
                },
            )
            return await asyncio.to_thread(
                store.create,
                conversation_id,
                review_id,
                finding,
                task_id=task_id,
            )
        if action == "update":
            require_fields(
                action,
                {
                    "finding_id": finding_id,
                    "change": change,
                    "expected_revision": expected_revision,
                },
            )
            return await asyncio.to_thread(
                store.update,
                finding_id,
                change,
                expected_revision,
                task_id=task_id,
            )
        if action == "list":
            if task_id is not None:
                if conversation_id is not None or review_id is not None:
                    raise ValueError("List by task_id OR conversation/review filters")
                items = await asyncio.to_thread(
                    store.for_task, task_id, limit=limit, offset=offset
                )
            else:
                items = await asyncio.to_thread(
                    store.list,
                    conversation_id=conversation_id,
                    review_id=review_id,
                    limit=limit,
                    offset=offset,
                )
            return {
                "findings": items,
                "next_offset": offset + len(items) if len(items) == limit else None,
            }
        if finding_id is not None:
            if number is not None or conversation_id is not None:
                raise ValueError("Get by finding_id OR conversation_id and number")
            return await asyncio.to_thread(
                store.get, finding_id, history_offset=offset, history_limit=limit
            )
        require_fields(
            action,
            {"conversation_id": conversation_id, "number": number},
        )
        return await asyncio.to_thread(
            store.get_by_number,
            conversation_id,
            number,
            history_offset=offset,
            history_limit=limit,
        )

    @mcp.tool()
    async def tandem_diagnose(
        ctx: Context,
        live: bool = False,
        task_id: str | None = None,
        expected_project: str | None = None,
        wait_seconds: Annotated[int, Field(ge=0, le=25)] = 25,
        timeout_seconds: Annotated[int, Field(ge=10, le=300)] = 90,
    ) -> dict:
        """Diagnose this client session's project, OMP execution, actual model and delivery.

        live=true starts one short provider request and may incur a charge: use only for a
        user-requested live check. Default checks local state without contacting a provider.
        If still running, inspect the returned task_id instead of starting another check.
        A separate CLI process cannot certify this session's push receipt.
        """
        bridge = await runtime.get(ctx)
        await bridge.channel.bind(ctx)
        return await bridge.diagnostics.run(
            live=live,
            task_id=task_id,
            expected_project=expected_project,
            wait_seconds=wait_seconds,
            timeout_seconds=timeout_seconds,
        )

    @mcp.tool()
    async def tandem_receipt(
        ctx: Context,
        task_id: str,
        action: Literal["status", "claim", "complete"] = "status",
        token: str | None = None,
    ) -> dict:
        """Gate result processing separately from reading/acknowledging notification events.

        Claim before applying a terminal result; only an authorized fresh claim may proceed.
        Complete with its token after handling. Duplicate reads do not authorize repeated effects.
        A stranded claim is uncertain, never automatically released: reconcile external state.
        Claims grant no filesystem/external permissions. External effects still need their own
        idempotency/transaction boundary.
        """
        bridge = await runtime.get(ctx)
        if action == "status":
            return await asyncio.to_thread(bridge.receipts.status, task_id)
        if action == "claim":
            return await asyncio.to_thread(
                bridge.receipts.claim,
                task_id,
                bridge.channel.owner,
            )
        require_fields(
            action,
            {"token": token},
            next_request={
                "tool": "tandem_receipt",
                "arguments": {"action": "status", "task_id": task_id},
            },
        )
        return await asyncio.to_thread(
            bridge.receipts.complete,
            task_id,
            bridge.channel.owner,
            token,
        )

    return mcp
