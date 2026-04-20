from typing import TypedDict, List, Optional


class DevOpsState(TypedDict):
    user_message: str
    plans: str
    generated_code: str
    test_results: str
    test_errors: List[str]
    final_result: str
    agent_trace: List[str]
    retry_count: int
    pr_url: str