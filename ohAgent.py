import argparse
import sys
from pathlib import Path

from pydantic import SecretStr

from openhands.sdk import LLM, Agent, Conversation, Tool
from openhands.tools.file_editor import FileEditorTool
from openhands.tools.task_tracker import TaskTrackerTool
from openhands.tools.terminal import TerminalTool


WORKSPACE = Path(__file__).resolve().parent / "workspace"

def main() -> int:
    parser = argparse.ArgumentParser(description="Run a task file with the OpenHands agent.")
    parser.add_argument("--task", required=True, help="Path to the task text file.")
    args = parser.parse_args()

    task_path = Path(args.task)
    if not task_path.is_file():
        print(f"Task file not found: {task_path}", file=sys.stderr)
        return 1
    task_description = task_path.read_text(encoding="utf-8").strip()
    if not task_description:
        print(f"Task file is empty: {task_path}", file=sys.stderr)
        return 1

    # The local geminiAPI.py proxy (port 8020) handles all key rotation.
    # ohAgent just needs to point at it like an OpenAI-compatible endpoint.
    llm = LLM(
        model="ollama/qwen2.5-coder:32b",
        # api_key=SecretStr("local-proxy"),  # Proxy ignores this; it uses .env keys
        base_url="http://192.168.1.5:8080",
        temperature=0.0,
        reasoning_effort=None,
    )

    # llm = LLM(
    #     model="openai/gemini-3.8-flash",
    #     api_key=SecretStr("local-proxy"),  # Proxy ignores this; it uses .env keys
    #     base_url="http://127.0.0.1:8020/v1",
    #     timeout=180,
    # )
    agent = Agent(
        llm=llm,
        tools=[
            Tool(name=TerminalTool.name),
            Tool(name=FileEditorTool.name),
            Tool(name=TaskTrackerTool.name),
        ],
    )

    WORKSPACE.mkdir(exist_ok=True)
    conversation = Conversation(agent=agent, workspace=str(WORKSPACE))
    print(f"Starting OpenHands Agent in {WORKSPACE}...")
    conversation.send_message(task_description)
    conversation.run()
    print("OpenHands task execution completed!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
