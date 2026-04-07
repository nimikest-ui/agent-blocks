"""
GitHub Blocks — full GitHub API integration and curated security/AI repo catalog.
GitHubToolBlock : comprehensive GitHub REST API via PyGithub
TopReposBlock   : catalog of 50+ best security/AI repos with clone support
"""
import logging
import os
from typing import Dict, Any, List, Optional
from blocks.base import Block, BlockMetadata, BlockResult, BlockRegistry

log = logging.getLogger(__name__)

# ============================================================================
# Curated repo catalog
# ============================================================================

TOP_SECURITY_REPOS: List[Dict] = [
    # RED TEAM / OFFENSIVE
    {"name": "metasploit-framework", "owner": "rapid7",          "category": "exploitation",       "description": "World's most used penetration testing framework",              "tags": ["exploit","payload","post-exploitation","meterpreter"], "stars": "33k+"},
    {"name": "impacket",            "owner": "fortra",           "category": "windows_exploitation","description": "Python classes for SMB, WMI, Kerberos, NTLM",                 "tags": ["smb","wmi","kerberos","ntlm","windows"],               "stars": "13k+"},
    {"name": "BloodHound",          "owner": "BloodHoundAD",     "category": "active_directory",   "description": "Active Directory attack path visualisation",                    "tags": ["active-directory","graph","privilege-escalation"],     "stars": "10k+"},
    {"name": "CrackMapExec",        "owner": "byt3bl33d3r",      "category": "lateral_movement",   "description": "Swiss army knife for pentesting Windows/AD environments",       "tags": ["smb","winrm","mssql","lateral-movement"],              "stars": "8k+"},
    {"name": "Sliver",              "owner": "BishopFox",        "category": "c2_framework",       "description": "Golang C2 framework — cross-platform implants",                 "tags": ["c2","implant","golang","red-team"],                    "stars": "8k+"},
    {"name": "Havoc",               "owner": "HavocFramework",   "category": "c2_framework",       "description": "Modern and malleable post-exploitation command and control",     "tags": ["c2","post-exploitation","evasion"],                    "stars": "7k+"},
    {"name": "Empire",              "owner": "BC-SECURITY",      "category": "post_exploitation",  "description": "PowerShell/Python post-exploitation framework",                 "tags": ["powershell","agents","post-exploitation"],             "stars": "8k+"},
    {"name": "covenant",            "owner": "cobbr",            "category": "c2_framework",       "description": ".NET C2 framework for red team operations",                     "tags": ["dotnet","c2","red-team"],                             "stars": "4k+"},
    {"name": "ligolo-ng",           "owner": "nicocha30",        "category": "tunneling",          "description": "Advanced tunneling tool for pentesting",                        "tags": ["tunnel","pivot","proxy","tun"],                        "stars": "6k+"},
    {"name": "chisel",              "owner": "jpillora",         "category": "tunneling",          "description": "Fast TCP/UDP tunnel over HTTP via SSH",                         "tags": ["tunnel","http","ssh","proxy"],                         "stars": "12k+"},
    # WEB / APPSEC
    {"name": "nuclei",              "owner": "projectdiscovery", "category": "vulnerability_scanning","description": "Fast vulnerability scanner with community templates",         "tags": ["scan","templates","cve","web"],                        "stars": "21k+"},
    {"name": "nuclei-templates",    "owner": "projectdiscovery", "category": "vulnerability_scanning","description": "Community vulnerability templates for nuclei",               "tags": ["templates","cve","exploit"],                          "stars": "9k+"},
    {"name": "sqlmap",              "owner": "sqlmapproject",    "category": "sql_injection",      "description": "Automatic SQL injection and database takeover tool",             "tags": ["sqli","database","exploitation"],                      "stars": "32k+"},
    {"name": "ffuf",                "owner": "ffuf",             "category": "fuzzing",            "description": "Fast web fuzzer written in Go",                                 "tags": ["fuzzing","web","directory","brute-force"],             "stars": "12k+"},
    {"name": "katana",              "owner": "projectdiscovery", "category": "web_crawling",       "description": "Next-generation crawling and spidering framework",               "tags": ["crawl","spider","web","recon"],                        "stars": "10k+"},
    {"name": "httpx",               "owner": "projectdiscovery", "category": "web_probing",        "description": "Fast HTTP probing toolkit",                                     "tags": ["http","probe","status","web"],                         "stars": "7k+"},
    {"name": "subfinder",           "owner": "projectdiscovery", "category": "subdomain_enumeration","description": "Fast passive subdomain enumeration tool",                     "tags": ["subdomain","dns","passive","recon"],                   "stars": "10k+"},
    {"name": "amass",               "owner": "owasp-amass",      "category": "subdomain_enumeration","description": "In-depth DNS enumeration and network mapping",                "tags": ["dns","subdomain","osint","recon"],                     "stars": "12k+"},
    {"name": "dalfox",              "owner": "hahwul",           "category": "xss",                "description": "Parameter analysis and XSS scanner",                            "tags": ["xss","parameter","web","scanner"],                     "stars": "3k+"},
    {"name": "jwt-tool",            "owner": "ticarpi",          "category": "jwt_attacks",        "description": "Toolkit for testing, tweaking and cracking JWTs",               "tags": ["jwt","token","auth","web"],                            "stars": "5k+"},
    # RECON / OSINT
    {"name": "theHarvester",        "owner": "laramies",         "category": "osint",              "description": "Gather emails, subdomains, hosts from public sources",           "tags": ["osint","email","subdomain","passive"],                 "stars": "11k+"},
    {"name": "spiderfoot",          "owner": "smicallef",        "category": "osint",              "description": "Automated OSINT collection framework",                          "tags": ["osint","automation","recon"],                          "stars": "13k+"},
    {"name": "sherlock",            "owner": "sherlock-project",  "category": "osint",              "description": "Hunt down social media accounts by username",                   "tags": ["osint","social-media","username"],                     "stars": "58k+"},
    {"name": "recon-ng",            "owner": "lanmaster53",      "category": "osint",              "description": "Full-featured reconnaissance framework",                        "tags": ["recon","osint","modules"],                            "stars": "4k+"},
    {"name": "maigret",             "owner": "soxoj",            "category": "osint",              "description": "Collect dossier on person by username (800+ sites)",             "tags": ["osint","username","social"],                           "stars": "10k+"},
    # PASSWORD / CRYPTO
    {"name": "hashcat",             "owner": "hashcat",          "category": "password_cracking",  "description": "World's fastest GPU-based password recovery",                   "tags": ["password","hash","gpu","cracking"],                    "stars": "21k+"},
    {"name": "john",                "owner": "openwall",         "category": "password_cracking",  "description": "John the Ripper — advanced password cracker",                   "tags": ["password","hash","cracking","wordlist"],               "stars": "3k+"},
    {"name": "CeWL",                "owner": "digininja",        "category": "wordlist_generation","description": "Custom wordlist generator from website content",                 "tags": ["wordlist","password","spider"],                        "stars": "2k+"},
    {"name": "kerbrute",            "owner": "ropnop",           "category": "kerberos",           "description": "Bruteforce and enumerate Kerberos",                             "tags": ["kerberos","brute-force","active-directory"],           "stars": "5k+"},
    {"name": "Rubeus",              "owner": "GhostPack",        "category": "kerberos",           "description": "C# toolset for raw Kerberos interaction",                       "tags": ["kerberos","asreproast","pass-the-ticket","windows"],   "stars": "4k+"},
    # FORENSICS
    {"name": "volatility3",         "owner": "volatilityfoundation","category": "memory_forensics","description": "Advanced memory forensics framework",                           "tags": ["memory","forensics","malware","analysis"],             "stars": "7k+"},
    {"name": "autopsy",             "owner": "sleuthkit",        "category": "disk_forensics",     "description": "Digital forensics platform",                                    "tags": ["forensics","disk","analysis","gui"],                   "stars": "2k+"},
    {"name": "YARA",                "owner": "VirusTotal",       "category": "malware_detection",  "description": "Pattern matching for malware researchers",                      "tags": ["yara","malware","pattern","detection"],                "stars": "8k+"},
    {"name": "binwalk",             "owner": "ReFirmLabs",       "category": "firmware_analysis",  "description": "Firmware analysis, extraction and reverse engineering",          "tags": ["firmware","binwalk","extraction","reverse"],           "stars": "10k+"},
    {"name": "oletools",            "owner": "decalage2",        "category": "office_forensics",   "description": "Tools for analysing malicious Microsoft Office documents",       "tags": ["office","macro","malware","forensics"],                "stars": "3k+"},
    # AI / AGENT / LLM
    {"name": "langchain",           "owner": "langchain-ai",     "category": "llm_framework",      "description": "Build LLM-powered applications",                                "tags": ["llm","agent","chain","ai"],                            "stars": "95k+"},
    {"name": "autogen",             "owner": "microsoft",        "category": "multi_agent",        "description": "Multi-agent conversation framework by Microsoft",                "tags": ["multi-agent","llm","conversation"],                    "stars": "34k+"},
    {"name": "crewai",              "owner": "joaomdmoura",      "category": "multi_agent",        "description": "Framework for orchestrating role-playing AI agents",             "tags": ["agents","roles","tasks","ai"],                         "stars": "25k+"},
    {"name": "litellm",             "owner": "BerriAI",          "category": "llm_routing",        "description": "Call 100+ LLMs with OpenAI-compatible format",                  "tags": ["llm","routing","openai","universal"],                  "stars": "15k+"},
    {"name": "openai-python",       "owner": "openai",           "category": "llm_sdk",            "description": "Official OpenAI Python SDK",                                    "tags": ["openai","sdk","gpt","api"],                            "stars": "24k+"},
    {"name": "ollama",              "owner": "jmorganca",        "category": "local_llm",          "description": "Run Llama, Mistral, and other LLMs locally",                    "tags": ["local","llm","llama","mistral"],                       "stars": "90k+"},
    {"name": "LocalAI",             "owner": "go-skynet",        "category": "local_llm",          "description": "Free, open-source OpenAI alternative (local inference)",        "tags": ["local","openai","api","inference"],                    "stars": "25k+"},
    {"name": "anything-llm",        "owner": "Mintplex-Labs",    "category": "rag",                "description": "Full-stack document chatbot with LLM & RAG",                    "tags": ["rag","chat","documents","llm"],                        "stars": "28k+"},
    {"name": "privateGPT",          "owner": "imartinez",        "category": "rag",                "description": "Ask questions to your documents — 100% private",                "tags": ["rag","private","documents","local"],                   "stars": "55k+"},
    # NETWORK / INFRA
    {"name": "pwncat",              "owner": "calebstewart",     "category": "post_exploitation",  "description": "netcat-like tool with post-exploitation features",               "tags": ["reverse-shell","post-exploitation","linux"],           "stars": "4k+"},
    {"name": "nmap",                "owner": "nmap",             "category": "network_scanning",   "description": "Network exploration and security auditing",                      "tags": ["scan","port","network","service"],                     "stars": "9k+"},
    {"name": "masscan",             "owner": "robertdavidgraham","category": "network_scanning",   "description": "Mass IP port scanner (entire Internet in <6 min)",               "tags": ["scan","fast","port","mass"],                           "stars": "23k+"},
    {"name": "bettercap",           "owner": "bettercap",        "category": "network_attacks",    "description": "Swiss army knife for network attacks and monitoring",             "tags": ["mitm","arp","network","sniff"],                        "stars": "16k+"},
    {"name": "responder",           "owner": "lgandx",           "category": "network_poisoning",  "description": "LLMNR/NBT-NS/mDNS poisoner and credential harvester",           "tags": ["llmnr","nbns","ntlm","credential"],                   "stars": "5k+"},
    {"name": "scapy",               "owner": "secdev",           "category": "packet_crafting",    "description": "Python-based interactive packet manipulation program",            "tags": ["packet","craft","network","python"],                   "stars": "10k+"},
]

_INDEX_BY_CATEGORY: Dict[str, List[Dict]] = {}
for _r in TOP_SECURITY_REPOS:
    _INDEX_BY_CATEGORY.setdefault(_r["category"], []).append(_r)


# ============================================================================
# GitHubToolBlock
# ============================================================================

@BlockRegistry.register
class GitHubToolBlock(Block):
    """Comprehensive GitHub API integration using PyGithub."""

    def _get_github(self):
        from github import Github
        token = self.config.get("token") or os.getenv("GITHUB_TOKEN")
        base_url = self.config.get("base_url")
        if base_url:
            from github import GithubEnterprise
            return GithubEnterprise(base_url=base_url, login_or_token=token)
        return Github(login_or_token=token)

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        action = inputs.get("action", "get_repo")
        try:
            g = self._get_github()
            return self._dispatch(g, action, inputs)
        except Exception as e:
            log.error(f"GitHubToolBlock [{action}] error: {e}")
            return BlockResult(success=False, data={"action": action}, error=str(e))

    def _repo(self, g, inputs: Dict[str, Any]):
        owner = inputs.get("owner", "")
        repo = inputs.get("repo", "")
        return g.get_repo(f"{owner}/{repo}" if owner else repo)

    def _dispatch(self, g, action: str, inputs: Dict[str, Any]) -> BlockResult:
        limit = inputs.get("limit", 30)
        query = inputs.get("query", "")

        # ---- Repos ----
        if action == "get_repo":
            r = self._repo(g, inputs)
            return BlockResult(success=True, data={"name": r.full_name, "description": r.description,
                "stars": r.stargazers_count, "forks": r.forks_count, "language": r.language,
                "url": r.html_url, "default_branch": r.default_branch})

        elif action == "list_repos":
            user = g.get_user(inputs.get("owner", ""))
            repos = [{"name": r.name, "stars": r.stargazers_count} for r in user.get_repos()[:limit]]
            return BlockResult(success=True, data={"repos": repos})

        elif action == "create_repo":
            user = g.get_user()
            r = user.create_repo(inputs["repo"], description=inputs.get("description", ""),
                                  private=inputs.get("private", False))
            return BlockResult(success=True, data={"url": r.html_url})

        elif action == "fork_repo":
            r = self._repo(g, inputs)
            fork = g.get_user().create_fork(r)
            return BlockResult(success=True, data={"fork_url": fork.html_url})

        elif action == "star_repo":
            r = self._repo(g, inputs)
            g.get_user().add_to_starred(r)
            return BlockResult(success=True, data={"starred": r.full_name})

        # ---- Code ----
        elif action == "get_file":
            r = self._repo(g, inputs)
            content = r.get_contents(inputs.get("path", ""), ref=inputs.get("branch", r.default_branch))
            decoded = content.decoded_content.decode(errors="replace")
            return BlockResult(success=True, data={"content": decoded, "sha": content.sha, "path": content.path})

        elif action == "create_file":
            r = self._repo(g, inputs)
            result = r.create_file(inputs["path"], inputs.get("message", "Add file"), inputs.get("content", ""),
                                    branch=inputs.get("branch", r.default_branch))
            return BlockResult(success=True, data={"sha": result["content"].sha})

        elif action == "update_file":
            r = self._repo(g, inputs)
            cf = r.get_contents(inputs["path"], ref=inputs.get("branch", r.default_branch))
            result = r.update_file(inputs["path"], inputs.get("message", "Update file"),
                                    inputs.get("content", ""), cf.sha, branch=inputs.get("branch", r.default_branch))
            return BlockResult(success=True, data={"sha": result["content"].sha})

        elif action == "list_files":
            r = self._repo(g, inputs)
            tree = r.get_git_tree(inputs.get("branch", r.default_branch), recursive=True)
            files = [item.path for item in tree.tree if item.type == "blob"]
            return BlockResult(success=True, data={"files": files[:limit]})

        elif action in ("search_code", "search_repos", "search_issues", "search_users"):
            if action == "search_code":
                results = g.search_code(query)
                items = [{"repo": r.repository.full_name, "path": r.path, "url": r.html_url} for r in results[:limit]]
            elif action == "search_repos":
                results = g.search_repositories(query)
                items = [{"name": r.full_name, "stars": r.stargazers_count, "url": r.html_url} for r in results[:limit]]
            elif action == "search_issues":
                results = g.search_issues(query)
                items = [{"title": i.title, "url": i.html_url, "state": i.state} for i in results[:limit]]
            else:
                results = g.search_users(query)
                items = [{"login": u.login, "type": u.type} for u in results[:limit]]
            return BlockResult(success=True, data={"results": items, "count": len(items)})

        elif action == "get_commits":
            r = self._repo(g, inputs)
            commits = [{"sha": c.sha[:8], "message": c.commit.message.splitlines()[0],
                        "author": c.commit.author.name} for c in r.get_commits()[:limit]]
            return BlockResult(success=True, data={"commits": commits})

        elif action == "get_branches":
            r = self._repo(g, inputs)
            branches = [b.name for b in r.get_branches()]
            return BlockResult(success=True, data={"branches": branches})

        elif action == "create_branch":
            r = self._repo(g, inputs)
            src = r.get_branch(inputs.get("source_branch", r.default_branch))
            r.create_git_ref(ref=f"refs/heads/{inputs['branch']}", sha=src.commit.sha)
            return BlockResult(success=True, data={"created": inputs["branch"]})

        # ---- Issues ----
        elif action == "list_issues":
            r = self._repo(g, inputs)
            issues = [{"number": i.number, "title": i.title, "state": i.state} for i in r.get_issues(state="open")[:limit]]
            return BlockResult(success=True, data={"issues": issues})

        elif action == "create_issue":
            r = self._repo(g, inputs)
            issue = r.create_issue(title=inputs.get("title", ""), body=inputs.get("body", ""))
            return BlockResult(success=True, data={"number": issue.number, "url": issue.html_url})

        elif action == "close_issue":
            r = self._repo(g, inputs)
            issue = r.get_issue(inputs.get("issue_number", 0))
            issue.edit(state="closed")
            return BlockResult(success=True, data={"closed": issue.number})

        # ---- PRs ----
        elif action == "list_prs":
            r = self._repo(g, inputs)
            prs = [{"number": p.number, "title": p.title, "state": p.state} for p in r.get_pulls(state="open")[:limit]]
            return BlockResult(success=True, data={"prs": prs})

        elif action == "create_pr":
            r = self._repo(g, inputs)
            pr = r.create_pull(title=inputs.get("title", ""), body=inputs.get("body", ""),
                                head=inputs.get("head_branch", ""), base=inputs.get("base_branch", r.default_branch))
            return BlockResult(success=True, data={"number": pr.number, "url": pr.html_url})

        elif action == "merge_pr":
            r = self._repo(g, inputs)
            pr = r.get_pull(inputs.get("pr_number", 0))
            result = pr.merge()
            return BlockResult(success=True, data={"merged": result.merged, "sha": result.sha})

        # ---- Actions / CI ----
        elif action == "list_workflows":
            r = self._repo(g, inputs)
            wfs = [{"id": w.id, "name": w.name, "state": w.state} for w in r.get_workflows()]
            return BlockResult(success=True, data={"workflows": wfs})

        elif action == "list_runs":
            r = self._repo(g, inputs)
            wf = r.get_workflow(inputs.get("workflow_id", ""))
            runs = [{"id": run.id, "status": run.status, "conclusion": run.conclusion} for run in wf.get_runs()[:limit]]
            return BlockResult(success=True, data={"runs": runs})

        # ---- Releases ----
        elif action == "list_releases":
            r = self._repo(g, inputs)
            releases = [{"tag": rel.tag_name, "name": rel.title, "published": str(rel.published_at)} for rel in r.get_releases()[:limit]]
            return BlockResult(success=True, data={"releases": releases})

        elif action == "get_latest_release":
            r = self._repo(g, inputs)
            rel = r.get_latest_release()
            return BlockResult(success=True, data={"tag": rel.tag_name, "url": rel.html_url})

        else:
            return BlockResult(success=False, data={}, error=f"Unsupported action: {action}")

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="GitHubToolBlock",
            category="integration",
            description="Full GitHub API: repos, code, issues, PRs, actions, search, releases",
            input_ports=["action", "owner", "repo", "query", "path", "branch"],
            output_ports=["result"],
            config_schema={
                "token": {"type": "string", "required": True, "description": "GitHub PAT"},
                "base_url": {"type": "string", "required": False, "description": "GitHub Enterprise URL"},
            },
            icon="🐙",
            color="#24292F",
            port_types={"action": "text", "owner": "text", "repo": "text", "query": "text", "path": "text", "branch": "text", "result": "dict"},
        )


# ============================================================================
# TopReposBlock
# ============================================================================

@BlockRegistry.register
class TopReposBlock(Block):
    """Curated catalog of 50 best security/AI GitHub repos with search and clone."""

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        action = inputs.get("action", "list_all")
        try:
            if action == "list_all":
                return BlockResult(success=True, data={"repos": TOP_SECURITY_REPOS, "count": len(TOP_SECURITY_REPOS)})

            elif action == "list_by_category":
                cat = inputs.get("category", "")
                repos = _INDEX_BY_CATEGORY.get(cat, [])
                return BlockResult(success=True, data={"repos": repos, "category": cat, "count": len(repos)})

            elif action == "search":
                q = inputs.get("query", "").lower()
                results = [r for r in TOP_SECURITY_REPOS
                           if q in r["name"].lower() or q in r["description"].lower()
                           or any(q in t for t in r.get("tags", []))]
                return BlockResult(success=True, data={"results": results, "count": len(results)})

            elif action == "get_tools_for_task":
                task = inputs.get("task_description", "").lower()
                words = set(task.split())
                scored = []
                for r in TOP_SECURITY_REPOS:
                    score = sum(1 for w in words if w in r["description"].lower() or any(w in t for t in r.get("tags", [])))
                    if score:
                        scored.append((score, r))
                scored.sort(reverse=True)
                return BlockResult(success=True, data={"recommendations": [r for _, r in scored[:10]]})

            elif action in ("clone_repo", "clone_category", "update_all", "check_updates"):
                return self._git_action(action, inputs)

            else:
                return BlockResult(success=False, data={}, error=f"Unknown action: {action}")

        except Exception as e:
            log.error(f"TopReposBlock [{action}] error: {e}")
            return BlockResult(success=False, data={}, error=str(e))

    def _git_action(self, action: str, inputs: Dict[str, Any]) -> BlockResult:
        import git as gitpython  # GitPython
        import os, subprocess
        target_path = inputs.get("target_path", os.path.expanduser("~/security-repos"))
        os.makedirs(target_path, exist_ok=True)

        if action == "clone_repo":
            q = inputs.get("query", "")
            repo = next((r for r in TOP_SECURITY_REPOS if r["name"].lower() == q.lower()), None)
            if not repo:
                return BlockResult(success=False, data={}, error=f"Repo '{q}' not in catalog")
            url = f"https://github.com/{repo['owner']}/{repo['name']}.git"
            dest = os.path.join(target_path, repo["name"])
            if os.path.exists(dest):
                return BlockResult(success=True, data={"status": "already_cloned", "path": dest})
            gitpython.Repo.clone_from(url, dest)
            return BlockResult(success=True, data={"cloned": repo["name"], "path": dest})

        elif action == "clone_category":
            cat = inputs.get("category", "")
            repos = _INDEX_BY_CATEGORY.get(cat, [])
            cloned, skipped = [], []
            for r in repos:
                url = f"https://github.com/{r['owner']}/{r['name']}.git"
                dest = os.path.join(target_path, r["name"])
                if os.path.exists(dest):
                    skipped.append(r["name"])
                    continue
                try:
                    gitpython.Repo.clone_from(url, dest)
                    cloned.append(r["name"])
                except Exception as e:
                    log.warning(f"Clone failed {r['name']}: {e}")
            return BlockResult(success=True, data={"cloned": cloned, "skipped": skipped})

        elif action in ("update_all", "check_updates"):
            results = []
            for entry in os.scandir(target_path):
                if not entry.is_dir():
                    continue
                try:
                    repo_obj = gitpython.Repo(entry.path)
                    if action == "update_all":
                        repo_obj.remotes.origin.pull()
                        results.append({"name": entry.name, "status": "updated"})
                    else:
                        repo_obj.remotes.origin.fetch()
                        behind = list(repo_obj.iter_commits("HEAD..origin/HEAD"))
                        results.append({"name": entry.name, "commits_behind": len(behind)})
                except Exception as e:
                    results.append({"name": entry.name, "error": str(e)})
            return BlockResult(success=True, data={"results": results})

        return BlockResult(success=False, data={}, error="Unknown git action")

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="TopReposBlock",
            category="integration",
            description="Catalog of 50+ best security/AI repos with search and git clone support",
            input_ports=["action", "category", "query", "target_path"],
            output_ports=["repos", "results"],
            config_schema={
                "default_clone_path": {"type": "string", "default": "~/security-repos"},
            },
            icon="⭐",
            color="#F59E0B",
            port_types={"action": "text", "category": "text", "query": "text", "target_path": "text", "repos": "dict", "results": "dict"},
        )
