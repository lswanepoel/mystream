import httpx
from typing import Any

from backend.config import settings


async def execute_tool(tool_name: str, tool_input: dict) -> Any:
    if tool_name == "brave_search":
        return await _brave_search(tool_input.get("query", ""))
    elif tool_name == "github_create_issue":
        return await _github_create_issue(tool_input)
    elif tool_name == "github_get_repo":
        return await _github_get_repo(tool_input)
    else:
        return {"error": f"Unknown tool: {tool_name}"}


async def _brave_search(query: str) -> dict:
    if not settings.brave_api_key:
        return {"error": "Brave API key not configured", "results": []}

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(
            "https://api.search.brave.com/res/v1/web/search",
            headers={
                "Accept": "application/json",
                "X-Subscription-Token": settings.brave_api_key,
            },
            params={"q": query, "count": 5},
        )
        if resp.status_code == 200:
            data = resp.json()
            results = [
                {
                    "title": item.get("title"),
                    "url": item.get("url"),
                    "description": item.get("description"),
                }
                for item in data.get("web", {}).get("results", [])[:5]
            ]
            return {"results": results, "query": query}
        return {"error": f"Search failed: {resp.status_code}", "results": []}


async def _github_create_issue(input_: dict) -> dict:
    if not settings.github_token:
        return {"error": "GitHub token not configured"}

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            f"https://api.github.com/repos/{input_.get('owner')}/{input_.get('repo')}/issues",
            headers={
                "Authorization": f"Bearer {settings.github_token}",
                "Accept": "application/vnd.github+json",
            },
            json={"title": input_.get("title", ""), "body": input_.get("body", "")},
        )
        if resp.status_code == 201:
            data = resp.json()
            return {"issue_number": data["number"], "url": data["html_url"]}
        return {"error": f"Failed: {resp.status_code} {resp.text}"}


async def _github_get_repo(input_: dict) -> dict:
    if not settings.github_token:
        return {"error": "GitHub token not configured"}

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(
            f"https://api.github.com/repos/{input_.get('owner')}/{input_.get('repo')}",
            headers={"Authorization": f"Bearer {settings.github_token}"},
        )
        if resp.status_code == 200:
            data = resp.json()
            return {
                "name": data["name"],
                "description": data.get("description"),
                "stars": data["stargazers_count"],
                "url": data["html_url"],
            }
        return {"error": f"Not found: {resp.status_code}"}
