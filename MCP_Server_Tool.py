from fastmcp import FastMCP

mcp = FastMCP("Sample MCP Server")

@mcp.tool
def add(a: int, b: int) -> int:
    """Add two numbers."""
    print(f"Executing tool add | a={a} | b={b}")
    result = a + b
    print(f"Tool add result: {result}")
    return result

if __name__ == "__main__":
    print("Starting MCP Server")
    # Run with SSE transport on port 8005
    mcp.run(transport="sse", port=8005)