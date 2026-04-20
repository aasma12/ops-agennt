"""
DevOps Graph — LangGraph multi-agent orchestration
"""
import os
import time
import urllib.parse
from langgraph.graph import StateGraph, START, END

from state import DevOpsState
from agents import plan_agent, code_agent, test_agent, decide_next_agent
from smart_fix import smart_fix_pipeline, push_complete_fix
import gitlab_tools as gl


def execute_node(state: DevOpsState) -> dict:
    print("--- EXECUTE AGENT ---")
    msg = state["user_message"].lower()
    try:
        if any(k in msg for k in ["list project", "show project", "my project"]):
            projects = gl.list_projects()
            lines = [f"Found {len(projects)} projects:"]
            for p in projects:
                lines.append(f"• **{p['name']}** ({p['path']}) — {p['url']}")
            reply = "\n".join(lines)

        elif any(k in msg for k in ["pipeline", "ci/cd", "workflow"]):
            projects  = gl.list_projects()
            project   = projects[0] if projects else None
            if not project:
                reply = "No projects found."
            else:
                pipelines = gl.list_pipelines(str(project["id"]))
                lines = [f"Pipelines for **{project['name']}**:"]
                for p in pipelines[:5]:
                    icon = {"success":"✅","failed":"❌","running":"🔄"}.get(p["status"],"⏳")
                    lines.append(f"{icon} [{p['ref']}] {p['status']} — {p['created_at'][:10]}")
                reply = "\n".join(lines)

        elif state.get("generated_code"):
            projects = gl.list_projects()
            project  = projects[0] if projects else None
            if not project:
                reply = "No projects found."
            else:
                branch = f"feat/intelliassist-{int(time.time())}"
                try:
                    gl.create_branch(str(project["id"]), branch, project.get("default_branch","main"))
                except Exception:
                    pass
                result = gl.push_file(str(project["id"]), ".gitlab-ci.yml",
                    state["generated_code"],
                    "feat: add CI/CD pipeline by IntelliAssist", branch)
                try:
                    mr = gl.create_merge_request(str(project["id"]),
                        "Add CI/CD Pipeline — IntelliAssist", branch,
                        project.get("default_branch","main"))
                    mr_line = f"• MR: [{mr['title']}]({mr['url']})"
                except Exception:
                    mr_line = f"• Branch: `{branch}`"
                reply = f"Pushed to **{project['name']}**!\n{mr_line}\n• File: {result['url']}"
        else:
            projects = gl.list_projects()
            reply = f"Connected. {len(projects)} projects found.\n"
            for p in projects[:5]:
                reply += f"• {p['name']} — {p['url']}\n"

    except Exception as e:
        reply = f"Error: {str(e)}"

    return {"final_result": reply, "pr_url": "",
            "agent_trace": state.get("agent_trace", []) + ["execute"]}


def supervisor_node(state: DevOpsState) -> dict:
    return {"agent_trace": state.get("agent_trace", []) + ["supervisor"]}


def build_devops_graph():
    graph = StateGraph(DevOpsState)
    graph.add_node("supervisor", supervisor_node)
    graph.add_node("plan",    plan_agent)
    graph.add_node("code",    code_agent)
    graph.add_node("test",    test_agent)
    graph.add_node("execute", execute_node)
    graph.add_edge(START, "supervisor")
    graph.add_conditional_edges("supervisor", decide_next_agent,
        {"plan":"plan","code":"code","test":"test","execute":"execute","end":END})
    graph.add_edge("plan",    "supervisor")
    graph.add_edge("code",    "supervisor")
    graph.add_edge("test",    "supervisor")
    graph.add_edge("execute", "supervisor")
    return graph.compile()


_graph = None
def get_devops_graph():
    global _graph
    if _graph is None:
        _graph = build_devops_graph()
    return _graph


def run_devops_agent(user_message: str) -> dict:
    return get_devops_graph().invoke({
        "user_message": user_message, "plans": "",
        "generated_code": "", "test_results": "",
        "test_errors": [], "final_result": "",
        "agent_trace": [], "retry_count": 0, "pr_url": "",
    })


# ── Smart Fix ────────────────────────────────────

def fix_pipeline_bug(project_id: str, pipeline_id: int) -> dict:
    print(f"[FIX] Analyzing pipeline {pipeline_id}")
    encoded  = urllib.parse.quote(str(project_id), safe="")
    pipeline = gl._get(f"/projects/{encoded}/pipelines/{pipeline_id}")
    jobs     = gl.get_pipeline_jobs(project_id, pipeline_id)

    error_parts = [
        f"Pipeline status: {pipeline.get('status')}",
        f"Branch: {pipeline.get('ref')}",
    ]
    yaml_error = pipeline.get("yaml_errors", "")
    if yaml_error:
        error_parts.append(f"YAML error: {yaml_error}")

    failed_jobs = [j for j in jobs if j["status"] == "failed"]
    for job in failed_jobs:
        log = gl.get_job_log(project_id, job["id"])
        error_parts.append(
            f"\nJob '{job['name']}' failed at stage '{job['stage']}':\n"
            f"Reason: {job.get('failure_reason','unknown')}\nLog: {log[:400]}"
        )
    if not failed_jobs and not yaml_error:
        error_parts.append("Pipeline failed — possible YAML syntax issue")

    error_summary = "\n".join(error_parts)

    projects = gl.list_projects()
    project  = next((p for p in projects if str(p["id"]) == str(project_id)), None)
    if not project:
        return {"error": f"Project {project_id} not found."}

    current_yaml = gl.get_file(project_id, ".gitlab-ci.yml",
        project.get("default_branch", "main")) or "# No .gitlab-ci.yml found"

    fix_data = smart_fix_pipeline(
        project_id=project_id, pipeline_id=pipeline_id,
        current_yaml=current_yaml, error_summary=error_summary,
        project_name=project["name"],
    )

    return {
        "project":        project["name"],
        "project_id":     project_id,
        "default_branch": project.get("default_branch", "main"),
        "pipeline_id":    pipeline_id,
        "failed_jobs":    [j["name"] for j in failed_jobs] or ["YAML error"],
        "error_summary":  error_summary[:500],
        "original_yaml":  current_yaml,
        "fixed_yaml":     fix_data.get("fixed_gitlab_ci", ""),
        "missing_files":  fix_data.get("missing_files", []),
        "root_cause":     fix_data.get("root_cause", ""),
        "fix_data":       fix_data,
    }


def apply_pipeline_fix(project_id: str, fixed_yaml: str,
                        project_default_branch: str = "main",
                        fix_data: dict = None) -> dict:
    if fix_data is None:
        fix_data = {"fixed_gitlab_ci": fixed_yaml, "missing_files": [], "root_cause": "manual"}
    else:
        fix_data["fixed_gitlab_ci"] = fixed_yaml
    return push_complete_fix(project_id, fix_data, project_default_branch)