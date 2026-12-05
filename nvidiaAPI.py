import requests
import os
import json
import logging
import time
from dotenv import load_dotenv
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

load_dotenv()

# API key rotation settings
USAGE_FILE = Path(".api_key_usage.json")

def get_api_keys():
    """Get all available API keys from environment with their names."""
    keys = []
    for key_name in ["NVIDIA_API_KEY_1", "NVIDIA_API_KEY_2", "NVIDIA_API_KEY_3"]:
        key = os.environ.get(key_name)
        if key and key not in [k[0] for k in keys]:
            keys.append((key, key_name))
    return keys

def load_usage():
    """Load API key usage from file."""
    if USAGE_FILE.exists():
        try:
            with open(USAGE_FILE, 'r') as f:
                return json.load(f)
        except Exception as e:
            logger.warning(f"Failed to load usage file: {e}")
    return {}

def save_usage(usage_data):
    """Save API key usage to file."""
    try:
        with open(USAGE_FILE, 'w') as f:
            json.dump(usage_data, f, indent=2)
    except Exception as e:
        logger.warning(f"Failed to save usage file: {e}")

def get_rotated_api_key():
    """Get the least-used API key for rotation."""
    keys = get_api_keys()
    if not keys:
        raise ValueError("No NVIDIA API key found in environment or .env file.")
    
    usage_data = load_usage()
    
    # Initialize usage for new keys
    for key, key_name in keys:
        if key not in usage_data:
            usage_data[key] = {"count": 0, "last_used": None, "name": key_name}
    
    # Find the least-used key
    least_used_key, least_used_name = min(keys, key=lambda k: usage_data[k[0]]["count"])
    
    logger.info(f"Selected API key: {least_used_name} (usage count: {usage_data[least_used_key]['count']})")
    
    return least_used_key, least_used_name, usage_data

def update_api_key_usage(api_key, api_key_name, usage_data):
    """Update usage count for the given API key."""
    if api_key in usage_data:
        usage_data[api_key]["count"] += 1
        usage_data[api_key]["last_used"] = time.time()
        usage_data[api_key]["name"] = api_key_name
        save_usage(usage_data)
        logger.info(f"Updated API key usage for {api_key_name}: count={usage_data[api_key]['count']}")

# Get rotated API key
api_key, api_key_name, api_usage_data = get_rotated_api_key()

# NVIDIA API settings
NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
invoke_url = f"{NVIDIA_BASE_URL}/chat/completions"

def get_headers(api_key):
    """Get headers with the given API key."""
    return {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

NVIDIA_MODEL = "nvidia/nemotron-3.5-bolt-e4b"
NVIDIA_TEMPERATURE = 0.5
NVIDIA_MAX_TOKENS = 512

def call_nvidia_api(messages, tools=None, temperature=NVIDIA_TEMPERATURE, max_tokens=NVIDIA_MAX_TOKENS):
    """
    Call NVIDIA API with the given messages and optional tools.
    Uses API key rotation and tracks usage.
    Returns the full response object to handle tool calls.
    """
    global api_key, api_key_name, api_usage_data
    
    # Get rotated API key
    current_api_key, current_api_key_name, api_usage_data = get_rotated_api_key()
    current_headers = get_headers(current_api_key)
    
    payload = {
        "model": NVIDIA_MODEL,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }

    if tools:
        payload["tools"] = tools

    logger.info("Sending request to NVIDIA API...")
    logger.info(f"Payload: {json.dumps(payload, indent=2)}")
    start_time = time.time()

    try:
        response = requests.post(invoke_url, headers=current_headers, json=payload, stream=False, timeout=300)
        elapsed_time = time.time() - start_time
        logger.info(f"NVIDIA API Status Code: {response.status_code} ({elapsed_time:.2f}s)")

        if response.status_code != 200:
            logger.error(f"Error Response: {response.text}")
            response.raise_for_status()

        result = response.json()
        # logger.info(f"NVIDIA API response received: {json.dumps(result, indent=2)}")
        
        # Update usage count on successful call
        update_api_key_usage(current_api_key, current_api_key_name, api_usage_data)
        
        return result

    except requests.exceptions.HTTPError as err:
        logger.error(f"HTTP Error occurred: {err}")
        raise
    except requests.exceptions.RequestException as err:
        logger.error(f"Request failed: {err}")
        raise

if __name__ == "__main__":
    response = call_nvidia_api([{"role": "user", "content": "Hello"}])
    print(response)
