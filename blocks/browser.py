"""
Browser Automation Blocks — Playwright-based.
BrowserControlBlock  : full automation (navigate, click, screenshot, JS, …)
BrowserLoginBlock    : auth flows (form, OAuth, 2FA, session save/restore)
BrowserStealthBlock  : anti-detection hardened browser
All heavy imports are lazy (inside methods).
"""
import logging
import time
import random
from typing import Dict, Any, Optional, List
from blocks.base import Block, BlockMetadata, BlockResult, BlockRegistry

log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Realistic User-Agent pool
# ---------------------------------------------------------------------------
_USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_3) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:124.0) Gecko/20100101 Firefox/124.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14.4; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36 Edg/121.0.0.0",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_3 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.6261.105 Mobile Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 OPR/108.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:122.0) Gecko/20100101 Firefox/122.0",
    "Mozilla/5.0 (Windows NT 10.0; WOW64; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_2_1) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 6.1; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Linux; Android 13; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.6261.105 Mobile Safari/537.36",
    "Mozilla/5.0 (iPad; CPU OS 17_3 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64; rv:121.0) Gecko/20100101 Firefox/121.0",
]


# ============================================================================
# BrowserControlBlock
# ============================================================================

@BlockRegistry.register
class BrowserControlBlock(Block):
    """Full browser automation with Playwright — navigate, click, type, screenshot, JS, and more."""

    def __init__(self, block_id: str, config: Dict[str, Any] = None):
        super().__init__(block_id, config)
        self.playwright = None
        self.browser = None
        self.context = None
        self.page = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def start_browser(self):
        from playwright.sync_api import sync_playwright
        if self.browser is not None:
            return
        self.playwright = sync_playwright().start()
        browser_type = self.config.get("browser_type", "chromium")
        headless = self.config.get("headless", True)
        slow_mo = self.config.get("slow_mo", 0)
        proxy_conf = {"server": self.config["proxy"]} if self.config.get("proxy") else None
        launch_kw = dict(headless=headless, slow_mo=slow_mo)
        if proxy_conf:
            launch_kw["proxy"] = proxy_conf
        if self.config.get("downloads_path"):
            launch_kw["downloads_path"] = self.config["downloads_path"]
        self.browser = getattr(self.playwright, browser_type).launch(**launch_kw)
        viewport = self.config.get("viewport", {"width": 1280, "height": 800})
        ua = self.config.get("user_agent", random.choice(_USER_AGENTS))
        ctx_kw = dict(viewport=viewport, user_agent=ua,
                      ignore_https_errors=self.config.get("ignore_https_errors", False))
        self.context = self.browser.new_context(**ctx_kw)
        self.page = self.context.new_page()

    def stop_browser(self):
        try:
            if self.page: self.page.close()
            if self.context: self.context.close()
            if self.browser: self.browser.close()
            if self.playwright: self.playwright.stop()
        except Exception as e:
            log.warning(f"stop_browser: {e}")
        finally:
            self.page = self.context = self.browser = self.playwright = None

    def restart_browser(self):
        self.stop_browser()
        self.start_browser()

    def _ensure(self):
        if self.browser is None:
            self.start_browser()

    # ------------------------------------------------------------------
    # Process
    # ------------------------------------------------------------------
    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        action = inputs.get("action", "navigate")
        try:
            self._ensure()
            return self._dispatch(action, inputs)
        except Exception as e:
            log.error(f"BrowserControlBlock [{action}] error: {e}")
            return BlockResult(success=False, data={"action": action}, error=str(e))

    def _dispatch(self, action: str, inputs: Dict[str, Any]) -> BlockResult:
        p = self.page
        timeout = inputs.get("timeout", self.config.get("timeout", 30000))
        sel = inputs.get("selector", "")

        if action == "navigate":
            url = inputs.get("url", "")
            p.goto(url, timeout=timeout)
            return BlockResult(success=True, data={"url": p.url, "title": p.title()})

        elif action == "click":
            p.click(sel, timeout=timeout)
            return BlockResult(success=True, data={"clicked": sel})

        elif action == "type_text":
            p.fill(sel, inputs.get("text", ""))
            return BlockResult(success=True, data={"filled": sel})

        elif action == "press_key":
            p.keyboard.press(inputs.get("key", "Enter"))
            return BlockResult(success=True, data={"key": inputs.get("key")})

        elif action == "scroll":
            x = inputs.get("x", 0)
            y = inputs.get("y", 300)
            p.evaluate(f"window.scrollBy({x}, {y})")
            return BlockResult(success=True, data={"scrolled": (x, y)})

        elif action == "hover":
            p.hover(sel, timeout=timeout)
            return BlockResult(success=True, data={"hovered": sel})

        elif action == "screenshot":
            path = inputs.get("screenshot_path", "/tmp/screenshot.png")
            p.screenshot(path=path, full_page=inputs.get("full_page", False))
            return BlockResult(success=True, data={"path": path})

        elif action == "get_text":
            text = p.inner_text(sel) if sel else p.inner_text("body")
            return BlockResult(success=True, data={"text": text})

        elif action == "get_html":
            html = p.inner_html(sel) if sel else p.content()
            return BlockResult(success=True, data={"html": html})

        elif action == "get_attribute":
            attr = inputs.get("attribute", "href")
            val = p.get_attribute(sel, attr)
            return BlockResult(success=True, data={"value": val})

        elif action == "wait_for_selector":
            p.wait_for_selector(sel, timeout=timeout)
            return BlockResult(success=True, data={"found": sel})

        elif action == "wait_for_navigation":
            p.wait_for_load_state("networkidle", timeout=timeout)
            return BlockResult(success=True, data={"url": p.url})

        elif action == "go_back":
            p.go_back(timeout=timeout)
            return BlockResult(success=True, data={"url": p.url})

        elif action == "go_forward":
            p.go_forward(timeout=timeout)
            return BlockResult(success=True, data={"url": p.url})

        elif action == "reload":
            p.reload(timeout=timeout)
            return BlockResult(success=True, data={"url": p.url})

        elif action == "execute_script":
            result = p.evaluate(inputs.get("script", "null"))
            return BlockResult(success=True, data={"result": result})

        elif action == "drag_and_drop":
            src = inputs.get("source_selector", sel)
            dst = inputs.get("target_selector", "")
            p.drag_and_drop(src, dst)
            return BlockResult(success=True, data={"dragged": src, "dropped": dst})

        elif action == "select_option":
            val = p.select_option(sel, inputs.get("value", ""))
            return BlockResult(success=True, data={"selected": val})

        elif action == "upload_file":
            p.set_input_files(sel, inputs.get("file_path", ""))
            return BlockResult(success=True, data={"uploaded": inputs.get("file_path")})

        elif action == "get_all_links":
            links = p.evaluate("Array.from(document.links).map(a=>({href:a.href,text:a.innerText.trim()}))")
            return BlockResult(success=True, data={"links": links, "count": len(links)})

        elif action == "get_all_images":
            imgs = p.evaluate("Array.from(document.images).map(i=>({src:i.src,alt:i.alt}))")
            return BlockResult(success=True, data={"images": imgs})

        elif action == "get_page_title":
            return BlockResult(success=True, data={"title": p.title()})

        elif action == "get_current_url":
            return BlockResult(success=True, data={"url": p.url})

        elif action == "set_viewport":
            vp = inputs.get("viewport", {"width": 1920, "height": 1080})
            p.set_viewport_size(vp)
            return BlockResult(success=True, data={"viewport": vp})

        elif action == "intercept_requests":
            pattern = inputs.get("pattern", "**")
            captured = []
            def handler(route, req):
                captured.append({"url": req.url, "method": req.method})
                route.continue_()
            p.route(pattern, handler)
            return BlockResult(success=True, data={"intercepting": pattern, "captured_ref": id(captured)})

        elif action == "block_resources":
            types = inputs.get("resource_types", ["image", "font", "media"])
            p.route("**/*", lambda route, req: route.abort()
                    if req.resource_type in types else route.continue_())
            return BlockResult(success=True, data={"blocked_types": types})

        elif action == "start":
            self.start_browser()
            return BlockResult(success=True, data={"status": "started"})

        elif action == "stop":
            self.stop_browser()
            return BlockResult(success=True, data={"status": "stopped"})

        else:
            return BlockResult(success=False, data={}, error=f"Unknown action: {action}")

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="BrowserControlBlock",
            category="browser",
            description="Full browser automation with Playwright",
            input_ports=["action", "url", "selector", "text", "script"],
            output_ports=["result", "text", "html", "screenshot"],
            config_schema={
                "headless": {"type": "boolean", "default": True},
                "browser_type": {"type": "string", "default": "chromium", "enum": ["chromium","firefox","webkit"]},
                "viewport": {"type": "object", "default": {"width": 1280, "height": 800}},
                "user_agent": {"type": "string", "required": False},
                "proxy": {"type": "string", "required": False},
                "slow_mo": {"type": "integer", "default": 0},
                "downloads_path": {"type": "string", "required": False},
                "ignore_https_errors": {"type": "boolean", "default": False},
                "timeout": {"type": "integer", "default": 30000},
            },
            icon="🌐",
            color="#0EA5E9",
            port_types={"action": "text", "url": "text", "selector": "text", "text": "text", "script": "text", "result": "dict", "html": "text", "screenshot": "image"},
        )


# ============================================================================
# BrowserLoginBlock
# ============================================================================

@BlockRegistry.register
class BrowserLoginBlock(BrowserControlBlock):
    """Handle authentication flows: form login, OAuth, 2FA, session save/restore."""

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        action = inputs.get("action", "login_form")
        try:
            self._ensure()
            if action == "login_form":       return self._login_form(inputs)
            elif action == "login_oauth":    return self._login_oauth(inputs)
            elif action == "login_2fa":      return self._login_2fa(inputs)
            elif action == "save_session":   return self._save_session(inputs)
            elif action == "load_session":   return self._load_session(inputs)
            elif action == "check_logged_in":return self._check_logged_in(inputs)
            elif action == "logout":         return self._logout(inputs)
            elif action == "rotate_session": return self._rotate_session(inputs)
            else:
                return super().process(inputs)
        except Exception as e:
            log.error(f"BrowserLoginBlock [{action}] error: {e}")
            return BlockResult(success=False, data={}, error=str(e))

    def _login_form(self, inputs: Dict[str, Any]) -> BlockResult:
        site = inputs.get("site_config", {})
        creds = inputs.get("credentials", {})
        p = self.page
        p.goto(site.get("login_url", ""), timeout=30000)
        p.fill(site.get("username_selector", "#username"), creds.get("username", ""))
        p.fill(site.get("password_selector", "#password"), creds.get("password", ""))
        p.click(site.get("submit_selector", "[type=submit]"))
        p.wait_for_load_state("networkidle", timeout=15000)
        success_sel = site.get("success_indicator", "")
        if success_sel:
            try:
                p.wait_for_selector(success_sel, timeout=8000)
                return BlockResult(success=True, data={"logged_in": True, "url": p.url})
            except Exception:
                return BlockResult(success=False, data={"logged_in": False, "url": p.url}, error="Success indicator not found")
        return BlockResult(success=True, data={"logged_in": True, "url": p.url})

    def _login_oauth(self, inputs: Dict[str, Any]) -> BlockResult:
        site = inputs.get("site_config", {})
        creds = inputs.get("credentials", {})
        p = self.page
        p.goto(site.get("login_url", ""), timeout=30000)
        oauth_btn = site.get("oauth_button_selector", "[data-provider]")
        if p.is_visible(oauth_btn):
            with self.context.expect_page() as popup_info:
                p.click(oauth_btn)
            popup = popup_info.value
            popup.wait_for_load_state()
            if creds.get("username"):
                popup.fill(site.get("oauth_email_selector", "#email"), creds["username"])
            if creds.get("password"):
                popup.fill(site.get("oauth_pass_selector", "#password"), creds["password"])
                popup.click("[type=submit]")
            popup.wait_for_close(timeout=30000)
        p.wait_for_load_state("networkidle", timeout=15000)
        return BlockResult(success=True, data={"logged_in": True, "url": p.url, "method": "oauth"})

    def _login_2fa(self, inputs: Dict[str, Any]) -> BlockResult:
        site = inputs.get("site_config", {})
        creds = inputs.get("credentials", {})
        p = self.page
        totp_secret = creds.get("totp_secret", "")
        sel_2fa = site.get("two_fa_selector", "[name=otp]")
        try:
            p.wait_for_selector(sel_2fa, timeout=10000)
        except Exception:
            return BlockResult(success=True, data={"logged_in": True, "two_fa": "not_required"})
        if totp_secret:
            import pyotp
            totp = pyotp.TOTP(totp_secret)
            code = totp.now()
        else:
            code = inputs.get("otp_code", "")
            if not code:
                return BlockResult(success=False, data={}, error="2FA prompt detected but no totp_secret or otp_code provided")
        p.fill(sel_2fa, code)
        p.click(site.get("two_fa_submit", "[type=submit]"))
        p.wait_for_load_state("networkidle", timeout=10000)
        return BlockResult(success=True, data={"logged_in": True, "two_fa": "completed"})

    def _save_session(self, inputs: Dict[str, Any]) -> BlockResult:
        import json
        path = inputs.get("session_name", "/tmp/browser_session.json")
        cookies = self.context.cookies()
        storage = self.page.evaluate("({ls: {...localStorage}, ss: {...sessionStorage}})")
        data = {"cookies": cookies, "local_storage": storage.get("ls", {}), "session_storage": storage.get("ss", {})}
        with open(path, "w") as f:
            json.dump(data, f, indent=2, default=str)
        return BlockResult(success=True, data={"saved": path, "cookie_count": len(cookies)})

    def _load_session(self, inputs: Dict[str, Any]) -> BlockResult:
        import json
        path = inputs.get("session_name", "/tmp/browser_session.json")
        with open(path) as f:
            data = json.load(f)
        self.context.add_cookies(data.get("cookies", []))
        ls = data.get("local_storage", {})
        if ls:
            self.page.evaluate(f"Object.entries({json.dumps(ls)}).forEach(([k,v])=>localStorage.setItem(k,v))")
        return BlockResult(success=True, data={"loaded": path})

    def _check_logged_in(self, inputs: Dict[str, Any]) -> BlockResult:
        site = inputs.get("site_config", {})
        sel = site.get("success_indicator", "")
        if not sel:
            return BlockResult(success=True, data={"logged_in": "unknown"})
        is_visible = self.page.is_visible(sel)
        return BlockResult(success=True, data={"logged_in": is_visible})

    def _logout(self, inputs: Dict[str, Any]) -> BlockResult:
        site = inputs.get("site_config", {})
        sel = site.get("logout_selector", "a[href*=logout]")
        self.page.click(sel)
        self.page.wait_for_load_state("networkidle", timeout=10000)
        return BlockResult(success=True, data={"logged_out": True, "url": self.page.url})

    def _rotate_session(self, inputs: Dict[str, Any]) -> BlockResult:
        self._logout(inputs)
        return self._login_form(inputs)

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="BrowserLoginBlock",
            category="browser",
            description="Handle auth flows: form, OAuth, 2FA, session save/restore",
            input_ports=["action", "site_config", "credentials", "session_name"],
            output_ports=["logged_in", "url"],
            config_schema={
                "headless": {"type": "boolean", "default": True},
                "browser_type": {"type": "string", "default": "chromium"},
            },
            icon="🔐",
            color="#EF4444",
            port_types={"action": "text", "site_config": "dict", "credentials": "dict", "session_name": "text", "logged_in": "text", "url": "text"},
        )


# ============================================================================
# BrowserStealthBlock
# ============================================================================

_STEALTH_JS = """
() => {
    // Hide webdriver flag
    Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
    // Spoof plugins
    Object.defineProperty(navigator, 'plugins', {get: () => [1, 2, 3, 4, 5]});
    // Spoof languages
    Object.defineProperty(navigator, 'languages', {get: () => ['en-US', 'en']});
    // Randomize canvas
    const origGetCtx = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function(type, ...args) {
        const ctx = origGetCtx.apply(this, [type, ...args]);
        if (type === '2d') {
            const origFill = ctx.fillText.bind(ctx);
            ctx.fillText = function(text, x, y, ...rest) {
                return origFill(text, x + Math.random() * 0.01, y + Math.random() * 0.01, ...rest);
            };
        }
        return ctx;
    };
    // Remove automation chrome object
    delete window.cdc_adoQpoasnfa76pfcZLmcfl_Array;
    delete window.cdc_adoQpoasnfa76pfcZLmcfl_Promise;
    delete window.cdc_adoQpoasnfa76pfcZLmcfl_Symbol;
}
"""

_STEALTH_PROFILES = {
    "low":    {"min_delay": 100, "max_delay": 300, "mouse_jitter": False},
    "medium": {"min_delay": 200, "max_delay": 800, "mouse_jitter": True},
    "high":   {"min_delay": 500, "max_delay": 2000, "mouse_jitter": True},
}


@BlockRegistry.register
class BrowserStealthBlock(BrowserControlBlock):
    """Anti-detection browser: stealth JS injection, UA rotation, random delays, mouse jitter."""

    def start_browser(self):
        super().start_browser()
        # Inject stealth JS before every page load
        self.context.add_init_script(_STEALTH_JS)
        # Spoof timezone/locale
        tz = self.config.get("timezone", "America/New_York")
        self.context.set_extra_http_headers({"Accept-Language": "en-US,en;q=0.9"})
        log.info(f"BrowserStealthBlock: stealth mode active (tz={tz})")

    def _jitter_delay(self):
        profile_name = self.config.get("stealth_profile", "medium")
        profile = _STEALTH_PROFILES.get(profile_name, _STEALTH_PROFILES["medium"])
        delay = random.uniform(profile["min_delay"], profile["max_delay"]) / 1000
        time.sleep(delay)

    def _random_mouse_wiggle(self):
        profile_name = self.config.get("stealth_profile", "medium")
        if not _STEALTH_PROFILES.get(profile_name, {}).get("mouse_jitter"):
            return
        if self.page:
            x = random.randint(100, 800)
            y = random.randint(100, 600)
            self.page.mouse.move(x, y)

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        self._jitter_delay()
        self._random_mouse_wiggle()
        # Rotate UA on navigate
        if inputs.get("action") == "navigate":
            ua = random.choice(_USER_AGENTS)
            if self.context:
                self.context.set_extra_http_headers({"User-Agent": ua})
        return super().process(inputs)

    def metadata(self) -> BlockMetadata:
        meta = super().metadata()
        meta.name = "BrowserStealthBlock"
        meta.description = "Anti-detection browser with stealth JS, UA rotation, random delays, mouse jitter"
        meta.icon = "🥷"
        meta.color = "#1F2937"
        meta.config_schema["stealth_profile"] = {"type": "string", "default": "medium", "enum": ["low","medium","high"]}
        meta.config_schema["timezone"] = {"type": "string", "default": "America/New_York"}
        return meta
