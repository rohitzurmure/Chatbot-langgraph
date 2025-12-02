import os
from dotenv import load_dotenv
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash",
    google_api_key=GEMINI_API_KEY,
    temperature=0.1
)

@tool
def test_case_generation(query: str) -> str:
    """Generate test cases for the given requirement or ABAP code snippet."""
    prompt = f"""
You are a SAP QA Engineer. Generate comprehensive test cases for: {query}

Structure in Markdown:
- Positive Test Cases
- Negative Test Cases
- Edge Cases
- Expected Results
Include steps, inputs, and verification.
"""
    response = llm.invoke([HumanMessage(content=prompt)])
    return response.content
