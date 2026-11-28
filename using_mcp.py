import asyncio
import json
import logging
import shlex
import sys
from fastmcp import Client
from nvidiaAPI import call_nvidia_api

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

logging.basicConfig(
    level=logging.WARNING,  # Keep CLI clean; switch to INFO for debugging
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("mcp_client")

# SERVER_URL = "http://localhost:8005/sse"
SERVER_URL = "http://localhost:8006/mcp"


def convert_mcp_tool_to_openai(mcp_tool) -> dict:
    """Convert an MCP Tool schema into OpenAI function-calling format."""
    return {
        "type": "function",
        "function": {
            "name": mcp_tool.name,
            "description": mcp_tool.description or "",
            "parameters": mcp_tool.input_schema,
        },
    }


async def run_agent_turn(
    client: Client,
    messages: list[dict],
    openai_tools: list[dict],
    available_tools: dict,
    max_iterations: int = 8,
) -> str:
    """Execute the LLM <-> MCP tool-calling loop until a final text answer is produced."""
    for _ in range(max_iterations):
        response = call_nvidia_api(messages, tools=openai_tools)
        message = response["choices"][0]["message"]
        tool_calls = message.get("tool_calls")

        if not tool_calls:
            content = (message.get("content") or "").strip()
            if content:
                messages.append({"role": "assistant", "content": content})
                return content

            # Nudge model if it returned an empty message
            messages.append({
                "role": "user",
                "content": "Please summarize the final answer based on the tool outputs above.",
            })
            continue

        # Record assistant's tool call request in history
        messages.append(message)

        for tool_call in tool_calls:
            fn_name = tool_call["function"]["name"]
            raw_args = tool_call["function"].get("arguments") or "{}"

            try:
                fn_args = json.loads(raw_args)
            except json.JSONDecodeError as err:
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call["id"],
                    "content": f"Error: Invalid JSON arguments ({err}). Retry with valid JSON.",
                })
                continue

            if fn_name not in available_tools:
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call["id"],
                    "content": f"Error: Tool '{fn_name}' does not exist.",
                })
                continue

            try:
                result = await client.call_tool(fn_name, fn_args)
                output = (
                    result.data
                    if getattr(result, "data", None) is not None
                    else (result.content[0].text if result.content else "")
                )
                tool_text = json.dumps(output) if isinstance(output, (dict, list)) else str(output)
            except Exception as err:
                # Feed validation/runtime errors back so the LLM can explain or self-correct
                tool_text = f"Tool execution error: {err}"

            messages.append({
                "role": "tool",
                "tool_call_id": tool_call["id"],
                "content": tool_text,
            })

    return "Stopped: Maximum tool-call iterations reached."


async def main():
    print(f"Connecting to MCP server at {SERVER_URL}...")
    async with Client(SERVER_URL) as client:
        # 1. Lightweight discovery at startup (metadata only)
        tools = await client.list_tools()
        openai_tools = [convert_mcp_tool_to_openai(t) for t in tools]
        available_tools = {t.name: t for t in tools}

        resources = {str(r.uri): r for r in await client.list_resources()}
        prompts = {p.name: p for p in await client.list_prompts()}

        print("\n=== MCP Session Ready ===")
        print(f"Tools     : {', '.join(available_tools.keys())}")
        print(f"Resources : {', '.join(resources.keys())}  (attach with @uri)")
        print(f"Prompts   : {', '.join(prompts.keys())}  (invoke with /name args)")
        print("Commands  : /help | /clear | /exit\n")

        system_prompt = (
            "You are a precise assistant with access to mathematical and text-processing tools. "
            "Always use the provided tools for calculations and string operations rather than mental math."
        )
        messages = [{"role": "system", "content": system_prompt}]

        while True:
            try:
                user_input = input("You: ").strip()
            except (EOFError, KeyboardInterrupt):
                print("\nExiting.")
                break

            if not user_input:
                continue
            if user_input.lower() in {"/exit", "exit", "quit"}:
                break
            if user_input.lower() == "/clear":
                messages = [{"role": "system", "content": system_prompt}]
                print("Conversation history cleared.\n")
                continue
            if user_input.lower() == "/help":
                print("Usage examples:")
                print("  Normal + Tools : What is (145 * 32) / 16 and how many words are in 'Hello MCP world'?")
                print("  With Resource  : Check @config://math-limits and compute the square root of -9")
                print("  With Prompt    : /calculate power 2 10")
                print("  With Prompt    : /stats_report \"12, 45, 7, 89, 34\"\n")
                continue

            # 2A. User triggered an MCP Prompt template (/prompt_name arg1 arg2 ...)
            if user_input.startswith("/"):
                tokens = shlex.split(user_input[1:])
                prompt_name, raw_values = tokens[0], tokens[1:]

                if prompt_name not in prompts:
                    print(f"Unknown prompt '/{prompt_name}'. Available: {list(prompts.keys())}\n")
                    continue

                prompt_def = prompts[prompt_name]
                arg_names = [a.name for a in (prompt_def.arguments or [])]
                prompt_args = dict(zip(arg_names, raw_values))

                rendered = await client.get_prompt(prompt_name, prompt_args)
                for m in rendered.messages:
                    text = getattr(m.content, "text", str(m.content))
                    messages.append({"role": m.role, "content": text})

            # 2B. Standard message with optional on-demand @resource loading
            else:
                attached_blocks = []
                for word in user_input.split():
                    if word.startswith("@"):
                        candidate_uri = word[1:].rstrip(".,?!;:")
                        if candidate_uri in resources:
                            contents = await client.read_resource(candidate_uri)
                            body = "\n".join(
                                getattr(c, "text", "") for c in contents if getattr(c, "text", None)
                            )
                            attached_blocks.append(f"[Resource: {candidate_uri}]\n{body}")

                if attached_blocks:
                    messages.append({
                        "role": "system",
                        "content": "Context loaded from requested resources:\n\n" + "\n\n".join(attached_blocks),
                    })
                messages.append({"role": "user", "content": user_input})

            # 3. Run LLM + MCP tool execution loop
            reply = await run_agent_turn(client, messages, openai_tools, available_tools)
            print(f"\nAgent: {reply}\n")


if __name__ == "__main__":
    asyncio.run(main())