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
def sap_frs_generation(query: str) -> str:
    """Generate SAP Functional Requirements Specification (FRS) based on the user query."""
    prompt = f"""
You are a SAP Functional Consultant. Create a detailed FRS for: {query}

Structure in Markdown:
- Introduction
- Requirements Overview
- Functional Specs
- Data Flow
- Assumptions/Constraints
"""
    response = llm.invoke([HumanMessage(content=prompt)])
    return response.content
