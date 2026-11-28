# AI Agent Setup & Usage Guide

This repository contains the setup instructions and execution commands for running the AI Agent project using Python 3.12 and `uv`.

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

1. Get a Gemini API key from [Google AI Studio](https://aistudio.google.com/app/apikey).
2. Configure or embed this API key into your project code before running the scripts.

---

## Installation & Environment Setup

Follow these steps to set up the project environment inside the `aiAgent` directory:

1. **Create project directory & navigate into it:**
   
   ```bash
   mkdir aiAgent
   cd aiAgent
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

## 



## 

Run the following commands as needed depending on your specific task:

### 1. Browser Automation Script

Run the browser automation agent with state and district arguments:

```bash
python browser.py --headed --state "DELHI" --district "EAST DELHI"
```

### 2. Start Gemini API Service

Launch the Uvicorn server hosting the `geminiAPI` app:

```bash
python -m uvicorn geminiAPI:app --host 127.0.0.1 --port 8020
```

### 3. Run AI Agent Task

Execute the main agent script with a task specification file:

```bash
python ohAgent.py --task task.txt
```