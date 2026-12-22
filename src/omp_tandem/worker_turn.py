"""Wait for one exclusive worker turn without consuming RPC event history."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from omp_rpc import (
    AgentEndEvent,
    AgentMessage,
    MessageEndEvent,
    RpcClient,
    RpcError,
    UnknownNotification,
    assistant_text,
)

LIVENESS_INTERVAL = 5.0
# Notifications whose loss could hide the outcome of the turn. Everything else is
# progress: the SDK deliberately survives an undecodable frame, and so do we.
_ESSENTIAL_NOTIFICATIONS = frozenset({"agent_end", "message_end", "prompt_result"})
logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class TurnResult:
    assistant_message: dict | None
    assistant_text: str


class TurnCancelled(Exception):
    """The caller requested cancellation; it remains responsible for client.stop()."""


def wind_down_lead(timeout: float) -> float:
    """Seconds before the deadline at which a worker is told to wrap up."""
    return 0.0 if timeout < 120 else min(600.0, timeout * 0.15)


def wind_down_notice(seconds: float) -> str:
    return (
        f"Tandem host time check, not a new task: about {max(1, round(seconds))} seconds"
        " remain before this turn is stopped. Start no new work and widen no checks."
        " Leave files in a consistent state, then call tandem_finish once with what"
        " you have. If criteria are unmet or checks did not run, report partial or"
        " blocked, never success, and state what is done, what remains and where to"
        " resume. If tandem_finish already succeeded, just end the turn."
    )


def wait_for_turn(
    client: RpcClient,
    message: str,
    *,
    timeout: float,
    cancelled: Callable[[], bool],
    wind_down: float = 0.0,
    on_text: Callable[[str], None] | None = None,
) -> TurnResult:
    """Send exactly one prompt and await its acknowledgment and terminal agent_end.

    The caller owns an already-started client exclusively for this turn and must
    stop it on every exit. No retained events are read. Only the latest assistant
    message and latest nonempty visible answer are retained; a thinking-only or
    error message cannot erase an earlier visible answer or hide its stopReason.

    The SDK has no public process-exit callback. A daemon issues get_state every
    five seconds, without treating idle state as completion. Detection normally
    takes at most one polling interval plus SDK EOF processing (up to a second),
    but an unresponsive transport can take the client's configured request_timeout
    as well. All request failures propagate. Cancellation and the outer deadline
    are checked at most 50ms apart regardless of blocked prompt/state requests.
    With wind_down > 0, one steering message is sent that many seconds before the
    deadline. It is advisory: it never extends the deadline, and its failure never
    fails the turn. OMP 19.4.0 moves a running bash call to the background to deliver
    it; a model response that outlives the deadline still ends without a report. on_text observes each latest
    visible answer, so a caller can preserve it when this function raises.

    On return the monitor is signalled to stop; client.stop() releases any RPC
    already in flight. Neither daemon is joined here because RPC may be blocked.
    """
    deadline = time.monotonic() + timeout
    condition = threading.Condition()
    stopped = threading.Event()
    latest_message: dict | None = None
    latest_text = ""
    acknowledged = False
    terminal = False
    failure: Exception | None = None
    drifted: set[str] = set()
    unsubscribe: list[Callable[[], None]] = []

    def remember(value: AgentMessage) -> None:
        nonlocal latest_message, latest_text
        if value.get("role") == "assistant":
            latest_message = value
            text = assistant_text(value)
            if text:
                latest_text = text
                if on_text is not None:
                    on_text(text)

    def message_ended(event: MessageEndEvent) -> None:
        with condition:
            if not stopped.is_set() and not terminal:
                remember(event.message)

    def agent_ended(event: AgentEndEvent) -> None:
        nonlocal terminal
        with condition:
            if stopped.is_set() or terminal:
                return
            for value in event.messages:
                remember(value)
            if event.is_terminal is not False:
                terminal = True
                condition.notify_all()

    def failed(error: Exception) -> None:
        nonlocal failure
        with condition:
            if not stopped.is_set() and failure is None:
                failure = error
                condition.notify_all()

    def unknown(event: UnknownNotification) -> None:
        if event.parse_error is None:
            return
        kind = str(event.payload.get("type"))
        # An undecodable request would leave OMP waiting for an answer.
        if kind in _ESSENTIAL_NOTIFICATIONS or kind.endswith("_request"):
            failed(RpcError(f"Invalid RPC {kind}: {event.parse_error}"))
        elif kind not in drifted:
            drifted.add(kind)
            logger.warning(
                "Ignored undecodable progress event %s: %s", kind, event.parse_error
            )

    def send_prompt() -> None:
        nonlocal acknowledged
        if stopped.is_set():
            return
        try:
            client.prompt(message)
        except Exception as exc:
            logger.debug("Prompt request failed", exc_info=True)
            failed(exc)
        else:
            with condition:
                acknowledged = True
                condition.notify_all()

    def monitor() -> None:
        while not stopped.wait(LIVENESS_INTERVAL):
            try:
                client.get_state()
            except Exception as exc:
                logger.debug("Worker liveness request failed", exc_info=True)
                failed(exc)
                return

    def send_wind_down(remaining: float) -> None:
        if stopped.is_set():
            return
        try:
            client.steer(wind_down_notice(remaining))
        except Exception:
            logger.warning("Could not deliver the time check", exc_info=True)

    def check_budget() -> float:
        if cancelled():
            raise TurnCancelled("Worker turn cancelled")
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            # Name the recovery path: the operator reads this message, and
            # "partial edits may remain" alone says nothing about where to look.
            raise TimeoutError(
                "Task budget exhausted: the time limit was reached while the worker"
                " was still running. Edits it already applied are not rolled back"
                " and no outcome was reported. Inspect the preserved answer and"
                " provisional artifacts of this task, and the working copy of a"
                " managed step, before deciding to continue; raise"
                " execution.timeout_seconds rather than replaying the task blind."
            )
        return remaining

    try:
        check_budget()
        unsubscribe.append(client.on_message_end(message_ended))
        unsubscribe.append(client.on_agent_end(agent_ended))
        unsubscribe.append(client.on_protocol_error(failed))
        unsubscribe.append(client.on_unknown_notification(unknown))
        check_budget()
        threading.Thread(
            target=send_prompt, name="tandem-prompt-ack", daemon=True
        ).start()
        threading.Thread(
            target=monitor, name="tandem-turn-monitor", daemon=True
        ).start()
        warned = wind_down <= 0
        with condition:
            while True:
                remaining = check_budget()
                if not warned and acknowledged and remaining <= wind_down:
                    warned = True
                    if not terminal:
                        threading.Thread(
                            target=send_wind_down,
                            args=(remaining,),
                            name="tandem-wind-down",
                            daemon=True,
                        ).start()
                if failure is not None:
                    raise failure
                if acknowledged and terminal:
                    return TurnResult(latest_message, latest_text)
                condition.wait(min(remaining, 0.05))
    finally:
        with condition:
            stopped.set()
        for remove in reversed(unsubscribe):
            remove()
