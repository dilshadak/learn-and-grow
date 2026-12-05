# Agentic AI

This repository contains the setup instructions and execution commands for running the Agentic AI project using Python 3.12 and `uv`.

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
   mkdir agentic
   cd agentic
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

### 1. A Question Answering Agent

```bash
python qa_agent.py
```

You should see this output on the terminal

```bash
Model: nvidia/nemotron-3.5-bolt-e4b
Memory: ON
Commands: /memory on|off, /clear, exit
-------------------------------------------------------

You:
```

Type your question after You:

### 2. Agent with Arithmetic Tool Calling

```bash
python agent_tool.py
```

You should see this on your terminal

```bash
Ask the agent:
```

Ask qestion and see the response

```bash
Query: Add two with 3 and then multiply with twenty. Show me the step

2026-12-05 09:59:37,682 | INFO | nvidiaAPI | Selected API key: NVIDIA_API_KEY_3 (usage count: 0)
[AGENT] Using API key: NVIDIA_API_KEY_3
2026-12-05 09:59:38,990 | INFO | httpx2 | HTTP Request: POST https://integrate.api.nvidia.com/v1/chat/completions "HTTP/1.1 200 OK"
[TOOL CALL] add({'a': 2, 'b': 3})
[TOOL RESULT] 5.0
[AGENT] tool round 1 complete, requesting final answer...
2026-12-05 09:59:39,391 | INFO | httpx2 | HTTP Request: POST https://integrate.api.nvidia.com/v1/chat/completions "HTTP/1.1 200 OK"
[TOOL CALL] multiply({'a': 5, 'b': 20})
[TOOL RESULT] 100.0
[AGENT] tool round 2 complete, requesting final answer...
2026-12-05 09:59:40,019 | INFO | httpx2 | HTTP Request: POST https://integrate.api.nvidia.com/v1/chat/completions "HTTP/1.1 200 OK"

=======================================================
FINAL ANSWER
=======================================================
The first step is adding 2 and 3, which equals 5. The second step is multiplying 5 by 20, which equals 100.
```

### 3. Agentic System (Team of Experts)

```bash
python multi_agent_CrewAI.py
```

you should see this on your terminal

```bash
╭───────────────────────────────────────────── 🚀 Crew Execution Started ──────────────────────────────────────────────╮
│                                                                                                                      │
│  Crew Execution Started                                                                                              │
│  Name: crew                                                                                                          │
│  ID: 99a1ce40-7109-4b29-a4c9-8a2fec585a56                                                                            │
│                                                                                                                      │
│                                                                                                                      │
╰──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────╯
```

Explore the report /reports/online-class-8-mathematics-course-launch-plan_execution_id.md



### 4.Reveiw Agent Communication

```
python.exe agent_trace_diagram.py --report reports\online-class-8-mathematics-course-launch-plan_20261205T043140Z_30a451be.md


```

You should see this in your terminal:


    Appended communication trace to D:\LearnAndGrow\Session_8_Agents\reports\online-class-8-mathematics-course-launch-plan_20261205T043140Z_30a451be.md
    
    sequenceDiagram
        autonumber
        participant MRA as Market Research Analyst
        participant MS as Marketing Strategist
        participant BC as Business Consultant
        participant LLM as nvidia/nemotron-3.5-bolt-e4b
    
    
        MRA->>LLM: Call 1 · Market Research Analyst · Analyze the potential market for an online Class 8 Mathemat…
        Note over MRA,LLM: prompt (911 chars): system- You are Market Research Analyst. You are an experienced education market research…
        LLM-->>MRA: response (5286 chars)
    
        Note over MRA,MS: previous task output passed as context
    
        MS->>LLM: Call 2 · Marketing Strategist · Using the market research report- 1. Propose course positio…
        Note over MS,LLM: prompt (6186 chars): system- You are Marketing Strategist. You are a marketing expert specializing in educatio…
        LLM-->>MS: response (4325 chars)
    
        Note over MS,BC: previous task output passed as context
    
        BC->>LLM: Call 3 · Business Consultant · Review the market research and marketing strategy. Prepare…
        Note over BC,LLM: prompt (10579 chars): system- You are Business Consultant. You are a senior education business consultant exper…
        LLM-->>BC: response (5909 chars)
    
        Note over BC,MRA: previous task output passed as context
    
        MRA->>LLM: Call 4 · Market Research Analyst · Analyze the potential market for an online Class 8 Mathemat…
        Note over MRA,LLM: prompt (911 chars): system- You are Market Research Analyst. You are an experienced education market research…
        LLM-->>MRA: response (5318 chars)
    
        Note over MRA,MS: previous task output passed as context
    
        MS->>LLM: Call 5 · Marketing Strategist · Using the market research report- 1. Propose course positio…
        Note over MS,LLM: prompt (6218 chars): system- You are Marketing Strategist. You are a marketing expert specializing in educatio…
        LLM-->>MS: response (4280 chars)
    
        Note over MS,BC: previous task output passed as context
    
        BC->>LLM: Call 6 · Business Consultant · Review the market research and marketing strategy. Prepare…
        Note over BC,LLM: prompt (10566 chars): system- You are Business Consultant. You are a senior education business consultant exper…
        LLM-->>BC: response (5386 chars)

### 5.Agentic System (State Machine)

```bash
python multi_agent_LangGraph.py
```

You should see output like this:Suggested research topics:

1. Evaluate the feasibility of using AI to predict student academic performance
2. Assess whether AI-powered personalized tutoring improves student learning outcomes
3. Evaluate AI early-warning systems for identifying students at risk of dropping out
4. Investigate bias and fairness in AI-based student assessment and prediction
5. Assess privacy-preserving methods for educational data analytics
6. Study how generative AI affects critical thinking and independent learning
7. Enter your own topic
   Select 1-7: 2

[AGENT 1] Research Analyst working...
2026-12-05 10:08:39,709 | INFO | nvidiaAPI | Selected API key: NVIDIA_API_KEY_3 (usage count: 0)
2026-12-05 10:08:39,709 | INFO | nvidiaAPI | Selected API key: NVIDIA_API_KEY_3 (usage count: 0)
2026-12-05 10:08:39,709 | INFO | nvidiaAPI | Sending request to NVIDIA API...
2026-12-05 10:08:39,709 | INFO | nvidiaAPI | Payload: {
  "model": "nvidia/nemotron-3.5-bolt-e4b",
  "messages": [

# 
