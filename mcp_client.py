import asyncio
import json
import os
from dotenv import load_dotenv
from openai import AsyncOpenAI
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

load_dotenv()

# Initialize the vendor-agnostic LLM client using your .env variables
llm = AsyncOpenAI(
    api_key=os.getenv("LLM_API_KEY"),
    base_url=os.getenv("LLM_BASE_URL"),
)
MODEL_NAME = os.getenv("LLM_MODEL", "gemini-2.5-flash")

# Define how to launch your local MCP server
server_params = StdioServerParameters(
    command="python",
    args=["mcp_server.py"],
)


async def run_triage_query(user_prompt: str) -> str:
    # 1. Start mcp_server.py and open stdin/stdout pipes
    async with stdio_client(server_params) as (read, write):
        # 2. Start the MCP client session
        async with ClientSession(read, write) as session:
            await session.initialize()

            # 3. Dynamically discover tools from mcp_server.py
            mcp_tools = await session.list_tools()

            # Format MCP tools into the JSON schema the LLM expects
            llm_tools = [
                {
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": tool.inputSchema,
                    },
                }
                for tool in mcp_tools.tools
            ]

            messages = [
                {
                    "role": "system",
                    "content": "You are an IT ticket triage assistant. Use the available tools to answer questions about tickets.",
                },
                {"role": "user", "content": user_prompt},
            ]

            # 4. Ask Gemini what to do (passing the discovered tools)
            response = await llm.chat.completions.create(
                model=MODEL_NAME,
                messages=messages,
                tools=llm_tools,
            )

            assistant_msg = response.choices[0].message
            messages.append(assistant_msg)

            # 5. If Gemini decided to call a tool, execute it via MCP
            if assistant_msg.tool_calls:
                for tool_call in assistant_msg.tool_calls:
                    tool_name = tool_call.function.name
                    tool_args = json.loads(tool_call.function.arguments or "{}")

                    print(f"[Client] Gemini requested tool: {tool_name}({tool_args})")

                    # Send the dynamic tool call over the pipe to mcp_server.py
                    mcp_result = await session.call_tool(tool_name, arguments=tool_args)
                    tool_output = mcp_result.content[0].text if mcp_result.content else "No output returned."

                    # Hand the database result back to Gemini
                    messages.append(
                        {
                            "role": "tool",
                            "tool_call_id": tool_call.id,
                            "content": tool_output,
                        }
                    )

                # 6. Get the final human-readable summary from Gemini
                final_response = await llm.chat.completions.create(
                    model=MODEL_NAME,
                    messages=messages,
                )
                return final_response.choices[0].message.content or ""

            return assistant_msg.content or ""


if __name__ == "__main__":
    answer = asyncio.run(
        run_triage_query("Are there any critical tickets I need to look at right now?")
    )
    print("\nAI Summary:\n", answer)
