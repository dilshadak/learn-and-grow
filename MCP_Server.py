import logging
import math
import statistics
from fastmcp import FastMCP

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("mcp_server")

mcp = FastMCP("Math & Text MCP Server")

# =====================================================================
# 1. TOOLS: Executable functions invoked autonomously by the LLM
# =====================================================================

@mcp.tool()
def add(a: float, b: float) -> float:
    """Add two numbers."""
    return a + b

@mcp.tool()
def subtract(a: float, b: float) -> float:
    """Subtract b from a."""
    return a - b

@mcp.tool()
def multiply(a: float, b: float) -> float:
    """Multiply two numbers."""
    return a * b

@mcp.tool()
def divide(a: float, b: float) -> float:
    """Divide a by b. Raises an error if b is zero."""
    if b == 0:
        raise ValueError("Division by zero is not allowed.")
    return a / b

@mcp.tool()
def power(base: float, exponent: float) -> float:
    """Raise base to the given exponent."""
    if base < 0 and not float(exponent).is_integer():
        raise ValueError("Negative base with fractional exponent produces a complex number.")
    return float(base ** exponent)

@mcp.tool()
def modulo(a: int, b: int) -> int:
    """Return the remainder of integer a divided by integer b."""
    if b == 0:
        raise ValueError("Modulo by zero is not allowed.")
    return a % b

@mcp.tool()
def square_root(n: float) -> float:
    """Return the square root of a non-negative number."""
    if n < 0:
        raise ValueError("Square root of a negative number is not allowed.")
    return math.sqrt(n)

@mcp.tool()
def analyze_stats(numbers: list[float]) -> dict[str, float]:
    """Compute count, mean, min, and max for a non-empty list of numbers."""
    if not numbers:
        raise ValueError("Cannot analyze an empty list of numbers.")
    return {
        "count": len(numbers),
        "mean": statistics.mean(numbers),
        "min": min(numbers),
        "max": max(numbers),
    }

@mcp.tool()
def word_count(text: str) -> int:
    """Count the number of whitespace-separated words in text."""
    return len(text.split())

@mcp.tool()
def reverse_string(text: str) -> str:
    """Reverse the characters in a string."""
    return text[::-1]


# =====================================================================
# 2. RESOURCES: Read-only data loaded on demand by the Host/User
# =====================================================================

@mcp.resource("info://server")
def server_info() -> str:
    """Metadata describing server capabilities and transport."""
    return (
        "Server: Math & Text MCP Server\n"
        "Transport: SSE (http://localhost:8005/sse)\n"
        "Capabilities: arithmetic, statistics, string utilities"
    )

@mcp.resource("config://math-limits")
def math_limits() -> str:
    """Domain constraints enforced by the math tools."""
    return (
        "- divide / modulo: divisor (b) must not be 0\n"
        "- square_root: n must be >= 0\n"
        "- power: negative base requires an integer exponent\n"
        "- analyze_stats: list must contain at least 1 number"
    )


# =====================================================================
# 3. PROMPTS: Reusable workflow templates triggered by the User
# =====================================================================

@mcp.prompt()
def calculate(operation: str, a: float, b: float) -> str:
    """Step-by-step calculation workflow using a specific math tool."""
    return (
        f"Use the '{operation}' tool to compute the result for a={a} and b={b}. "
        "Show the tool result and explain the calculation step by step."
    )

@mcp.prompt()
def stats_report(numbers: str) -> str:
    """Generate a statistical summary report for a comma-separated list of numbers."""
    return (
        f"Parse this comma-separated list of numbers: [{numbers}], call the "
        "'analyze_stats' tool, and write a concise 3-bullet summary of the distribution."
    )


if __name__ == "__main__":
    logger.info("Starting MCP Server on http://0.0.0.0:8005/sse")
    mcp.run(transport="sse", host="0.0.0.0", port=8005)