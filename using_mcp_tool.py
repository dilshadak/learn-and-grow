import os
import json
import requests
from fastmcp import Client
from dotenv import load_dotenv
load_dotenv()

api_key = os.environ.get("NVIDIA_API_KEY_1")

def convert_mcp_tool_to_openai(mcp_tool):
    """
    Convert an MCP tool to OpenAI tool format.
    MCP uses .input_schema, OpenAI expects parameters.
    """
    return {
        "type": "function",
        "function": {
            "name": mcp_tool.name,
            "description": mcp_tool.description,
            "parameters": mcp_tool.input_schema,
        }
    }

async def ask_agent(question: str):
    """
    Main function to handle the agent interaction.
    Connects to MCP server, gets tools, asks LLM, and executes tools if needed.
    """
    # Option 2: Connect to running MCP server via SSE transport
    # Make sure the MCP server is running with: python MCP_Server.py
    server_url = "http://localhost:8005/sse"
    
    print(f"Connecting to MCP Server via SSE at {server_url}...")
    
    async with Client(server_url) as client:
        # 1. Fetch available tools from the server
        tools = await client.list_tools()

        # Convert MCP tools to OpenAI format
        openai_tools = [convert_mcp_tool_to_openai(tool) for tool in tools]

        # Create a dictionary for easy validation later
        available_tools = {tool.name: tool for tool in tools}
        print(f"Available tools: {list(available_tools.keys())}")

        # 2. Construct the initial prompt for the LLM
        system_prompt = """
        You are a helpful assistant with access to tools for various operations.
        Use the appropriate tool when the user asks for specific tasks.
        """

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": question}
        ]

        print("Sending initial prompt to LLM with tools")
        NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
        invoke_url = f"{NVIDIA_BASE_URL}/chat/completions"

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        payload = {
            "model": "nvidia/nemotron-3.5-bolt-e4b",
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 1024,
            "stream": False,
        }

        if openai_tools:
            payload["tools"] = openai_tools

        response = requests.post(invoke_url, headers=headers, json=payload, stream=False, timeout=300)
        result = response.json()
        print(f"Response: {result}")

        # If the model requested tool calls, execute them once and ask again
        message = result["choices"][0]["message"]
        tool_calls = message.get("tool_calls")

        if tool_calls:
            messages.append(message)

            for tool_call in tool_calls:
                function_name = tool_call["function"]["name"]
                function_args = json.loads(tool_call["function"]["arguments"])
                print(f"Calling MCP tool: {function_name} | args: {function_args}")

                tool_result = await client.call_tool(function_name, function_args)
                print(f"Tool result: {tool_result.data}")

                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call["id"],
                    "content": str(tool_result.data),
                })

            payload["messages"] = messages
            response = requests.post(invoke_url, headers=headers, json=payload, stream=False, timeout=300)
            result = response.json()
            print(f"Final response: {result}")

        return result

if __name__ == "__main__":
    import asyncio
    asyncio.run(ask_agent("What is 2 + 2?"))
