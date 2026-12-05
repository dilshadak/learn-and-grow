
import argparse
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import TypedDict, List

from langgraph.graph import StateGraph, START, END


RESEARCH_TOPIC_SUGGESTIONS = [
    "Evaluate the feasibility of using AI to predict student academic performance",
    "Assess whether AI-powered personalized tutoring improves student learning outcomes",
    "Evaluate AI early-warning systems for identifying students at risk of dropping out",
    "Investigate bias and fairness in AI-based student assessment and prediction",
    "Assess privacy-preserving methods for educational data analytics",
    "Study how generative AI affects critical thinking and independent learning",
]


def call_llm(messages: List[dict], max_tokens: int = 1200) -> str:
    """Call the NVIDIA chat-completions helper and return its text response."""
    from nvidiaAPI import call_nvidia_api

    response = call_nvidia_api(messages, temperature=0.3, max_tokens=max_tokens)
    try:
        content = response["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as error:
        raise ValueError("NVIDIA API returned an unexpected response shape.") from error
    if not isinstance(content, str) or not content.strip():
        raise ValueError("NVIDIA API returned an empty or non-text response.")
    return content.strip()


# ==========================================
# SHARED STATE
# ==========================================

class ResearchState(TypedDict):
    topic: str
    analyst_findings: str
    reviewer_feedback: str
    review_approved: bool
    revision_count: int
    max_revisions: int
    final_recommendation: str
    conversation: List[str]


# ==========================================
# AGENT 1: RESEARCH ANALYST
# ==========================================

def research_analyst(state: ResearchState):

    print("\n[AGENT 1] Research Analyst working...")

    revision_context = ""
    if state["revision_count"] > 0:
        print("[AGENT 1] Revising based on reviewer feedback...")
        revision_context = (
            "\nRevise your earlier analysis using this reviewer feedback:\n"
            f"{state['reviewer_feedback']}\n"
            f"Earlier analysis:\n{state['analyst_findings']}\n"
        )

    findings = call_llm([
        {
            "role": "system",
            "content": (
                "You are a research analyst. Evaluate the feasibility of the "
                "research topic. Identify research opportunities, potential "
                "benefits, evidence needed, practical challenges, and ethical "
                "risks. Be balanced; distinguish established evidence from "
                "assumptions and do not invent citations."
            ),
        },
        {
            "role": "user",
            "content": f"Research topic: {state['topic']}\n{revision_context}",
        },
    ])

    conversation = state["conversation"] + [
        "Research Analyst:\n" + findings
    ]

    return {
        "analyst_findings": findings,
        "conversation": conversation
    }


# ==========================================
# AGENT 2: CRITICAL REVIEWER
# ==========================================

def critical_reviewer(state: ResearchState):

    print("\n[AGENT 2] Critical Reviewer evaluating findings...")

    review_response = call_llm([
        {
            "role": "system",
            "content": (
                "You are a critical reviewer. Assess the analyst's findings "
                "for unsupported claims, omissions, limitations, and "
                "practical or ethical risks. Check that privacy, bias, "
                "validity, and the proposed use of predictions are substantively "
                "addressed. Approve only if the analysis is sufficiently "
                "balanced. Return only JSON with this shape: "
                '{"approved": true or false, "feedback": "specific feedback"}'
            ),
        },
        {
            "role": "user",
            "content": (
                f"Research topic: {state['topic']}\n"
                f"Analyst findings:\n{state['analyst_findings']}"
            ),
        },
    ], max_tokens=800)
    try:
        review = json.loads(review_response)
        approved = review["approved"]
        feedback = review["feedback"]
    except (json.JSONDecodeError, KeyError, TypeError) as error:
        raise ValueError(
            "Critical Reviewer must return JSON containing approved and feedback."
        ) from error
    if not isinstance(approved, bool) or not isinstance(feedback, str):
        raise ValueError(
            "Critical Reviewer JSON must contain a boolean approved and string feedback."
        )

    print("[AGENT 2] Feedback:", feedback)

    conversation = state["conversation"] + [
        "Critical Reviewer (approved: "
        + str(approved)
        + "):\n"
        + feedback
    ]

    return {
        "reviewer_feedback": feedback,
        "review_approved": approved,
        "conversation": conversation
    }


# ==========================================
# CONDITIONAL ROUTER
# ==========================================

def review_decision(state: ResearchState):

    if state["review_approved"]:
        print("\n[ROUTER] Review approved.")
        return "advisor"

    if state["revision_count"] < state["max_revisions"]:
        print("\n[ROUTER] Revision required.")
        return "revise"

    print("\n[ROUTER] Maximum revisions reached.")
    return "advisor"


# ==========================================
# REVISION NODE
# ==========================================

def prepare_revision(state: ResearchState):

    print("\n[REVISION] Sending feedback to Analyst...")

    return {
        "revision_count": state["revision_count"] + 1
    }


# ==========================================
# AGENT 3: RESEARCH ADVISOR
# ==========================================

def research_advisor(state: ResearchState):

    print("\n[AGENT 3] Research Advisor preparing recommendation...")

    recommendation = call_llm([
        {
            "role": "system",
            "content": (
                "You are a research advisor. Synthesize the analyst's findings "
                "and critical review into a clear final recommendation. State "
                "the feasibility conclusion, key conditions and risks, and "
                "practical next steps. If the review is not approved, do not "
                "recommend proceeding to a pilot without further review."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Research topic: {state['topic']}\n"
                f"Analyst findings:\n{state['analyst_findings']}\n"
                f"Reviewer approved: {state['review_approved']}\n"
                f"Reviewer feedback:\n{state['reviewer_feedback']}\n"
                f"Revision count: {state['revision_count']}"
            ),
        },
    ])

    conversation = state["conversation"] + [
        "Research Advisor:\n" + recommendation
    ]

    return {
        "final_recommendation": recommendation,
        "conversation": conversation
    }


# ==========================================
# BUILD LANGGRAPH
# ==========================================

graph = StateGraph(ResearchState)

graph.add_node("analyst", research_analyst)
graph.add_node("reviewer", critical_reviewer)
graph.add_node("revision", prepare_revision)
graph.add_node("advisor", research_advisor)

graph.add_edge(START, "analyst")
graph.add_edge("analyst", "reviewer")

graph.add_conditional_edges(
    "reviewer",
    review_decision,
    {
        "revise": "revision",
        "advisor": "advisor"
    }
)

graph.add_edge("revision", "analyst")
graph.add_edge("advisor", END)


# ==========================================
# COMPILE
# ==========================================

app = graph.compile()


# ==========================================
# RUN
# ==========================================

def run_research(topic: str):
    initial_state = {
        "topic": topic,
        "analyst_findings": "",
        "reviewer_feedback": "",
        "review_approved": False,
        "revision_count": 0,
        "max_revisions": 2,
        "final_recommendation": "",
        "conversation": [],
    }
    return app.invoke(initial_state)


def choose_research_topic() -> str:
    print("\nSuggested research topics:")
    for index, suggestion in enumerate(RESEARCH_TOPIC_SUGGESTIONS, start=1):
        print(f"{index}. {suggestion}")
    custom_option = len(RESEARCH_TOPIC_SUGGESTIONS) + 1
    print(f"{custom_option}. Enter your own topic")

    while True:
        selection = input(f"Select 1-{custom_option}: ").strip()
        if selection.isdigit():
            selected_index = int(selection)
            if 1 <= selected_index <= len(RESEARCH_TOPIC_SUGGESTIONS):
                return RESEARCH_TOPIC_SUGGESTIONS[selected_index - 1]
            if selected_index == custom_option:
                topic = input("Enter your research topic: ").strip()
                if topic:
                    return topic
                print("The research topic cannot be empty.")
                continue
        print(f"Enter a number from 1 to {custom_option}.")


def create_report_key(topic: str) -> str:
    topic_slug = re.sub(r"[^a-z0-9]+", "-", topic.lower()).strip("-")
    if not topic_slug:
        topic_slug = "research-review"
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{topic_slug}_{timestamp}_{uuid.uuid4().hex[:8]}"


def write_review_report(topic: str, result: ResearchState, output_path: Path) -> None:
    communication_sections = []
    for message in result["conversation"]:
        heading, separator, content = message.partition(":\n")
        if not separator:
            heading, _, content = message.partition(": ")
        communication_sections.append(f"### {heading}\n\n{content.strip()}")

    report = f"""# Research Feasibility Review

**Topic:** {topic}
**Generated:** {datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %Z")}
**Review status:** {"Approved" if result["review_approved"] else "Not approved"}
**Analyst revisions:** {result["revision_count"]}

## Final recommendation

{result["final_recommendation"].strip()}

## Agent communications

{"\n\n".join(communication_sections)}

## Review note

This report is an AI-generated research synthesis. Verify factual claims and
consult primary research sources before relying on its conclusions.
"""
    output_path.write_text(report, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Research a topic using three collaborating NVIDIA LLM agents."
    )
    parser.add_argument(
        "--topic",
        help="Research topic to evaluate (if omitted, choose from suggestions or enter your own)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Markdown report path (default: reports/research_review_<topic>_<timestamp>_<id>.md)",
    )
    args = parser.parse_args()
    topic = args.topic.strip() if args.topic else choose_research_topic()
    if not topic:
        parser.error("--topic cannot be empty")

    output_path = args.output or (
        Path("reports") / f"research_review_{create_report_key(topic)}.md"
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)

    result = run_research(topic)
    write_review_report(topic, result, output_path)

    print("\n" + "=" * 55)
    print("FINAL RESEARCH RECOMMENDATION")
    print("=" * 55)
    print(result["final_recommendation"])

    print(f"\nFull agent review saved to: {output_path.resolve()}")
