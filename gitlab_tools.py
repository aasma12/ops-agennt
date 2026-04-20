"""
GitLab Tools — HTTP client for GitLab API v4
"""
import os
import base64
import urllib.parse
import httpx

def _gitlab_url():
    return os.environ.get("GITLAB_URL", "https://gitlab.com")

def _gitlab_token():
    return os.environ.get("GITLAB_TOKEN", "glpat-g5qL6aBrJPhmB6R538mVxGM6MQpvOjEKdTpreGtmdA8.01.1705wvgpn")

def _headers():
    return {
        "PRIVATE-TOKEN": _gitlab_token(),
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


def _get(path: str, params: dict = None) -> dict:
    with httpx.Client(timeout=20, verify=False) as client:
        res = client.get(
            f"{_gitlab_url()}/api/v4{path}",
            params=params,
            headers=_headers(),
        )
        res.raise_for_status()
        return res.json()


def _post(path: str, body: dict) -> dict:
    with httpx.Client(timeout=20, verify=False) as client:
        res = client.post(
            f"{_gitlab_url()}/api/v4{path}",
            json=body,
            headers=_headers(),
        )
        res.raise_for_status()
        return res.json()


def _put(path: str, body: dict) -> dict:
    with httpx.Client(timeout=20, verify=False) as client:
        res = client.put(
            f"{_gitlab_url()}/api/v4{path}",
            json=body,
            headers=_headers(),
        )
        res.raise_for_status()
        return res.json() if res.content else {"status": "success"}


# ── GitLab Operations ───────────────────────────

def list_projects(membership: bool = True) -> list:
    data = _get("/projects", {
        "membership": str(membership).lower(),
        "per_page": 20,
        "order_by": "updated_at",
    })
    return [
        {
            "id": p["id"],
            "name": p["name"],
            "path": p["path_with_namespace"],
            "url": p["web_url"],
            "default_branch": p.get("default_branch", "main"),
        }
        for p in data
    ]


def list_pipelines(project_id: str, status: str = None) -> list:
    encoded = urllib.parse.quote(str(project_id), safe="")
    params = {"per_page": 10, "order_by": "updated_at", "sort": "desc"}
    if status:
        params["status"] = status
    data = _get(f"/projects/{encoded}/pipelines", params)
    return [
        {
            "id": p["id"],
            "status": p["status"],
            "ref": p["ref"],
            "sha": p["sha"][:8],
            "created_at": p["created_at"],
            "web_url": p["web_url"],
        }
        for p in data
    ]


def get_pipeline_jobs(project_id: str, pipeline_id: int) -> list:
    encoded = urllib.parse.quote(str(project_id), safe="")
    jobs = _get(f"/projects/{encoded}/pipelines/{pipeline_id}/jobs")
    return [
        {
            "id": j["id"],
            "name": j["name"],
            "stage": j["stage"],
            "status": j["status"],
            "failure_reason": j.get("failure_reason", ""),
            "duration": j.get("duration"),
        }
        for j in jobs
    ]


def get_job_log(project_id: str, job_id: int) -> str:
    encoded = urllib.parse.quote(str(project_id), safe="")
    try:
        with httpx.Client(timeout=20, verify=False) as client:
            res = client.get(
                f"{_gitlab_url()}/api/v4/projects/{encoded}/jobs/{job_id}/trace",
                headers=_headers(),
            )
            return res.text[:1000]
    except Exception as e:
        return f"Could not fetch log: {e}"


def get_file(project_id: str, file_path: str, ref: str = "HEAD") -> str:
    encoded_project = urllib.parse.quote(str(project_id), safe="")
    encoded_file    = urllib.parse.quote(file_path, safe="")
    try:
        data = _get(
            f"/projects/{encoded_project}/repository/files/{encoded_file}",
            {"ref": ref}
        )
        return base64.b64decode(data.get("content", "")).decode("utf-8", errors="replace")
    except Exception:
        return ""


def push_file(
    project_id: str,
    file_path: str,
    content: str,
    commit_message: str,
    branch: str,
) -> dict:
    encoded_project = urllib.parse.quote(str(project_id), safe="")
    encoded_file    = urllib.parse.quote(file_path, safe="")

    existing = get_file(project_id, file_path, branch)
    method = "update" if existing else "create"

    body = {
        "branch":         branch,
        "content":        content,
        "commit_message": commit_message,
        "encoding":       "text",
    }

    with httpx.Client(timeout=20, verify=False) as client:
        fn = client.put if method == "update" else client.post
        res = fn(
            f"{_gitlab_url()}/api/v4/projects/{encoded_project}/repository/files/{encoded_file}",
            json=body,
            headers=_headers(),
        )
        res.raise_for_status()

    return {
        "file": file_path,
        "branch": branch,
        "action": method,
        "url": f"{_gitlab_url()}/{project_id}/-/blob/{branch}/{file_path}",
    }


def create_merge_request(
    project_id: str,
    title: str,
    source_branch: str,
    target_branch: str,
    description: str = "",
) -> dict:
    encoded = urllib.parse.quote(str(project_id), safe="")
    result = _post(f"/projects/{encoded}/merge_requests", {
        "title":         title,
        "source_branch": source_branch,
        "target_branch": target_branch,
        "description":   description,
    })
    return {
        "id":    result["iid"],
        "title": result["title"],
        "url":   result["web_url"],
    }


def create_branch(project_id: str, branch: str, ref: str = "main") -> dict:
    encoded = urllib.parse.quote(str(project_id), safe="")
    result = _post(f"/projects/{encoded}/repository/branches", {
        "branch": branch,
        "ref":    ref,
    })
    return {
        "name": result["name"],
        "url":  result["web_url"],
    }