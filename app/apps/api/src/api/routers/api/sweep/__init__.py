from typing import Literal

from fastapi import APIRouter, HTTPException
from mistralai import agents
from pydantic import BaseModel, Field
from utils.mistral import caller_credentials

MOUNT_PATH = "/api/sweep"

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


def _agent() -> agents.Agent:
    credentials = caller_credentials()
    if credentials is None:
        raise HTTPException(status_code=401, detail="No caller credential: sign in to run a sweep.")
    return agents.Agent.load_from(
        agent_name=AGENT_NAME,
        server_url=credentials.server_url,
        api_key=credentials.token,
    )


@router.post("", operation_id="start_sweep", summary="Start a Slack unanswered-messages sweep")
async def start_sweep() -> SweepStartResponse:
    agent = _agent()
    session = await agent.start_session()
    state = await session.run(SWEEP_PROMPT, output_type=UnansweredReport, timeout=30)
    return SweepStartResponse(session_id=state.session_id, turn_id=state.turn_id)


@router.get(
    "/{session_id}/{turn_id}",
    operation_id="sweep_status",
    summary="Poll a sweep turn until it completes, then return the report",
)
async def sweep_status(session_id: str, turn_id: str) -> SweepStatusResponse:
    agent = _agent()
    state = await agent.session(session_id).turn(turn_id).result()
    if isinstance(state, agents.Completed):
        output = state.output
        if isinstance(output, UnansweredReport):
            report = output
        else:
            import json
            import re

            match = re.search(r"\{.*\}", state.text, re.S)
            if not match:
                return SweepStatusResponse(status="failed", error="Agent reply was not JSON")
            report = UnansweredReport.model_validate(json.loads(match.group(0)))
        return SweepStatusResponse(status="completed", report=report)
    if isinstance(state, agents.Failed):
        return SweepStatusResponse(status="failed", error=state.text or "turn failed")
    return SweepStatusResponse(status="running")
