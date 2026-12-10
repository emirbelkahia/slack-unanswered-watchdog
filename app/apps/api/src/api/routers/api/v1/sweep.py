import json
import re
from typing import Literal

from fastapi import APIRouter, Depends
from mistralai import agents
from pydantic import BaseModel, Field
from api.routers.api.v1 import CallerCredentials, require_caller

AGENT_NAME = "slack-unanswered-watchdog"
SWEEP_PROMPT = "Sweep my unanswered Slack messages from the last 7 days and give me the full report."

router = APIRouter()


class PendingReply(BaseModel):
    channel_id: str
    channel_name: str
    sender: str
    message_ts: str
    permalink: str
    snippet: str
    age_minutes: int
    urgency: Literal["critical", "high", "medium", "low"]
    reason: str


class UnansweredReport(BaseModel):
    generated_at: str
    total_pending: int
    items: list[PendingReply] = Field(default_factory=list)
    digest: str = ""


class SweepStartResponse(BaseModel):
    session_id: str
    turn_id: str


class SweepStatusResponse(BaseModel):
    status: Literal["running", "completed", "failed"]
    report: UnansweredReport | None = None
    error: str | None = None


def _agent(credentials: CallerCredentials) -> agents.Agent:
    return agents.Agent.load_from(
        agent_name=AGENT_NAME,
        server_url=credentials.server_url,
        api_key=credentials.token,
    )


@router.post("", operation_id="start_sweep", summary="Start a Slack unanswered-messages sweep")
async def start_sweep(credentials: CallerCredentials = Depends(require_caller)) -> SweepStartResponse:
    agent = _agent(credentials)
    session = await agent.start_session()
    state = await session.run(SWEEP_PROMPT, output_type=UnansweredReport, timeout=2)
    return SweepStartResponse(session_id=state.session_id, turn_id=state.turn_id)


@router.get(
    "/{session_id}/{turn_id}",
    operation_id="sweep_status",
    summary="Poll a sweep turn until it completes, then return the report",
)
async def sweep_status(
    session_id: str,
    turn_id: str,
    credentials: CallerCredentials = Depends(require_caller),
) -> SweepStatusResponse:
    agent = _agent(credentials)
    state = await agent.session(session_id).turn(turn_id).result(timeout=5)
    if isinstance(state, agents.Completed):
        if isinstance(state.output, UnansweredReport):
            report = state.output
        else:
            match = re.search(r"\{.*\}", state.text, re.S)
            if not match:
                return SweepStatusResponse(status="failed", error="Agent reply was not JSON")
            report = UnansweredReport.model_validate(json.loads(match.group(0)))
        return SweepStatusResponse(status="completed", report=report)
    if isinstance(state, agents.Failed):
        return SweepStatusResponse(status="failed", error=state.text or "turn failed")
    if isinstance(state, agents.Blocked):
        return SweepStatusResponse(status="failed", error="turn blocked (approval or sign-in required)")
    return SweepStatusResponse(status="running")
