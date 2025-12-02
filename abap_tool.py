import os
from dotenv import load_dotenv
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage
from langchain_google_genai import ChatGoogleGenerativeAI
import re

load_dotenv()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
llm = ChatGoogleGenerativeAI(
    model="gemini-2.5-flash",
    google_api_key=GEMINI_API_KEY,
    temperature=0.1
)

ABAP_VALIDATION_RULES = """
1. CDS Views: Use SAP S/4HANA 2022 standard CDS views only (e.g., prefixed with I_, C_, P_). Direct table access is discouraged.
2. Data Handling: Use "FIELD-SYMBOLS" as necessary. Do not use work areas (e.g., DATA ls_data TYPE ...).
3. Programming Model: Utilize Object-Oriented Programming (OOP) concepts. The main logic should be encapsulated in a class.
4. Performance: Code should be performance-optimized.
5. Modern Syntax: The code must be compliant with SAP ABAP 7.5+ inline declarations (e.g., DATA(lv_variable) = ...).
6. Cloud Compliance: The ABAP code has to be compliant with the ABAP Cloud ABAP Test Cockpit (ATC) checks.
7. Forbidden Statements: Do not use obsolete statements like 'PERFORM'.
8. Code Structure: Provide separate class and report definitions if applicable.
"""

def perform_technical_validation(abap_code: str) -> list[str]:
    findings = []
    code_upper = abap_code.upper()
    if "CLASS" not in code_upper or "METHOD" not in code_upper:
        findings.append("FAIL: The code does not appear to use a CLASS...ENDCLASS structure. OOP is required (Rule 3).")
    if "FIELD-SYMBOLS" not in code_upper:
        findings.append("WARN: The 'FIELD-SYMBOLS' keyword was not found. Ensure data is handled with field symbols (Rule 2).")
    if re.search(r'DATA\s+ls_\w+\s+TYPE', code_upper):
        findings.append("WARN: A potential work area (DATA ls... TYPE...) was detected. Prefer FIELD-SYMBOLS (Rule 2).")
    select_statements = re.findall(r'SELECT\s+.*?\s+FROM\s+([A-Z0-9_~]+)', code_upper, re.DOTALL | re.IGNORECASE)
    allowed_cds_prefixes = ('I_', 'C_', 'P_')
    for source_name in select_statements:
        if source_name and not any(source_name.startswith(prefix) for prefix in allowed_cds_prefixes):
            findings.append(f"FAIL: Direct SELECT on non-standard CDS view or table '{source_name}' detected. Only standard CDS views are allowed (Rule 1).")
    if "PERFORM" in code_upper:
        findings.append("FAIL: Obsolete 'PERFORM' statement found. Use object-oriented methods (Rule 7).")
    if "DATA(" not in abap_code and "FIELD-SYMBOL(" not in abap_code:
        findings.append("WARN: No inline declarations like DATA(...) or FIELD-SYMBOL(...) were found. Use modern ABAP 7.5+ syntax (Rule 5).")
    return findings

@tool
def abap_generation(query: str) -> str:
    """Generate ABAP code based on the user query, following SAP best practices, and provide validation feedback."""
    gen_prompt = f"""
You are an expert SAP ABAP developer. Generate ABAP code for: {query}

Strictly follow these rules: {ABAP_VALIDATION_RULES}

Provide the complete code in a Markdown code block.
"""
    code_response = llm.invoke([HumanMessage(content=gen_prompt)])
    abap_code = code_response.content

    findings = perform_technical_validation(abap_code)
    findings_str = "\n".join(f"- {f}" for f in findings) if findings else "No issues in initial scan."

    feedback_prompt = f"""
You are ABAPPro, an expert SAP ABAP code reviewer. Analyze this code against the rules.

RULES: {ABAP_VALIDATION_RULES}

CODE:
{abap_code}

PRELIMINARY FINDINGS:
{findings_str}

Generate Markdown report:
1. Overall Status: PASS, WARN, or FAIL.
2. Summary: 1-2 sentences.
3. Detailed Breakdown: Bullets per rule, compliance or violation with explanation, rule ref, and fix suggestion.
"""
    feedback_response = llm.invoke([HumanMessage(content=feedback_prompt)])
    feedback = feedback_response.content

    return f"**Generated ABAP Code:**\n{abap_code}\n\n**Validation Feedback:**\n{feedback}"
