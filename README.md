# MCP Server & Usage Guide

This repository contains the setup instructions and execution commands for running the MCP project using Python 3.12 and `uv`.

---

## Prerequisites

Ensure you have the following installed on your system:

- **Python 3.12**: [Download Python 3.12](https://www.python.org/downloads/)

- **uv**: A fast Python package installer and resolver. Install via standard pip or curl:
  
  ```bash
  pip install uv
  ```

---

## Prerequisites & API Key Configuration

1. - **Log In or Sign Up:** Go to the [NVIDIA Build Console](https://build.nvidia.com/settings/api-keys) or the [NVIDIA NGC Key Page](https://org.ngc.nvidia.com/setup/api-keys). Log in using your email or Google account. 
   
   - **Complete Verification:** If you are setting up a new developer account, complete the required email and phone number authentication to unlock the developer area. 
   
   - **Generate the Key:**
     
     - Click the **Generate API Key** (or **Generate Personal Key**) button.
     - Enter a descriptive name for your key so you know what project it belongs to.
     - Set your preferred expiration limit (e.g., *Never Expire* or *12 months*).
     - Ensure relevant services like *NGC Catalog* and *Public API Endpoints* are selected. 
   
   - **Save the Key Securely:** Click **Generate**. Copy the API key string (which typically begins with `NVAPI`) and save it immediately in a private, secure location. 

---

## Installation & Environment Setup

Follow these steps to set up the project environment inside the `aiAgent` directory:

1. **Create project directory & navigate into it:**
   
   ```bash
   mkdir mcp
   cd mcp
   ```

2. **Initialize `uv` project:**
   
   ```bash
   uv init
   ```

3. **Create a Python 3.12 virtual environment:**
   
   ```bash
   uv venv --python 3.12
   ```

4. **Create activation shortcut (Windows):**
   
   ```cmd
   echo .venv\Scripts\activate > activate.bat
   ```

5. **Activate environment & install dependencies:**
   
   ```cmd
   call activate.bat
   uv pip install -r requirements.txt
   ```

---

## A Simple MCP Server: Add two number

### Run the server

```bash
python MCP_Server_Tool.py
```

### Use the tool

```bash
python using_mcp_tool.py
```

### Expected Output

```bash
Connecting to MCP Server via SSE at http://localhost:8005/sse...
Available tools: ['add']
Sending initial prompt to LLM with tools
Response: {'id': 'chatcmpl-5e21eef8-863d-40de-9555-2ced30f23b9c', 'choices': [{'index': 0, 'message': {'content': None, 'refusal': None, 'tool_calls': [{'id': 'call-81578b25-1669-4267-b79d-1a50fdc5d010', 'type': 'function', 'function': {'name': 'add', 'arguments': '{"a":2,"b":2}'}}], 'role': 'assistant'}, 'finish_reason': 'tool_calls', 'logprobs': None}], 'created': 1795839506, 'model': 'nvidia/nemotron-3.5-bolt-e4b', 'object': 'chat.completion', 'usage': {'prompt_tokens': 100, 'completion_tokens': 15, 'total_tokens': 115, 'prompt_tokens_details': {'cached_tokens': 0}, 'completion_tokens_details': {'reasoning_tokens': 0}}}
Calling MCP tool: add | args: {'a': 2, 'b': 2}
Tool result: 4
Final response: {'id': 'chatcmpl-c5d5ce12-68a2-435c-9e42-4e7dd02c4cc7', 'choices': [{'index': 0, 'message': {'content': 'The answer is 4.', 'refusal': None, 'role': 'assistant'}, 'finish_reason': 'stop', 'logprobs': None}], 'created': 1795839507, 'model': 'nvidia/nemotron-3.5-bolt-e4b', 'object': 'chat.completion', 'usage': {'prompt_tokens': 126, 'completion_tokens': 7, 'total_tokens': 133, 'prompt_tokens_details': {'cached_tokens': 96}, 'completion_tokens_details': {'reasoning_tokens': 0}}}
```

## MCP Server with tool, resource and prompt

### Run the MCP Server

```bash
python MCP_Server.py
```

### Use the tool

```bash
python using_mcp.py
```

### You should see output like this:

```bash
Tools     : add, subtract, multiply, divide, power, modulo, square_root, analyze_stats, word_count, reverse_string
Resources : info://server, config://math-limits  (attach with @uri)
Prompts   : calculate, stats_report  (invoke with /name args)
Commands  : /help | /clear | /exit
```

### Usage of the Agent with MCP Server

#### Math Operations

1. Add 12 with 34 and give me result showing steps
2. Add 56 with 78 and then multiply the result with 2. Show me the steps along with result
3. Give me a statistical report of the following numbers: 1, 2, 3, 4, 5, 6, 7, 8, 9, 10
4. Multiply 48 by 19, then take the square root of the result.

#### Resource Usage

1. Check @config://math-limits and divide 50 by 0.
2. Summarize @info://server

#### Prompts Usage

1. /stats_report "14, 22, 9, 41, 28, 19"
2. /calculate "multiply" 12 34



### Weather API



## Weather API as MCP

### Run the MCP Server

```bash
python weather_mcp.py
```

### Use the tool

```bash
python using_mcp.py
```

### You should see output like this:

```bash
Tools     : get_current_weather, get_daily_forecast
Resources : weather://wmo-codes, weather://api-info  (attach with @uri)
Prompts   : compare_cities, travel_pack_advisor  (invoke with /name args)
Commands  : /help | /clear | /exit
```

### Usage of the Agent with MCP Server

#### Weather Operations

1. What is the current weather, humidity, and wind speed in Pune?
2. Give me a 5-day weather forecast for Bengaluru, including min/max temperatures and rain.
3. Check today's weather in Delhi and compare it with the next 3 days' forecast.
4. Get a 10-day forecast for Mumbai.

### Resource Usage

1. Using @weather://api-info, tell me the data provider, license, and measurement units.
2. Check @weather://wmo-codes and list all codes related to rain or drizzle.
3. Attach @weather://api-info and get the current weather in London with proper source attribution.

### Prompts Usage

1. /compare_cities Pune Mumbai
2. /travel_pack_advisor Manali 4
3. /travel_pack_advisor Tokyo

## Deep Wiki Agent

### Run the Deep Wiki Agent

```bash
python deep_wiki_agent.py
```

### Using the Agent

You should see output like this:

```bash
Ask about any public GitHub repo (e.g., 'owner/repo'). Type 'exit' to quit.
```

1. How does jlowin/fastmcp implement Streamable HTTP transport?
2. Check the wiki structure of modelcontextprotocol/python-sdk and summarize the page covering client sessions.
3. Compare how langchain-ai/langgraph and microsoft/autogen handle stateful agent loops using DeepWiki.
