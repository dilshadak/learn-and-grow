
import argparse
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from crewai import Agent, Crew, LLM, Process, Task
from crewai.events.event_bus import crewai_event_bus
from crewai.events.types.llm_events import (
    LLMCallCompletedEvent,
    LLMCallFailedEvent,
    LLMCallStartedEvent,
)

from nvidiaAPI import NVIDIA_BASE_URL, NVIDIA_MODEL, get_rotated_api_key


# ==========================================
# 1. CONFIGURE LLM
# ==========================================

MAX_TOKENS = 1400
TEMPERATURE = 0.3


def create_llm() -> LLM:
    api_key, api_key_name, _ = get_rotated_api_key()
    print(f"[AGENT] Using API key: {api_key_name}")
    return LLM(
        model=NVIDIA_MODEL,
        custom_openai=True,
        base_url=NVIDIA_BASE_URL,
        api_key=api_key,
        temperature=TEMPERATURE,
        max_tokens=MAX_TOKENS,
    )


llm = create_llm()


def register_communication_log(log_path: Path) -> None:
    """Append every LLM call (prompt + response) to a JSONL trace file."""
    log_path.parent.mkdir(parents=True, exist_ok=True)

    def _write(record: dict[str, Any]) -> None:
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")

    @crewai_event_bus.on(LLMCallStartedEvent)
    def _on_llm_started(source: Any, event: LLMCallStartedEvent) -> None:
        _write({
            "type": "llm_call_started",
            "call_id": event.call_id,
            "agent": event.agent_role,
            "task": event.task_name,
            "model": event.model,
            "messages": event.messages,
        })

    @crewai_event_bus.on(LLMCallCompletedEvent)
    def _on_llm_completed(source: Any, event: LLMCallCompletedEvent) -> None:
        _write({
            "type": "llm_call_completed",
            "call_id": event.call_id,
            "agent": event.agent_role,
            "task": event.task_name,
            "model": event.model,
            "response": event.response,
            "usage": event.usage,
        })

    @crewai_event_bus.on(LLMCallFailedEvent)
    def _on_llm_failed(source: Any, event: LLMCallFailedEvent) -> None:
        _write({
            "type": "llm_call_failed",
            "call_id": event.call_id,
            "agent": event.agent_role,
            "task": event.task_name,
            "model": event.model,
            "error": event.error,
        })


# ==========================================
# 2. DEFINE AGENTS
# ==========================================

market_analyst = Agent(
    role="Market Research Analyst",

    goal=(
        "Identify the target market, customer needs "
        "and opportunities for an online Class 8 "
        "Mathematics course."
    ),

    backstory=(
        "You are an experienced education market "
        "researcher who understands parents, students "
        "and the online education industry."
    ),

    llm=llm,
    verbose=True,
    allow_delegation=False
)


marketing_strategist = Agent(
    role="Marketing Strategist",

    goal=(
        "Develop a practical marketing and pricing "
        "strategy for the mathematics course."
    ),

    backstory=(
        "You are a marketing expert specializing "
        "in education brands and digital campaigns."
    ),

    llm=llm,
    verbose=True,
    allow_delegation=False
)


business_consultant = Agent(
    role="Business Consultant",

    goal=(
        "Create a realistic and actionable course "
        "launch plan by combining market research "
        "and marketing recommendations."
    ),

    backstory=(
        "You are a senior education business consultant "
        "experienced in launching online academies."
    ),

    llm=llm,
    verbose=True,
    allow_delegation=False
)


# ==========================================
# 3. DEFINE TASKS
# ==========================================

market_research_task = Task(

    description="""
    Analyze the potential market for an online
    Class 8 Mathematics course in India.

    Identify:

    1. Target student and parent segments.
    2. Common learning difficulties.
    3. Parent expectations.
    4. Potential competitive advantages.
    5. Major market opportunities.

    Clearly distinguish assumptions from verified facts.
    """,

    expected_output=(
        "A structured market research report "
        "with customer segments, needs and opportunities."
    ),

    agent=market_analyst
)


marketing_task = Task(

    description="""
    Using the market research report:

    1. Propose course positioning.
    2. Suggest pricing models.
    3. Recommend marketing channels.
    4. Suggest student acquisition strategies.
    5. Propose promotional campaigns.

    Explain why each recommendation is suitable.
    Mark pricing and market estimates as hypotheses
    requiring validation.
    """,

    expected_output=(
        "A marketing strategy containing positioning, "
        "pricing, channels and promotional ideas."
    ),

    agent=marketing_strategist,

    context=[market_research_task]
)


launch_plan_task = Task(

    description="""
    Review the market research and marketing strategy.

    Prepare a comprehensive launch plan containing:

    1. Course launch positioning.
    2. Target customers.
    3. Proposed pricing.
    4. Marketing activities.
    5. A 30-day launch timeline.
    6. Key performance indicators.
    7. Risks and mitigation strategies.

    Identify any unsupported assumptions.
    """,

    expected_output=(
        "A final actionable 30-day course launch "
        "strategy in a professional report format."
    ),

    agent=business_consultant,

    context=[
        market_research_task,
        marketing_task
    ]
)


# ==========================================
# 4. CREATE CREW
# ==========================================

course_launch_crew = Crew(

    agents=[
        market_analyst,
        marketing_strategist,
        business_consultant
    ],

    tasks=[
        market_research_task,
        marketing_task,
        launch_plan_task
    ],

    process=Process.sequential,

    verbose=True
)


REPORT_TASKS = [
    "Market Research",
    "Marketing Strategy",
    "Course Launch Plan",
]


def create_report_key(title: str) -> str:
    title_slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    if not title_slug:
        title_slug = "course-launch-report"
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{title_slug}_{timestamp}_{uuid.uuid4().hex[:8]}"


def write_markdown_report(title: str, report_key: str, result: Any, output_dir: Path) -> Path:
    task_outputs = result.tasks_output
    if len(task_outputs) != len(REPORT_TASKS):
        raise ValueError(
            f"Expected {len(REPORT_TASKS)} task outputs, received {len(task_outputs)}."
        )

    sections = []
    for index, (task_name, task_output) in enumerate(
        zip(REPORT_TASKS, task_outputs),
        start=1,
    ):
        agent_name = getattr(task_output, "agent", "CrewAI agent")
        content = getattr(task_output, "raw", None)
        if not isinstance(content, str) or not content.strip():
            raise ValueError(f"{task_name} task returned no text output.")
        sections.append(
            f"### Task {index}: {task_name}\n\n"
            f"**Agent:** {agent_name}\n\n{content.strip()}"
        )

    final_output = getattr(result, "raw", None)
    if not isinstance(final_output, str) or not final_output.strip():
        raise ValueError("CrewAI returned no final text output.")

    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
    report = f"""# {title}

**Report key:** `{report_key}`  
**Generated:** {generated_at}  
**LLM:** `{llm.model}`

## Agent and task communications

{"\n\n".join(sections)}

## Final output

{final_output.strip()}
"""

    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / f"{report_key}.md"
    report_path.write_text(report, encoding="utf-8")
    return report_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Create a three-task course launch report using NVIDIA and CrewAI."
    )
    parser.add_argument(
        "--title",
        default="Online Class 8 Mathematics Course Launch Plan",
        help="Title used in the report and its unique filename",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("reports"),
        help="Directory for generated Markdown reports (default: reports)",
    )
    args = parser.parse_args()
    title = args.title.strip()
    if not title:
        parser.error("--title cannot be empty")

    report_key = create_report_key(title)
    comm_log_path = args.output_dir / "agent_communications.jsonl"
    register_communication_log(comm_log_path)
    result = course_launch_crew.kickoff()
    report_path = write_markdown_report(title, report_key, result, args.output_dir)

    print("\n========== FINAL LAUNCH PLAN ==========")
    print(result.raw)
    print(f"\nReport key: {report_key}")
    print(f"Markdown report saved to: {report_path.resolve()}")


if __name__ == "__main__":
    main()
