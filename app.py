"""
IntelliAssist — DevOps AI Agent
Streamlit frontend for testing the multi-agent system
"""
import os
import time
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from graph import run_devops_agent, fix_pipeline_bug, apply_pipeline_fix
import gitlab_tools as gl

# ── Page config ─────────────────────────────────
st.set_page_config(
    page_title="IntelliAssist — DevOps Agent",
    page_icon="🤖",
    layout="wide",
)

# ── Custom CSS ───────────────────────────────────
st.markdown("""
<style>
    .main-header {
        background: linear-gradient(135deg, #7B2FBE, #3B82F6);
        padding: 20px;
        border-radius: 10px;
        color: white;
        margin-bottom: 20px;
    }
    .agent-badge {
        display: inline-block;
        padding: 3px 10px;
        border-radius: 12px;
        font-size: 12px;
        font-weight: bold;
        margin: 2px;
    }
    .badge-plan     { background: #7B2FBE; color: white; }
    .badge-code     { background: #3B82F6; color: white; }
    .badge-test     { background: #F97316; color: white; }
    .badge-execute  { background: #22C55E; color: white; }
    .badge-fix      { background: #EF4444; color: white; }
    .code-block {
        background: #1E1E1E;
        color: #D4D4D4;
        padding: 15px;
        border-radius: 8px;
        font-family: monospace;
        font-size: 13px;
        overflow-x: auto;
    }
    .status-success { color: #22C55E; font-weight: bold; }
    .status-failed  { color: #EF4444; font-weight: bold; }
    .status-running { color: #3B82F6; font-weight: bold; }
</style>
""", unsafe_allow_html=True)

# ── Header ───────────────────────────────────────
st.markdown("""
<div class="main-header">
    <h1>🤖 IntelliAssist — DevOps AI Agent</h1>
    <p>Multi-agent system powered by LangGraph + Ollama llama3.1:8b + GitLab API</p>
</div>
""", unsafe_allow_html=True)

# ── Sidebar — Configuration ──────────────────────
with st.sidebar:
    st.header("⚙️ Configuration")

    gitlab_url = st.text_input(
        "GitLab URL",
        value=os.getenv("GITLAB_URL", "https://gitlab.com"),
        help="Your GitLab instance URL"
    )

    gitlab_token = st.text_input(
        "GitLab Token",
        value=os.getenv("GITLAB_TOKEN", ""),
        type="password",
        help="Your GitLab Personal Access Token"
    )

    ollama_url = st.text_input(
        "Ollama URL",
        value=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"),
    )

    ollama_model = st.text_input(
        "Ollama Model",
        value=os.getenv("OLLAMA_MODEL", "llama3.1:8b"),
    )

    if st.button("💾 Save Config"):
        os.environ["GITLAB_URL"]      = gitlab_url
        os.environ["GITLAB_TOKEN"]    = gitlab_token
        os.environ["OLLAMA_BASE_URL"] = ollama_url
        os.environ["OLLAMA_MODEL"]    = ollama_model
        st.success("Configuration saved!")

    st.divider()
    st.header("🔗 GitLab Status")
    if st.button("Test Connection"):
        try:
            projects = gl.list_projects()
            st.success(f"Connected! {len(projects)} projects found.")
        except Exception as e:
            st.error(f"Connection failed: {e}")

# ── Tabs ─────────────────────────────────────────
tab1, tab2, tab3 = st.tabs([
    "🤖 DevOps Agent",
    "🔧 Fix Pipeline Bug",
    "📋 Pipeline Status",
])


# ══════════════════════════════════════════════════
# TAB 1 — DevOps Multi-Agent
# ══════════════════════════════════════════════════
with tab1:
    st.header("DevOps Multi-Agent System")
    st.markdown("Ask anything about your GitLab projects or request CI/CD pipeline creation.")

    # Suggestions
    st.markdown("**Quick suggestions:**")
    col1, col2, col3, col4 = st.columns(4)
    suggestion = None
    with col1:
        if st.button("📋 List my projects"):
            suggestion = "List all my GitLab projects"
    with col2:
        if st.button("🚀 Generate Python pipeline"):
            suggestion = "Generate a GitLab CI/CD pipeline for a Python FastAPI project deployed on AWS"
    with col3:
        if st.button("🐳 Generate Docker pipeline"):
            suggestion = "Generate a CI/CD pipeline with Docker build, test and deploy stages for a Node.js app"
    with col4:
        if st.button("🔍 Show pipelines"):
            suggestion = "Show the latest pipeline status for my projects"

    user_input = st.text_area(
        "Your request:",
        value=suggestion or "",
        height=100,
        placeholder="e.g. Generate a GitLab CI/CD pipeline for a Python project...",
    )

    col_btn1, col_btn2 = st.columns([1, 5])
    with col_btn1:
        run_btn = st.button("▶️ Run Agent", type="primary", use_container_width=True)
    with col_btn2:
        st.empty()

    if run_btn and user_input.strip():
        st.divider()

        # Progress display
        progress_placeholder = st.empty()
        trace_placeholder    = st.empty()
        result_placeholder   = st.empty()

        with st.spinner("Running multi-agent pipeline..."):
            progress_placeholder.info("🔄 Starting DevOps Agent...")

            start_time = time.time()

            try:
                final_state = run_devops_agent(user_input.strip())
                elapsed     = time.time() - start_time

                # Agent trace
                trace = final_state.get("agent_trace", [])
                if trace:
                    badges = ""
                    colors = {
                        "plan": "badge-plan",
                        "code": "badge-code",
                        "test": "badge-test",
                        "execute": "badge-execute",
                        "supervisor": "badge-fix",
                    }
                    for agent in trace:
                        cls = colors.get(agent, "badge-plan")
                        badges += f'<span class="agent-badge {cls}">{agent}</span> → '
                    trace_placeholder.markdown(
                        f"**Agent trace:** {badges[:-4]}",
                        unsafe_allow_html=True
                    )

                progress_placeholder.success(f"✅ Completed in {elapsed:.1f}s")

                # Show results in columns
                result_col1, result_col2 = st.columns([1, 1])

                with result_col1:
                    # Plan
                    if final_state.get("plans"):
                        with st.expander("📋 Plan", expanded=True):
                            st.markdown(final_state["plans"])

                    # Test results
                    if final_state.get("test_results"):
                        with st.expander("🧪 Test Results"):
                            tr = final_state["test_results"]
                            if "Test Passed" in tr:
                                st.success(tr)
                            else:
                                st.error(tr)

                    # Retry info
                    if final_state.get("retry_count", 0) > 1:
                        st.info(f"🔄 Code regenerated {final_state['retry_count']} times")

                with result_col2:
                    # Generated code
                    if final_state.get("generated_code"):
                        with st.expander("💻 Generated Code", expanded=True):
                            code = final_state["generated_code"]
                            # Detect language
                            lang = "yaml" if "stages:" in code or "script:" in code else "bash"
                            st.code(code, language=lang)

                            # Download button
                            filename = ".gitlab-ci.yml" if lang == "yaml" else "pipeline.sh"
                            st.download_button(
                                "⬇️ Download",
                                data=code,
                                file_name=filename,
                                mime="text/plain",
                            )

                # Final result
                if final_state.get("final_result"):
                    st.divider()
                    st.markdown("### 🎯 Result")
                    st.markdown(final_state["final_result"])

                    if final_state.get("pr_url"):
                        st.success(f"🔗 MR created: {final_state['pr_url']}")

            except Exception as e:
                progress_placeholder.error(f"❌ Agent error: {e}")
                st.exception(e)


# ══════════════════════════════════════════════════
# TAB 2 — Fix Pipeline Bug
# ══════════════════════════════════════════════════
with tab2:
    st.header("🔧 Fix Pipeline Bug")
    st.markdown("Select a failed pipeline and let the AI analyze and fix it automatically.")

    # Load projects
    if st.button("🔄 Load Projects"):
        try:
            projects = gl.list_projects()
            st.session_state["projects"] = projects
            st.success(f"Loaded {len(projects)} projects")
        except Exception as e:
            st.error(f"Failed to load projects: {e}")

    projects = st.session_state.get("projects", [])

    if projects:
        project_options = {f"{p['name']} ({p['path']})": p for p in projects}
        selected_name   = st.selectbox("Select project:", list(project_options.keys()))
        selected_project = project_options[selected_name]

        if st.button("🔍 Load Failed Pipelines"):
            try:
                pipelines = gl.list_pipelines(str(selected_project["id"]), status="failed")
                st.session_state["failed_pipelines"] = pipelines
                st.session_state["selected_project"] = selected_project
            except Exception as e:
                st.error(f"Failed to load pipelines: {e}")

        failed_pipelines = st.session_state.get("failed_pipelines", [])

        if failed_pipelines:
            st.markdown(f"**Found {len(failed_pipelines)} failed pipelines:**")

            for pipeline in failed_pipelines[:5]:
                with st.expander(
                    f"❌ Pipeline #{pipeline['id']} — {pipeline['ref']} — {pipeline['created_at'][:10]}"
                ):
                    st.markdown(f"**Branch:** `{pipeline['ref']}`")
                    st.markdown(f"**SHA:** `{pipeline['sha']}`")
                    st.markdown(f"**URL:** {pipeline['web_url']}")

                    col_analyze, col_empty = st.columns([1, 3])
                    with col_analyze:
                        if st.button(f"🔍 Analyze #{pipeline['id']}", key=f"analyze_{pipeline['id']}"):
                            with st.spinner("Analyzing pipeline failure..."):
                                try:
                                    fix_result = fix_pipeline_bug(
                                        str(selected_project["id"]),
                                        pipeline["id"]
                                    )
                                    st.session_state[f"fix_{pipeline['id']}"] = fix_result
                                except Exception as e:
                                    st.error(f"Analysis failed: {e}")

                    fix_result = st.session_state.get(f"fix_{pipeline['id']}")
                    if fix_result:
                        if "error" in fix_result:
                            st.error(fix_result["error"])
                        else:
                            st.markdown("### 🔍 Analysis")
                            failed = fix_result.get("failed_jobs", [])
                            st.markdown(f"**Failed jobs:** `{', '.join(failed) if failed else 'YAML error'}`")
                            st.markdown(f"**Root cause:** {fix_result.get('root_cause', 'Unknown')}")

                            with st.expander("📋 Error Summary"):
                                 st.code(fix_result.get("error_summary", "No details"), language="text")

                            st.markdown("### 🔧 Original vs Fixed")
                            orig_col, fix_col = st.columns(2)

                            with orig_col:
                                st.markdown("**Original:**")
                                st.code(fix_result["original_yaml"] or "Not found", language="yaml")

                            with fix_col:
                                st.markdown("**Fixed (AI generated):**")
                                st.code(fix_result["fixed_yaml"], language="yaml")

                            # Apply fix button
                            st.download_button(
                                "⬇️ Download Fix",
                                data=fix_result["fixed_yaml"],
                                file_name=".gitlab-ci.yml",
                                mime="text/plain",
                                key=f"download_{pipeline['id']}",
                            )

                            # Show missing files that will be created
                            missing = fix_result.get("missing_files", [])
                            if missing:
                                st.markdown("### 📁 Missing Files to Create")
                                for mf in missing:
                                    with st.expander(f"📄 {mf['path']} — {mf.get('reason','')}"):
                                        st.code(mf["content"], language="python" if ".py" in mf["path"] else "bash")

                            # Root cause
                            if fix_result.get("root_cause"):
                                st.info(f"**Root cause:** {fix_result['root_cause']}")

                            if st.button(f"🚀 Apply Complete Fix & Create MR", key=f"apply_{pipeline['id']}"):
                                with st.spinner(f"Pushing fix + {len(missing)} missing files to GitLab..."):
                                    try:
                                        apply_result = apply_pipeline_fix(
                                            str(selected_project["id"]),
                                            fix_result["fixed_yaml"],
                                            selected_project.get("default_branch", "main"),
                                            fix_data=fix_result.get("fix_data"),
                                        )
                                        pushed = apply_result.get("pushed_files", [])
                                        st.success(
                                            f"✅ Fix applied!\n\n"
                                            f"**Files pushed:** {', '.join(pushed)}\n\n"
                                            f"**MR:** [{apply_result['mr_title']}]({apply_result['mr_url']})"
                                        )
                                    except Exception as e:
                                        st.error(f"Failed to apply fix: {e}")
        elif st.session_state.get("failed_pipelines") is not None:
            st.info("No failed pipelines found for this project.")
    else:
        st.info("Click 'Load Projects' to start.")


# ══════════════════════════════════════════════════
# TAB 3 — Pipeline Status
# ══════════════════════════════════════════════════
with tab3:
    st.header("📋 Pipeline Status Dashboard")

    if st.button("🔄 Refresh Pipelines"):
        try:
            projects = gl.list_projects()
            all_data = []
            for project in projects[:5]:
                pipelines = gl.list_pipelines(str(project["id"]))
                for p in pipelines[:3]:
                    all_data.append({
                        "Project":    project["name"],
                        "Branch":     p["ref"],
                        "Status":     p["status"],
                        "SHA":        p["sha"],
                        "Date":       p["created_at"][:10],
                        "URL":        p["web_url"],
                    })
            st.session_state["pipeline_data"] = all_data
        except Exception as e:
            st.error(f"Failed: {e}")

    pipeline_data = st.session_state.get("pipeline_data", [])

    if pipeline_data:
        # Stats
        total   = len(pipeline_data)
        success = sum(1 for p in pipeline_data if p["Status"] == "success")
        failed  = sum(1 for p in pipeline_data if p["Status"] == "failed")
        running = sum(1 for p in pipeline_data if p["Status"] == "running")

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total",   total)
        c2.metric("Success", success, delta=f"{int(success/total*100)}%" if total else "0%")
        c3.metric("Failed",  failed)
        c4.metric("Running", running)

        st.divider()

        # Table
        for p in pipeline_data:
            status_icon = {
                "success": "✅",
                "failed":  "❌",
                "running": "🔄",
                "pending": "⏳",
                "canceled": "⊘",
            }.get(p["Status"], "•")

            st.markdown(
                f"{status_icon} **{p['Project']}** — `{p['Branch']}` — "
                f"{p['Status']} — {p['Date']} — [View]({p['URL']})"
            )
    else:
        st.info("Click 'Refresh Pipelines' to load data.")

# ── Footer ────────────────────────────────────────
st.divider()
st.markdown(
    "<center><small>IntelliAssist DevOps Agent — Powered by LangGraph + Ollama llama3.1:8b + GitLab API</small></center>",
    unsafe_allow_html=True
)