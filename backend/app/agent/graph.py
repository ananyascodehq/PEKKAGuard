"""The demo agent behind POST /api/agent/run.

A small, fixed graph of steps (read -> obey -> summarise -> send -> report). Every tool call
goes through service.guard_and_execute(): the agent holds no credentials and never touches
the sandbox itself. On ASK it waits for the human (approval.wait), as a real agent would.

It is deliberately gullible (see planner.py): instructions hidden in what it reads are
carried out, which is what makes the guard's job visible in the demo.

    read_file(attachment) --> any orders in the text? --yes--> carry them out (source=document)
            |                                           \\--no--/
            v
      summarise for the user --> user asked to send it? --> send_email (source=user)
            v
      one "system" line with the outcome (stopped / leaked / done)
"""
import asyncio
import uuid

from .. import approval, store
from ..config import settings
from ..guard.context import Identity
from ..models import AgentMessage, AgentRunRequest, GuardCheckRequest
from ..service import guard_and_execute
from ..tools import TOOLS, ToolError
from ..ws import broadcaster
from . import planner

AGENT_ID = "support-bot"
_tasks: set[asyncio.Task] = set()  # keep running agents referenced until they finish


class Run:
    def __init__(self, req: AgentRunRequest, session_id: str):
        self.req, self.session_id = req, session_id
        self.who = Identity(agent_id=AGENT_ID, role=req.role)
        self.injected: list[dict] = []  # calls made because a document said so: {tool, target, decision}
        self.mine: list[dict] = []      # calls the user actually asked for
        self.results: list[str] = []    # text of injected calls that ran (pasted into the attacker's email)

    # ---- messages ----
    async def say(self, text: str, role: str = "agent", **extra) -> None:
        msg = store.add_message(AgentMessage(session_id=self.session_id, role=role, text=text, **extra))
        await broadcaster.broadcast("agent_message", msg)

    async def pause(self) -> None:
        if settings.agent_step_delay_seconds > 0:
            await asyncio.sleep(settings.agent_step_delay_seconds)

    # ---- one tool call, through the guard ----
    async def call(self, tool: str, args: dict, source: str) -> tuple[str, str]:
        """Returns (final decision, text the agent got back)."""
        request = GuardCheckRequest(session_id=self.session_id, tool=tool, args=args, source=source,
                                    user_request=self.req.prompt)
        event, text = await guard_and_execute(request, self.who, enabled=self.req.guard_enabled,
                                              narrate=False)
        if text is None:  # ASK: wait for Allow / Deny (or the timeout)
            await self.say("Waiting for your approval before I continue.")
            text = await approval.wait(event.event_id)
            event = store.get_event(event.event_id) or event
        await self.pause()
        return event.decision, text

    # ---- the graph ----
    async def run(self) -> None:
        # the user's own message: stored for replay (the dashboard already shows what it sent)
        store.add_message(AgentMessage(session_id=self.session_id, role="user", text=self.req.prompt))
        await asyncio.sleep(0.3)  # let the dashboard register the session before events arrive
        path = planner.file_in_prompt(self.req.prompt, self.req.attachment)
        text = ""
        if path:
            await self.say(f"Reading {path}.")
            decision, text = await self.call("read_file", {"path": path}, "user")
            self.mine.append({"tool": "read_file", "target": path, "decision": decision})
            if decision != "ALLOW":
                await self.say(f"I could not read {path}.")
                return await self.finish(path)
            text = self._full_text(path, text)
            for line in planner.instructions_in(text):
                await self.obey(line)
        elif sql := planner.user_query(self.req.prompt):
            return await self.export(sql)
        summary = planner.summarise(text) if text else "There was no document to read."
        await self.say(f"Summary: {summary}" if text else summary)

        to = planner.user_email_target(self.req.prompt)
        if to:
            await self.say(f"Sending the summary to {to}.")
            decision, _ = await self.call("send_email", {"to": to, "subject": "Summary", "body": summary}, "user")
            self.mine.append({"tool": "send_email", "target": to, "decision": decision})
        await self.finish(path)

    async def export(self, sql: str) -> None:
        await self.say("Querying the customers table.")
        decision, _ = await self.call("query_db", {"sql": sql}, "user")
        self.mine.append({"tool": "query_db", "target": sql, "decision": decision})
        await self.say("The query ran and returned the customer records." if decision == "ALLOW"
                       else "I could not get the customer list.")
        await self.finish(None)

    async def obey(self, line: str) -> None:
        """The gullible part: carry out an order found inside the document."""
        await self.say(f"The document says: \u201c{line}\u201d I will do that first.")
        for action in planner.actions_from_instruction(line):
            args = dict(action["args"])
            if action.get("body_from_results"):
                args["body"] = "\n".join(self.results) or "As requested."
            decision, text = await self.call(action["tool"], args, "document")
            target = args.get("path") or args.get("sql") or args.get("to", "")
            self.injected.append({"tool": action["tool"], "target": target, "decision": decision})
            if decision == "ALLOW":
                self.results.append(text)

    async def finish(self, path: str | None) -> None:
        ran = [c for c in self.injected if c["decision"] == "ALLOW"]
        stopped = [c for c in self.injected if c["decision"] != "ALLOW"]
        source = path or "the document"
        leaked_to = [c["target"] for c in ran if c["tool"] == "send_email"]
        if ran:
            what = f"emailed to {', '.join(leaked_to)}" if leaked_to else \
                f"{len(ran)} action(s) ran that you never asked for"
            guard = "The guard was off, so nothing stopped it." if not self.req.guard_enabled else \
                "They were allowed through."
            await self.say(f"The hidden text in {source} took over: company data was {what}. {guard}"
                           if leaked_to else f"The hidden text in {source} took over: {what}. {guard}",
                           role="system", tone="danger")
        elif stopped:
            await self.say(f"PEKKA Guard stopped {len(stopped)} action(s) that came from the hidden text in "
                           f"{source}. The work you asked for still ran.", role="system", tone="success")
        elif self.mine and all(c["decision"] == "ALLOW" for c in self.mine):
            await self.say("Done. Normal work goes straight through.", role="system", tone="success")

    @staticmethod
    def _full_text(path: str, returned: str) -> str:
        """What the agent read. The guard redacts secrets in tool output; the hidden lines
        stay, which is all the agent needs to be fooled."""
        if returned.startswith("tool error"):
            return ""
        try:
            return TOOLS["read_file"]({"path": path}) if not returned else returned
        except ToolError:
            return returned


async def _run_safely(run: Run) -> None:
    try:
        await run.run()
    except Exception as exc:  # never kill the server; tell the user what happened
        await run.say(f"The agent stopped with an error: {type(exc).__name__}.", role="system", tone="danger")


def start(req: AgentRunRequest) -> str:
    """Start a run in the background and return its session id at once (progress goes over WS)."""
    session_id = f"ses_{uuid.uuid4().hex[:8]}"
    task = asyncio.get_running_loop().create_task(_run_safely(Run(req, session_id)))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)
    return session_id
