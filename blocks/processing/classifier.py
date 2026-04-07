"""
Task Classifier Block
Detects the type/intent of a user message so downstream blocks can route
to the appropriate specialist provider or tool.

Categories (extensible):
  recon, web_app, exploitation, post_exploitation, wireless,
  crypto, forensics, code, report, general
"""
import re
from typing import Dict, Any, List, Tuple
from blocks.base import Block, BlockMetadata, BlockResult, BlockRegistry


# ---------------------------------------------------------------------------
# Keyword rule table  (category → list of regex patterns)
# ---------------------------------------------------------------------------
_RULES: List[Tuple[str, List[str]]] = [
    ("recon", [
        r"\b(nmap|masscan|rustscan|scan|enumerate|discover|port|service|version detect)\b",
        r"\b(whois|dnsenum|dig|subdomain|dns|osint|harvester|recon|footprint)\b",
        r"\b(shodan|censys|passive recon|network map)\b",
    ]),
    ("web_app", [
        r"\b(sqli|sql injection|sqlmap|xss|cross.site|csrf|ssrf|xxe|deserialization)\b",
        r"\b(directory|fuzz|gobuster|ffuf|dirb|nikto|burp|proxy|web app|webapp)\b",
        r"\b(login form|http|https|cookie|jwt|endpoint|api key)\b",
    ]),
    ("exploitation", [
        r"\b(exploit|metasploit|msfvenom|payload|shellcode|reverse shell|bind shell)\b",
        r"\b(hydra|brute.?force|credential|password crack|john|hashcat|medusa)\b",
        r"\b(searchsploit|cve|eternalblue|buffer overflow|rop chain)\b",
    ]),
    ("post_exploitation", [
        r"\b(privilege.?escal|privesc|lpe|root|suid|sudo|capabilities)\b",
        r"\b(mimikatz|bloodhound|impacket|lsass|sam|ntlm|kerberos|ticket)\b",
        r"\b(persistence|backdoor|cron|registry|lateral.?move|pass.the.hash)\b",
        r"\b(active directory|domain controller|dc|ad|sharphound|empire)\b",
    ]),
    ("wireless", [
        r"\b(wifi|wireless|wpa|wpa2|wep|wps|aircrack|wifite|handshake|beacon)\b",
        r"\b(deauth|aireplay|airodump|monitor.?mode|bssid|essid)\b",
    ]),
    ("crypto", [
        r"\b(hash|md5|sha|bcrypt|encrypt|decrypt|cipher|rsa|aes|padding.oracle)\b",
        r"\b(base64|rot13|xor|caesar|vigenere|wiener|frequency.analysis)\b",
    ]),
    ("forensics", [
        r"\b(pcap|wireshark|tshark|tcpdump|packet.capture|volatility|memory.dump)\b",
        r"\b(steganography|steghide|binwalk|foremost|carving|exiftool|strings)\b",
        r"\b(log analysis|artifact|evidence|timeline|disk image)\b",
    ]),
    ("code", [
        r"\b(write|create|generate|fix|debug|refactor|script|python|bash|c\+\+|rust)\b",
        r"\b(function|class|module|library|algorithm|code|program|snippet)\b",
    ]),
    ("report", [
        r"\b(report|document|summarize|write up|findings|remediation|pentest report)\b",
        r"\b(executive summary|risk rating|cvss|recommendation)\b",
    ]),
]

_COMPILED_RULES: List[Tuple[str, List[re.Pattern]]] = [
    (cat, [re.compile(p, re.IGNORECASE) for p in patterns])
    for cat, patterns in _RULES
]


def classify_text(text: str) -> Tuple[str, Dict[str, int]]:
    """Return (best_category, {category: score, ...})"""
    scores: Dict[str, int] = {}
    for category, patterns in _COMPILED_RULES:
        score = sum(len(p.findall(text)) for p in patterns)
        if score:
            scores[category] = score
    if not scores:
        return "general", {}
    best = max(scores, key=lambda k: scores[k])
    return best, scores


@BlockRegistry.register
class TaskClassifierBlock(Block):
    """
    Classifies the incoming message into a task category using
    keyword/regex rules (no LLM required — instant, zero-cost).

    Config options:
        method        : "regex" | "llm"  (default: "regex")
        llm_block_id  : str  - block_id of an LLM block to call when method="llm"
        fallback      : str  - category to use if nothing matched (default: "general")
    """

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        message = inputs.get("message", "")
        method = self.config.get("method", "regex")

        if method == "regex":
            category, scores = classify_text(message)
            return BlockResult(
                success=True,
                data={
                    "message": message,
                    "task_type": category,
                    "scores": scores,
                    "method": "regex",
                },
                metadata={"categories_matched": len(scores)},
            )

        # LLM-based classification (delegates to an upstream LLM result)
        llm_response = inputs.get("llm_response", "")
        if llm_response:
            category = llm_response.strip().lower().split()[0]
            return BlockResult(
                success=True,
                data={"message": message, "task_type": category, "method": "llm"},
            )

        return BlockResult(
            success=True,
            data={"message": message, "task_type": self.config.get("fallback", "general"), "method": "fallback"},
        )

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="TaskClassifierBlock",
            category="processing",
            description="Classifies user message into task category (recon, web_app, exploitation, etc.)",
            input_ports=["message"],
            output_ports=["task_type", "message"],
            config_schema={
                "method": {"type": "string", "default": "regex", "enum": ["regex", "llm"]},
                "fallback": {"type": "string", "default": "general"},
            },
            icon="🏷️",
            color="#F59E0B",
            port_types={"message": "text", "task_type": "text"},
        )
