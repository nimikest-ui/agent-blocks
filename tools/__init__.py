"""
tools/__init__.py — unified interface for both tool catalogs.

Usage:
    from tools import security_catalog, linux_catalog, merged_search

    results = merged_search("sql injection")
    tool = linux_catalog.get("nmap")
    tool = security_catalog.get("sqlmap")
"""

from tools.catalog import ToolCatalog, Tool, ToolExample
from tools.linux_catalog import LinuxToolCatalog, LinuxTool, ALL_LINUX_TOOLS

# Default instances
security_catalog = ToolCatalog()
linux_catalog = LinuxToolCatalog()


def merged_search(query: str, limit: int = 20):
    """Search across both catalogs and return combined results."""
    sec_results = security_catalog.search(query)
    lin_results = linux_catalog.search(query, limit=limit)
    seen = set()
    combined = []
    for t in sec_results:
        if t.name not in seen:
            combined.append({"source": "security", "tool": t})
            seen.add(t.name)
    for t in lin_results:
        if t.name not in seen:
            combined.append({"source": "linux", "tool": t})
            seen.add(t.name)
    return combined[:limit]


def recommend_for_task(task_description: str, max_results: int = 10):
    """Get tool recommendations for a task from both catalogs."""
    sec = security_catalog.recommend(task_description) if hasattr(security_catalog, "recommend") else []
    lin = linux_catalog.recommend_for_task(task_description, max_results=max_results)
    return {
        "security_tools": sec[:max_results],
        "linux_tools": lin[:max_results],
    }


def catalog_stats():
    """Return statistics about both catalogs."""
    lin_stats = linux_catalog.stats()
    return {
        "linux_catalog": lin_stats,
        "total_tools": lin_stats["total"],
    }


__all__ = [
    "ToolCatalog", "Tool", "ToolExample",
    "LinuxToolCatalog", "LinuxTool", "ALL_LINUX_TOOLS",
    "security_catalog", "linux_catalog",
    "merged_search", "recommend_for_task", "catalog_stats",
]
