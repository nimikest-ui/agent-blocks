"""
Vision Blocks — screenshot capture, LLM vision analysis, visual autonomous agent.
ScreenCaptureBlock  : cross-platform screen/window capture via mss + pygetwindow
VisionAnalysisBlock : send images to GPT-4o / Claude for analysis
VisualAgentBlock    : goal-driven loop: capture → analyse → act → repeat
All heavy imports are lazy.
"""
import logging
import os
import base64
import time
import random
from typing import Dict, Any, List, Optional
from blocks.base import Block, BlockMetadata, BlockResult, BlockRegistry

log = logging.getLogger(__name__)


# ============================================================================
# ScreenCaptureBlock
# ============================================================================

@BlockRegistry.register
class ScreenCaptureBlock(Block):
    """Capture screenshots of the full desktop, a region, or a specific window."""

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        action = inputs.get("action", "capture_full")
        try:
            if action == "capture_full":      return self._capture_full(inputs)
            elif action == "capture_region":  return self._capture_region(inputs)
            elif action == "capture_window":  return self._capture_window(inputs)
            elif action == "capture_monitor": return self._capture_monitor(inputs)
            elif action == "list_windows":    return self._list_windows()
            elif action == "get_active_window": return self._get_active_window()
            elif action == "start_recording": return self._nyi("start_recording")
            elif action == "stop_recording":  return self._nyi("stop_recording")
            else:
                return BlockResult(success=False, data={}, error=f"Unknown action: {action}")
        except Exception as e:
            log.error(f"ScreenCaptureBlock [{action}] error: {e}")
            return BlockResult(success=False, data={}, error=str(e))

    def _save_screenshot(self, img, path: str) -> Dict[str, Any]:
        """Save mss screenshot to file and return metadata."""
        import mss.tools
        from PIL import Image
        import io
        if hasattr(img, "rgb"):
            # mss ScreenShot object
            pil = Image.frombytes("RGB", (img.width, img.height), img.rgb)
        else:
            pil = img
        pil.save(path)
        buf = io.BytesIO()
        pil.save(buf, format="PNG")
        b64 = base64.b64encode(buf.getvalue()).decode()
        return {"image_path": path, "width": pil.width, "height": pil.height,
                "format": "PNG", "base64_data": b64}

    def _capture_full(self, inputs: Dict[str, Any]) -> BlockResult:
        import mss
        path = inputs.get("output_path", "/tmp/screen_full.png")
        with mss.mss() as sct:
            shot = sct.grab(sct.monitors[0])
        data = self._save_screenshot(shot, path)
        return BlockResult(success=True, data=data)

    def _capture_region(self, inputs: Dict[str, Any]) -> BlockResult:
        import mss
        region = inputs.get("region", {"left": 0, "top": 0, "width": 800, "height": 600})
        path = inputs.get("output_path", "/tmp/screen_region.png")
        with mss.mss() as sct:
            shot = sct.grab(region)
        data = self._save_screenshot(shot, path)
        return BlockResult(success=True, data=data)

    def _capture_monitor(self, inputs: Dict[str, Any]) -> BlockResult:
        import mss
        monitor_index = inputs.get("monitor_index", 1)
        path = inputs.get("output_path", f"/tmp/screen_monitor_{monitor_index}.png")
        with mss.mss() as sct:
            monitors = sct.monitors
            if monitor_index >= len(monitors):
                return BlockResult(success=False, data={}, error=f"Monitor {monitor_index} not found ({len(monitors)-1} available)")
            shot = sct.grab(monitors[monitor_index])
        data = self._save_screenshot(shot, path)
        return BlockResult(success=True, data=data)

    def _capture_window(self, inputs: Dict[str, Any]) -> BlockResult:
        title = inputs.get("window_title", "")
        path = inputs.get("output_path", "/tmp/screen_window.png")
        try:
            import pygetwindow as gw
            wins = gw.getWindowsWithTitle(title)
            if not wins:
                return BlockResult(success=False, data={}, error=f"Window '{title}' not found")
            win = wins[0]
            region = {"left": win.left, "top": win.top, "width": win.width, "height": win.height}
            import mss
            with mss.mss() as sct:
                shot = sct.grab(region)
            data = self._save_screenshot(shot, path)
            data["window_title"] = win.title
            return BlockResult(success=True, data=data)
        except ImportError:
            return BlockResult(success=False, data={}, error="pygetwindow not installed: pip install pygetwindow")

    def _list_windows(self) -> BlockResult:
        try:
            import pygetwindow as gw
            titles = gw.getAllTitles()
            return BlockResult(success=True, data={"windows": [t for t in titles if t]})
        except ImportError:
            return BlockResult(success=False, data={}, error="pygetwindow not installed")

    def _get_active_window(self) -> BlockResult:
        try:
            import pygetwindow as gw
            win = gw.getActiveWindow()
            return BlockResult(success=True, data={"title": win.title if win else None})
        except ImportError:
            return BlockResult(success=False, data={}, error="pygetwindow not installed")

    def _nyi(self, name: str) -> BlockResult:
        return BlockResult(success=False, data={}, error=f"{name} not yet implemented — use OBS or ffmpeg for recording")

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="ScreenCaptureBlock",
            category="vision",
            description="Cross-platform screen/window/region capture using mss",
            input_ports=["action", "region", "window_title", "output_path", "monitor_index"],
            output_ports=["image_path", "base64_data", "width", "height"],
            config_schema={},
            icon="📸",
            color="#EC4899",
            port_types={"action": "text", "region": "any", "window_title": "text", "output_path": "text", "monitor_index": "any", "image_path": "text", "base64_data": "image", "width": "any", "height": "any"},
        )


# ============================================================================
# VisionAnalysisBlock
# ============================================================================

@BlockRegistry.register
class VisionAnalysisBlock(Block):
    """Send screenshots to vision-capable LLMs (GPT-4o, Claude) for analysis."""

    def _load_image_b64(self, inputs: Dict[str, Any]) -> str:
        b64 = inputs.get("base64_data", "")
        if b64:
            return b64
        path = inputs.get("image_path", "")
        if path and os.path.exists(path):
            with open(path, "rb") as f:
                return base64.b64encode(f.read()).decode()
        raise ValueError("No image_path or base64_data provided")

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        action = inputs.get("action", "describe")
        try:
            b64 = self._load_image_b64(inputs)
            return self._dispatch(action, b64, inputs)
        except Exception as e:
            log.error(f"VisionAnalysisBlock [{action}] error: {e}")
            return BlockResult(success=False, data={}, error=str(e))

    def _build_prompt(self, action: str, inputs: Dict[str, Any]) -> str:
        custom = inputs.get("prompt", "")
        if custom:
            return custom
        prompts = {
            "describe":           "Describe what you see on this screen in detail.",
            "find_element":       f"Find the UI element matching: '{inputs.get('target','')}'. Return its approximate (x,y) pixel coordinates.",
            "read_text":          "Extract ALL text visible on this screen as plain text. Preserve structure.",
            "detect_errors":      "Identify any error dialogs, warning popups, alerts, or red indicators. Return JSON list.",
            "detect_login_form":  "Identify login form fields. Return JSON: {username_selector, password_selector, submit_selector}.",
            "compare_before_after": "Compare the two images and describe what changed.",
            "extract_structured": "Extract all tables, forms, and structured data as JSON.",
            "verify_action":      f"Verify whether '{inputs.get('expected_outcome','')}' was completed successfully.",
        }
        return prompts.get(action, "Describe this screen.")

    def _call_openai(self, b64: str, prompt: str, inputs: Dict[str, Any]) -> str:
        from openai import OpenAI
        api_key = inputs.get("api_key") or self.config.get("api_key") or os.getenv("OPENAI_API_KEY")
        model = inputs.get("model", self.config.get("model", "gpt-4o"))
        client = OpenAI(api_key=api_key)
        response = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{b64}"}},
                {"type": "text", "text": prompt},
            ]}],
            max_tokens=self.config.get("max_tokens", 2048),
        )
        return response.choices[0].message.content

    def _call_anthropic(self, b64: str, prompt: str, inputs: Dict[str, Any]) -> str:
        from anthropic import Anthropic
        api_key = inputs.get("api_key") or self.config.get("api_key") or os.getenv("ANTHROPIC_API_KEY")
        model = inputs.get("model", self.config.get("model", "claude-opus-4-5-20250514"))
        client = Anthropic(api_key=api_key)
        response = client.messages.create(
            model=model,
            max_tokens=self.config.get("max_tokens", 2048),
            messages=[{"role": "user", "content": [
                {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": b64}},
                {"type": "text", "text": prompt},
            ]}],
        )
        return response.content[0].text

    def _dispatch(self, action: str, b64: str, inputs: Dict[str, Any]) -> BlockResult:
        prompt = self._build_prompt(action, inputs)
        provider = self.config.get("provider", "openai")
        if provider == "anthropic":
            analysis = self._call_anthropic(b64, prompt, inputs)
        else:
            analysis = self._call_openai(b64, prompt, inputs)
        return BlockResult(
            success=True,
            data={"analysis": analysis, "action": action, "prompt": prompt,
                  "goal_achieved": inputs.get("goal", "") in analysis.lower() if inputs.get("goal") else None},
            metadata={"provider": provider, "response_length": len(analysis)},
        )

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="VisionAnalysisBlock",
            category="vision",
            description="Send screenshots to GPT-4o or Claude for visual analysis",
            input_ports=["image_path", "base64_data", "action", "prompt"],
            output_ports=["analysis", "goal_achieved"],
            config_schema={
                "provider": {"type": "string", "default": "openai", "enum": ["openai", "anthropic"]},
                "model": {"type": "string", "default": "gpt-4o"},
                "api_key": {"type": "string", "required": False},
                "max_tokens": {"type": "integer", "default": 2048},
            },
            icon="👁️",
            color="#F97316",
            port_types={"image_path": "text", "base64_data": "image", "action": "text", "prompt": "text", "analysis": "text", "goal_achieved": "text"},
        )


# ============================================================================
# VisualAgentBlock
# ============================================================================

@BlockRegistry.register
class VisualAgentBlock(Block):
    """Goal-driven visual agent: capture → analyse → act → repeat until goal met."""

    def process(self, inputs: Dict[str, Any]) -> BlockResult:
        goal = inputs.get("goal", "")
        max_steps = inputs.get("max_steps", self.config.get("max_steps", 20))
        llm_config = inputs.get("llm_config", self.config.get("llm_config", {}))

        # Build sub-block instances
        capture = ScreenCaptureBlock(f"{self.block_id}_capture", {})
        vision = VisionAnalysisBlock(f"{self.block_id}_vision", llm_config)

        action_log = []
        completed = False
        final_screenshot = None

        try:
            import pyautogui
        except ImportError:
            return BlockResult(success=False, data={}, error="pyautogui not installed: pip install pyautogui")

        for step in range(max_steps):
            # 1. Capture current screen
            cap_result = capture.process({"action": "capture_full", "output_path": f"/tmp/visual_agent_step_{step}.png"})
            if not cap_result.success:
                break
            final_screenshot = cap_result.data["image_path"]

            # 2. Ask LLM what to do next
            vis_result = vision.process({
                "action": "describe",
                "image_path": final_screenshot,
                "goal": goal,
                "prompt": f"""Goal: {goal}

Current screen state is shown. Analyse it and return the next action as JSON:
{{"action_type": "click|type|press|scroll|done", "params": {{}}, "reasoning": "...", "goal_achieved": true/false}}

action_type options:
- click: {{"x": int, "y": int}}
- type: {{"text": "string"}}
- press: {{"key": "Enter|Tab|Escape|..."}}
- scroll: {{"x": int, "y": int, "delta_y": int}}
- done: goal is achieved
""",
            })

            if not vis_result.success:
                action_log.append({"step": step, "error": vis_result.error})
                break

            analysis = vis_result.data.get("analysis", "")
            action_log.append({"step": step, "analysis": analysis[:200]})

            # 3. Parse action from LLM JSON response
            import json, re
            json_match = re.search(r"\{(?:[^{}]|\{[^{}]*\})*\}", analysis, re.DOTALL)
            if not json_match:
                action_log[-1]["note"] = "No JSON found in response"
                time.sleep(1)
                continue

            try:
                act = json.loads(json_match.group())
            except json.JSONDecodeError:
                time.sleep(1)
                continue

            if act.get("goal_achieved") or act.get("action_type") == "done":
                completed = True
                break

            # 4. Execute action
            atype = act.get("action_type", "")
            params = act.get("params", {})

            try:
                if atype == "click":
                    pyautogui.click(params.get("x", 0), params.get("y", 0))
                elif atype == "type":
                    pyautogui.typewrite(params.get("text", ""), interval=0.05)
                elif atype == "press":
                    pyautogui.press(params.get("key", "enter"))
                elif atype == "scroll":
                    pyautogui.scroll(params.get("delta_y", -3), x=params.get("x"), y=params.get("y"))
            except Exception as exc:
                action_log[-1]["exec_error"] = str(exc)

            time.sleep(random.uniform(0.5, 1.5))

        return BlockResult(
            success=completed,
            data={
                "completed": completed,
                "steps_taken": len(action_log),
                "final_screenshot": final_screenshot,
                "action_log": action_log,
                "goal": goal,
            },
            metadata={"max_steps": max_steps},
        )

    def metadata(self) -> BlockMetadata:
        return BlockMetadata(
            name="VisualAgentBlock",
            category="vision",
            description="Goal-driven visual agent: capture → analyse → act → repeat",
            input_ports=["goal", "max_steps", "llm_config"],
            output_ports=["completed", "steps_taken", "action_log", "final_screenshot"],
            config_schema={
                "max_steps": {"type": "integer", "default": 20},
                "llm_config": {"type": "object", "default": {}},
            },
            icon="🤖",
            color="#7C3AED",
            port_types={"goal": "text", "max_steps": "any", "llm_config": "dict", "completed": "text", "steps_taken": "any", "action_log": "text", "final_screenshot": "text"},
        )
