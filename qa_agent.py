"""Simple question-answering agent that runs in a loop.

Uses the same NVIDIA OpenAI-compatible endpoint as agent_tool.py.
Memory can be toggled on/off: with memory on, the full conversation
history is sent with each question; with memory off, only the current
question is sent.
"""

import argparse

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from nvidiaAPI import NVIDIA_BASE_URL, NVIDIA_MODEL, get_rotated_api_key

MAX_TOKENS = 1400
TEMPERATURE = 0.3

SYSTEM_PROMPT = (
    "You are a helpful assistant. Answer the user's questions clearly "
    "and concisely."
)

EXIT_COMMANDS = {"exit", "quit", "q"}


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


def ask(llm: ChatOpenAI, history: list, question: str, use_memory: bool) -> str:
    """Send the question to the LLM and return the text answer."""
    messages = [SystemMessage(content=SYSTEM_PROMPT)]
    if use_memory:
        messages.extend(history)
    messages.append(HumanMessage(content=question))

    response = llm.invoke(messages)
    answer = response.content if isinstance(response.content, str) else ""
    if not answer.strip():
        raise ValueError("LLM returned an empty or non-text response.")

    if use_memory:
        history.append(HumanMessage(content=question))
        history.append(AIMessage(content=answer.strip()))
    return answer.strip()


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run a simple Q&A agent loop with optional memory."
    )
    parser.add_argument(
        "--memory",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Keep conversation history between questions (default: on; "
             "use --no-memory to drop it)",
    )
    args = parser.parse_args()

    llm = create_llm()
    history: list = []
    use_memory = args.memory

    print(f"Model: {NVIDIA_MODEL}")
    print(f"Memory: {'ON' if use_memory else 'OFF'}")
    print("Commands: /memory on|off, /clear, exit")
    print("-" * 55)

    while True:
        try:
            question = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break

        if not question:
            continue
        if question.lower() in EXIT_COMMANDS:
            break

        if question.lower() == "/clear":
            history.clear()
            print("[AGENT] Memory cleared.")
            continue
        if question.lower().startswith("/memory"):
            parts = question.lower().split()
            if len(parts) == 2 and parts[1] in {"on", "off"}:
                use_memory = parts[1] == "on"
                if not use_memory:
                    history.clear()
                print(f"[AGENT] Memory {'ON' if use_memory else 'OFF'}.")
            else:
                print("[AGENT] Usage: /memory on|off")
            continue

        try:
            answer = ask(llm, history, question, use_memory)
        except Exception as error:
            print(f"[AGENT] Error: {error}")
            continue

        print(f"\nAgent: {answer}")

    print("\nGoodbye!")


if __name__ == "__main__":
    main()
