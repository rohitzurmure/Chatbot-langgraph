import os
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import create_react_agent
from langchain.agents import create_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from langchain_core.messages import HumanMessage, SystemMessage
from fastapi.responses import StreamingResponse

# Import tools from separate files
from abap_tool import abap_generation
from frs_tool import sap_frs_generation
from test_tool import test_case_generation

load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY not set in .env")

from langchain_google_genai import ChatGoogleGenerativeAI
llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash",
    google_api_key=GEMINI_API_KEY,
    temperature=0.1
)

# Supervisor setup
tools = [abap_generation, sap_frs_generation, test_case_generation]
checkpointer = MemorySaver()

system_prompt = """
You are a supervisor for SAP development tasks. Understand the user query and route to the appropriate tool:
- Use abap_generation for ABAP code requests.
- Use sap_frs_generation for FRS/requirements specs.
- Use test_case_generation for test cases.
Respond conversationally, incorporating tool outputs. If unclear, ask for clarification.
"""

prompt = ChatPromptTemplate.from_messages([
    ("system", system_prompt),
    MessagesPlaceholder(variable_name="messages")
])

supervisor_llm = llm.bind_tools(tools)
graph =create_agent(
    supervisor_llm,
    tools,
    system_prompt=system_prompt,
    debug=True,
    checkpointer=checkpointer
)

app = FastAPI()

class ChatRequest(BaseModel):
    message: str
    thread_id: str = "default"

@app.post("/chat")
async def chat_endpoint(request: ChatRequest):
    try:
        input_dict = {"messages": [HumanMessage(content=request.message)]}
        config = {"configurable": {"thread_id": request.thread_id}}
        result = graph.stream(input_dict, config)
        # Safely extract messages as list to avoid generator issues
        messages = list(result["messages"])
        # Extract the last assistant message
        last_msg = next((m for m in reversed(messages) if getattr(m, 'type', '') == "ai"), None)
        if last_msg:
            response = last_msg.content
        else:
            response = "No response generated."
        return {"response": response, "thread_id": request.thread_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# Streaming endpoint (now POST with SSE format)
def stream_response(request: ChatRequest) -> Generator[str, None, None]:
    try:
        input_dict = {"messages": [HumanMessage(content=request.message)]}
        config = {"configurable": {"thread_id": request.thread_id}}
        full_content = ""
        for chunk in graph.stream(input_dict, config, stream_mode="values"):
            messages = list(chunk["messages"])
            latest_ai_msg = next((m for m in reversed(messages) if getattr(m, 'type', '') == "ai"), None)
            if latest_ai_msg and latest_ai_msg.content:
                new_content = latest_ai_msg.content
                if new_content != full_content[-len(new_content):]:  # Avoid duplicates
                    full_content += new_content
                    yield f"data: {new_content}\n\n"  # SSE format
            if "agent" in chunk:
                yield f"data: [Routing to agent...]\n\n"
        yield f"data: [Complete. Thread ID: {request.thread_id}]\n\n"
    except Exception as e:
        yield f"data: Error: {str(e)}\n\n"

@app.post("/chat_stream")
async def chat_stream_endpoint(request: ChatRequest):
    return StreamingResponse(
        stream_response(request),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*",  # For Streamlit dev
            "Access-Control-Allow-Headers": "Content-Type"
        }
    )