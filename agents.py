"""
DevOps Agents — Plan, Code, Test, Fix
Equivalent to planAgent.ts, codeAgent.ts, testAgent.ts
Uses Ollama llama3.1:8b
"""
import os
from langchain_ollama import ChatOllama
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from state import DevOpsState

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_MODEL    = os.getenv("OLLAMA_MODEL", "llama3.1")


def _get_llm(temperature: float = 0.1):
    return ChatOllama(
        model=OLLAMA_MODEL,
        base_url=OLLAMA_BASE_URL,
        temperature=temperature,
    )


# ══════════════════════════════════════════════
# PLAN AGENT
# ══════════════════════════════════════════════

PLAN_PROMPT = ChatPromptTemplate.from_template("""
You are a DevOps project planner specialized in GitLab.
The user asked: "{user_message}"

Create a clear step-by-step plan to complete this task using GitLab.
Focus on: repositories, branches, merge requests, pipelines, CI/CD files.

Respond with a numbered list of concrete steps. Maximum 8 steps.
Be specific and actionable.
""")


def plan_agent(state: DevOpsState) -> dict:
    print("--- PLAN AGENT ---")
    llm = _get_llm()
    chain = PLAN_PROMPT | llm | StrOutputParser()
    plans = chain.invoke({"user_message": state["user_message"]})
    return {
        "plans": plans.strip(),
        "agent_trace": state.get("agent_trace", []) + ["plan"],
    }


# ══════════════════════════════════════════════
# CODE AGENT (with retry context)
# ══════════════════════════════════════════════

CODE_PROMPT = ChatPromptTemplate.from_template("""
You are a DevOps coding agent specialized in GitLab CI/CD.

Given this plan:
{plans}

{retry_context}

Generate the GitLab CI/CD YAML configuration or shell script required.
Respond ONLY with the code block — no explanation, no markdown prose.
Include proper stages, variables, and Docker configuration if needed.
""")


def code_agent(state: DevOpsState) -> dict:
    print("--- CODE AGENT ---")
    llm = _get_llm(temperature=0.1)
    chain = CODE_PROMPT | llm | StrOutputParser()

    is_retry = (state.get("retry_count") or 0) > 0
    retry_context = ""
    if is_retry:
        errors = state.get("test_errors", [])
        retry_context = f"""
Previous attempt FAILED with these errors:
{chr(10).join(errors)}

Please fix these specific issues and generate improved code.
"""

    generated_code = chain.invoke({
        "plans": state.get("plans", ""),
        "retry_context": retry_context,
    })

    return {
        "generated_code": generated_code.strip(),
        "retry_count": (state.get("retry_count") or 0) + 1,
        "agent_trace": state.get("agent_trace", []) + ["code"],
    }


# ══════════════════════════════════════════════
# TEST AGENT
# ══════════════════════════════════════════════

TEST_PROMPT = ChatPromptTemplate.from_template("""
You are a DevOps code reviewer specialized in GitLab CI/CD.

Here is the generated code:
{generated_code}

Evaluate it for:
1. Correct YAML syntax (if CI/CD pipeline)
2. Logical consistency with the intended purpose
3. Missing required fields (stages, image, script)
4. Security issues (hardcoded credentials, etc.)
5. Best practices violations

If everything is correct, respond with exactly: "Test Passed"
If there are issues, respond with: "Test Failed: [specific error description]"

Be specific about what needs to be fixed.
""")


def test_agent(state: DevOpsState) -> dict:
    print("--- TEST AGENT ---")
    llm = _get_llm(temperature=0.0)
    chain = TEST_PROMPT | llm | StrOutputParser()

    test_results = chain.invoke({
        "generated_code": state.get("generated_code", "No code generated")
    })

    trimmed = test_results.strip()
    test_errors = []
    if trimmed.startswith("Test Failed:"):
        error_msg = trimmed.replace("Test Failed:", "").strip()
        test_errors.append(error_msg)

    return {
        "test_results": trimmed,
        "test_errors": test_errors,
        "agent_trace": state.get("agent_trace", []) + ["test"],
    }


# ══════════════════════════════════════════════
# FIX BUGS AGENT — NEW — CI/CD Pipeline Bug Fixer
# ══════════════════════════════════════════════

FIX_PROMPT = ChatPromptTemplate.from_template("""
You are an expert DevOps engineer specialized in fixing GitLab CI/CD pipelines.

Current .gitlab-ci.yml content:
{current_yaml}

Failed job information:
- Job name: {job_name}
- Stage: {stage}
- Failure reason: {failure_reason}

Error logs :
{error_log}

Your task:
1. Identify the root cause of the failure
2. Generate a fixed .gitlab-ci.yml that resolves the issue
3. Explain what you fixed in a comment at the top

Respond with ONLY the fixed .gitlab-ci.yml content.
Start with a YAML comment explaining the fix: # FIX: [explanation]
""")


def fix_agent(
    current_yaml: str,
    job_name: str,
    stage: str,
    failure_reason: str,
    error_log: str,
) -> str:
    print("--- FIX AGENT ---")
    llm = _get_llm(temperature=0.1)
    chain = FIX_PROMPT | llm | StrOutputParser()

    fixed = chain.invoke({
        "current_yaml":    current_yaml,
        "job_name":        job_name,
        "stage":           stage,
        "failure_reason":  failure_reason,
        "error_log":       error_log[:500],
    })
    return fixed.strip()


# ══════════════════════════════════════════════
# SUPERVISOR — decides next agent
# ══════════════════════════════════════════════

MAX_RETRIES = 3

SUPERVISOR_PROMPT = ChatPromptTemplate.from_template("""
You are a DevOps supervisor orchestrating agents.

User request: "{user_message}"
Current state:
- Plan: "{plans}"
- Generated Code: "{generated_code}"
- Test Results: "{test_results}"
- Final Result: "{final_result}"
- Retry Count: {retry_count}

Decision Rules:
1. Simple queries (list, show, get, search, status) → "execute"
2. Complex tasks:
   - No plan → "plan"
   - Plan but no code → "code"
   - Code but no tests → "test"
   - Test Failed AND retry_count < 3 → "code" (retry with fix)
   - Test Passed but no final result → "execute"
3. Everything complete OR retry_count >= 3 → "end"

Answer with EXACTLY one word: plan | code | test | execute | end
""")


def decide_next_agent(state: DevOpsState) -> str:
    
    # Règles directes SANS LLM — plus rapide et fiable
    user_msg     = state.get("user_message", "").lower()
    plans        = state.get("plans", "")
    gen_code     = state.get("generated_code", "")
    test_results = state.get("test_results", "")
    final_result = state.get("final_result", "")
    retry_count  = state.get("retry_count", 0)

    # Déjà terminé
    if final_result:
        print("[SUPERVISOR] → end")
        return "end"

    # Requêtes simples → exécuter directement sans plan/code
    simple_keywords = [
        "list", "show", "get", "search", "find",
        "status", "what", "how many", "display"
    ]
    if any(k in user_msg for k in simple_keywords) and not plans:
        print("[SUPERVISOR] → execute")
        return "execute"

    # Flux normal pour tâches complexes
    if not plans:
        print("[SUPERVISOR] → plan")
        return "plan"

    if plans and not gen_code:
        print("[SUPERVISOR] → code")
        return "code"

    if gen_code and not test_results:
        print("[SUPERVISOR] → test")
        return "test"

    if test_results:
        if "Test Failed" in test_results and retry_count < MAX_RETRIES:
            print("[SUPERVISOR] → code (retry)")
            return "code"
        else:
            print("[SUPERVISOR] → execute")
            return "execute"

    print("[SUPERVISOR] → execute")
    return "execute"