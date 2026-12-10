# slack-unanswered-watchdog

A Mistral Agents SDK agent that sweeps your Slack DMs, @mentions and threads you are in, and reports
every message still waiting for your answer — ranked by judged urgency (critical / high / medium /
low, with a reason) and by age — then posts a short digest to your Slack self-DM.

## Run it locally

```bash
uv run --env-file .env python -c "import asyncio; from main import agent; print(asyncio.run(agent.run('hi')).text)"
```

or chat: `mistral agents chat`.

## Deploy (Mistral-managed, Mistral Cloud)

```bash
git push origin HEAD
mistral agents deploy
```

The deploy builds the pushed commit (Dockerfile + `uv.lock` + `.python-version` + `pyproject.toml`)
through the Mistral GitHub App installed on this repository.

## Interact with the deployed agent

- From Vibe / terminal: `mistral agents chat slack-unanswered-watchdog`, then say
  "check my unanswered Slack". The deploy also prints a Vibe Code Web link for the agent.
- One-shot, programmatically (also how a Mistral App calls it):

```python
import asyncio

from mistralai import agents

from main import UnansweredReport


async def sweep() -> None:
    agent = agents.Agent.load_from(agent_name="slack-unanswered-watchdog")
    state = await agent.run("Sweep my unanswered Slack messages now", output_type=UnansweredReport)
    if isinstance(state, agents.Completed) and isinstance(state.output, UnansweredReport):
        for item in state.output.items:
            print(item.urgency, item.sender, item.age_minutes, item.reason)


asyncio.run(sweep())
```

The agent acts on behalf of the user who starts the session, using their connected `slack`
connector credential. It only reads messages and posts the digest to the user's own DM; it never
posts in channels.
