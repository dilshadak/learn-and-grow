import asyncio
import json
import sys
from fastmcp import Client
from nvidiaAPI import call_nvidia_api

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

DEEPWIKI_URL = "https://mcp.deepwiki.com/mcp"


def convert_mcp_tool_to_openai(mcp_tool) -> dict:
    """Convert an MCP tool schema into OpenAI function-calling format."""
    return {
        "type": "function",
        "function": {
            "name": mcp_tool.name,
            "description": mcp_tool.description or "",
            "parameters": mcp_tool.input_schema,
        },
    }


def extract_tool_text(result) -> str:
    """Safely extract text/JSON output from a FastMCP CallToolResult."""
    if getattr(result, "data", None) is not None:
        return json.dumps(result.data) if isinstance(result.data, (dict, list)) else str(result.data)
    if getattr(result, "content", None):
        return "\n".join(
            getattr(block, "text", str(block)) for block in result.content
        )
    return ""


async def ask_deepwiki_agent(
    client: Client,
    messages: list[dict],
    openai_tools: list[dict],
    available_tools: dict,
    max_iterations: int = 8,
) -> str:
    """Run the LLM <-> DeepWiki MCP tool-calling loop."""
    for _ in range(max_iterations):
        response = call_nvidia_api(messages, tools=openai_tools)
        message = response["choices"][0]["message"]
        tool_calls = message.get("tool_calls")

        if not tool_calls:
            content = (message.get("content") or "").strip()
            if content:
                messages.append({"role": "assistant", "content": content})
                return content

            messages.append({
                "role": "user",
                "content": "Summarize the final answer based on the DeepWiki results above.",
            })
            continue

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
                    "content": f"Error: Invalid JSON arguments ({err}).",
                })
                continue

            if fn_name not in available_tools:
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call["id"],
                    "content": f"Error: Unknown tool '{fn_name}'.",
                })
                continue

            print(f"  [Calling DeepWiki -> {fn_name}({fn_args})]")
            try:
                result = await client.call_tool(fn_name, fn_args)
                tool_output = extract_tool_text(result)
            except Exception as err:
                tool_output = f"Tool execution error: {err}"

            messages.append({
                "role": "tool",
                "tool_call_id": tool_call["id"],
                "content": tool_output,
            })

    return "Stopped: Maximum tool-call iterations reached."


async def main():
    print(f"Connecting to DeepWiki MCP at {DEEPWIKI_URL}...")
    async with Client(DEEPWIKI_URL) as client:
        # 1. Discover tools
        tools = await client.list_tools()
        openai_tools = [convert_mcp_tool_to_openai(t) for t in tools]
        available_tools = {t.name: t for t in tools}

        # 2. Safely check optional primitives (DeepWiki is tools-only)
        try:
            resources = await client.list_resources()
        except Exception:
            resources = []

        try:
            prompts = await client.list_prompts()
        except Exception:
            prompts = []

        print(f"Connected! Tools: {list(available_tools.keys())}")
        print(f"Resources: {len(resources)} | Prompts: {len(prompts)}")
        print("Ask about any public GitHub repo (e.g., 'owner/repo'). Type 'exit' to quit.\n")

        system_prompt = (
            "You are a software architecture assistant connected to DeepWiki MCP. "
            "Whenever the user asks about a GitHub repository, use DeepWiki's tools "
            "(read_wiki_structure, read_wiki_contents, ask_question) with the exact 'owner/repo' name."
        )
        messages = [{"role": "system", "content": system_prompt}]

        while True:
            user_input = input("You: ").strip()
            if not user_input:
                continue
            if user_input.lower() in {"exit", "quit", "/exit"}:
                break

            messages.append({"role": "user", "content": user_input})
            reply = await ask_deepwiki_agent(client, messages, openai_tools, available_tools)
            print(f"\nAgent:\n{reply}\n")


if __name__ == "__main__":
    asyncio.run(main())