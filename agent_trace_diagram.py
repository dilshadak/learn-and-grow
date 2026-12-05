"""Read the agent communication JSONL log and generate a Mermaid diagram.

Reads ``agent_communications.jsonl`` (written by ``multi_agent_CrewAI.py``),
pairs LLM call start/complete events by ``call_id``, and produces a Mermaid
``sequenceDiagram`` showing which agent called the LLM for which task, plus a
summary table of prompt/response sizes.

The diagram is appended to a report file (``--report``) or written to a
standalone Markdown file (``--output``, default ``reports/agent_communication_trace.md``).
"""

import argparse
import json
import re
from pathlib import Path
from typing import Any


def _latest_log(log_arg: str | None, output_dir: Path) -> Path:
    if log_arg:
        return Path(log_arg)
    candidates = sorted(output_dir.glob("agent_communications*.jsonl"))
    if not candidates:
        raise FileNotFoundError(
            f"No agent_communications*.jsonl found in {output_dir}. "
            "Run multi_agent_CrewAI.py first or pass --log."
        )
    return candidates[-1]


def _text_of(content: Any) -> str:
    """Best-effort extraction of plain text from a serialized message/response."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, dict):
        for key in ("content", "text", "message"):
            value = content.get(key)
            if isinstance(value, str):
                return value
            if isinstance(value, list):
                return " ".join(_text_of(item) for item in value)
        return json.dumps(content, ensure_ascii=False, default=str)
    if isinstance(content, list):
        return " ".join(_text_of(item) for item in content)
    return str(content)


def _prompt_text(messages: Any) -> str:
    """Flatten the messages payload into a single preview string."""
    if isinstance(messages, str):
        return messages
    if isinstance(messages, list):
        parts = []
        for message in messages:
            if isinstance(message, dict):
                role = message.get("role", "?")
                parts.append(f"{role}: {_text_of(message.get('content'))}")
            else:
                parts.append(_text_of(message))
        return "\n".join(parts)
    return _text_of(messages)


def _sanitize(text: str, limit: int = 100) -> str:
    """Make text safe for a Mermaid sequenceDiagram message label."""
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text.replace(":", "-").replace('"', "'")


def _participant_id(agent: str) -> str:
    """Stable Mermaid participant alias for an agent role."""
    words = re.findall(r"[A-Za-z0-9]+", agent)
    return "".join(word[0] for word in words).upper() or "AGENT"


def load_calls(log_path: Path) -> list[dict[str, Any]]:
    """Group JSONL events into completed LLM calls, preserving order."""
    calls: dict[str, dict[str, Any]] = {}
    order: list[str] = []
    with log_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            event = json.loads(line)
            call_id = event.get("call_id")
            if not call_id:
                continue
            if call_id not in calls:
                calls[call_id] = {"call_id": call_id}
                order.append(call_id)
            record = calls[call_id]
            record.update({k: v for k, v in event.items() if k != "call_id"})
            if event.get("type") == "llm_call_started":
                record["prompt"] = _prompt_text(event.get("messages"))
            elif event.get("type") == "llm_call_completed":
                record["response_text"] = _text_of(event.get("response"))
            elif event.get("type") == "llm_call_failed":
                record["error"] = event.get("error")
    return [calls[cid] for cid in order]


def build_diagram(calls: list[dict[str, Any]], model: str) -> str:
    """Render the calls as a Mermaid sequenceDiagram."""
    agents = []
    for call in calls:
        agent = call.get("agent") or "Unknown Agent"
        if agent not in agents:
            agents.append(agent)

    lines = ["sequenceDiagram", "    autonumber"]
    for agent in agents:
        lines.append(f"    participant {_participant_id(agent)} as {agent}")
    lines.append(f"    participant LLM as {model or 'LLM'}")
    lines.append("")

    previous_agent = None
    for index, call in enumerate(calls, start=1):
        agent = call.get("agent") or "Unknown Agent"
        agent_id = _participant_id(agent)
        task = call.get("task") or "task"
        prompt = call.get("prompt", "")
        response_text = call.get("response_text", "")
        error = call.get("error")

        if previous_agent and previous_agent != agent:
            lines.append(
                f"    Note over {_participant_id(previous_agent)},{agent_id}: "
                "previous task output passed as context"
            )
        lines.append("")

        task_label = _sanitize(str(task), 60)
        lines.append(f'    {agent_id}->>LLM: Call {index} · {_sanitize(agent, 40)} · {task_label}')
        preview = _sanitize(prompt, 90)
        if preview:
            lines.append(f'    Note over {agent_id},LLM: prompt ({len(prompt)} chars): {preview}')
        if error:
            lines.append(f"    LLM--x{agent_id}: FAILED - {_sanitize(str(error), 80)}")
        else:
            lines.append(
                f"    LLM-->>{agent_id}: response ({len(response_text)} chars)"
            )
            lines.append("")
        previous_agent = agent

    return "\n".join(lines)


def build_table(calls: list[dict[str, Any]]) -> str:
    """Render a Markdown summary table of the LLM calls."""
    lines = [
        "| # | Agent | Task | Prompt chars | Response chars | Tokens |",
        "|---|-------|------|--------------|----------------|--------|",
    ]
    for index, call in enumerate(calls, start=1):
        usage = call.get("usage") or {}
        total_tokens = usage.get("total_tokens", "-")
        lines.append(
            f"| {index} | {call.get('agent', '?')} | {_sanitize(str(call.get('task', '')), 60)} "
            f"| {len(call.get('prompt', ''))} | {len(call.get('response_text', ''))} "
            f"| {total_tokens} |"
        )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Generate an agent communication diagram from the JSONL trace log."
    )
    parser.add_argument(
        "--log",
        help="Path to agent_communications.jsonl (default: latest in --output-dir)",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("reports"),
        help="Directory containing the log and default output (default: reports)",
    )
    parser.add_argument(
        "--report",
        type=Path,
        help="Existing report .md to append the diagram section to",
    )
    parser.add_argument(
        "--output",
        type=Path,
        help="Write the diagram to this standalone .md file",
    )
    args = parser.parse_args()

    log_path = _latest_log(args.log, args.output_dir)
    calls = load_calls(log_path)
    if not calls:
        raise SystemExit(f"No LLM calls found in {log_path}")

    model = next((c.get("model") for c in calls if c.get("model")), "LLM")
    diagram = build_diagram(calls, model)
    table = build_table(calls)
    section = (
        "\n\n## Agent communication trace\n\n"
        f"Source log: `{log_path}`\n\n"
        "```mermaid\n" + diagram + "\n```\n\n"
        + table
        + "\n"
    )

    if args.report:
        with args.report.open("a", encoding="utf-8") as fh:
            fh.write(section)
        print(f"Appended communication trace to {args.report.resolve()}")
    else:
        output_path = args.output or (args.output_dir / "agent_communication_trace.md")
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            "# Agent Communication Trace\n" + section, encoding="utf-8"
        )
        print(f"Wrote {output_path.resolve()}")

    print("\n" + diagram)


if __name__ == "__main__":
    main()
