"""Sample agent with tool calling using LangChain and the NVIDIA API."""

import argparse
import operator
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI

from nvidiaAPI import NVIDIA_BASE_URL, NVIDIA_MODEL, get_rotated_api_key

MAX_TOOL_ITERATIONS = 6
MAX_TOKENS = 1400
TEMPERATURE = 0.3


# ==========================================
# 1. TOOLS (LangChain @tool decorator
#    auto-generates the function schema from
#    the signature and docstring)
# ==========================================

@tool
def add(a: float, b: float) -> str:
    """Add two numbers."""
    return str(operator.add(a, b))


@tool
def subtract(a: float, b: float) -> str:
    """Subtract the second number from the first."""
    return str(operator.sub(a, b))


@tool
def multiply(a: float, b: float) -> str:
    """Multiply two numbers."""
    return str(operator.mul(a, b))


@tool
def divide(a: float, b: float) -> str:
    """Divide the first number by the second."""
    if b == 0:
        return "Error: division by zero."
    return str(operator.truediv(a, b))


TOOLS = [add, subtract, multiply, divide]

SYSTEM_PROMPT = (
    "You are a helpful assistant with access to basic math tools. "
    "Use the add, subtract, multiply, and divide tools whenever the user "
    "asks for a calculation. After receiving tool results, answer the "
    "user in plain text."
)


# ==========================================
# 2. LLM (NVIDIA OpenAI-compatible endpoint)
# ==========================================

def create_llm() -> ChatOpenAI:
    api_key, api_key_name, _ = get_rotated_api_key()
    print(f"[AGENT] Using API key: {api_key_name}")
    return ChatOpenAI(
        model=NVIDIA_MODEL,
        api_key=api_key,
        base_url=NVIDIA_BASE_URL,
        temperature=TEMPERATURE,
        max_tokens=MAX_TOKENS,
    )


# ==========================================
# 3. AGENT LOOP
# ==========================================

def run_agent(user_query: str) -> str:
    """Run the tool-calling agent loop until a final text answer is produced."""
    llm = create_llm().bind_tools(TOOLS)
    messages: list[Any] = [
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=user_query),
    ]

    for iteration in range(MAX_TOOL_ITERATIONS):
        response = llm.invoke(messages)

        if not isinstance(response, AIMessage) or not response.tool_calls:
            content = response.content if isinstance(response.content, str) else ""
            if not content.strip():
                raise ValueError("LLM returned an empty or non-text response.")
            return content.strip()

        messages.append(response)
        for tool_call in response.tool_calls:
            print(f"[TOOL CALL] {tool_call['name']}({tool_call['args']})")
            try:
                result = _dispatch(tool_call)
            except Exception as error:  # surface tool errors back to the model
                result = f"Error: {error}"
            print(f"[TOOL RESULT] {result}")
            messages.append(
                ToolMessage(
                    content=str(result),
                    tool_call_id=tool_call["id"],
                )
            )

        print(f"[AGENT] tool round {iteration + 1} complete, requesting final answer...")

    raise RuntimeError(
        f"Agent exceeded the maximum of {MAX_TOOL_ITERATIONS} tool-calling rounds."
    )


def _dispatch(tool_call: dict[str, Any]) -> Any:
    """Look up a LangChain tool by name and invoke it with parsed args."""
    for t in TOOLS:
        if t.name == tool_call["name"]:
            return t.invoke(tool_call["args"])
    raise ValueError(f"unknown tool '{tool_call['name']}'")


# ==========================================
# 4. ENTRY POINT
# ==========================================

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Run a tool-calling agent using LangChain and the NVIDIA API."
    )
    parser.add_argument(
        "--query",
        "-q",
        help="Question for the agent (if omitted, you will be prompted)",
    )
    args = parser.parse_args()

    query = args.query.strip() if args.query else input("Ask the agent: ").strip()
    if not query:
        parser.error("query cannot be empty")

    print(f"\n[AGENT] Model: {NVIDIA_MODEL}\nQuery: {query}\n")
    answer = run_agent(query)

    print("\n" + "=" * 55)
    print("FINAL ANSWER")
    print("=" * 55)
    print(answer)
