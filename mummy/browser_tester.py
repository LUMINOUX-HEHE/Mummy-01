"""
Browser-based interactive testing using Playwright — FIX-AS-YOU-GO pattern.

Opens a VISIBLE browser so the user can watch the testing agent:
- Navigate to a page → if broken → FIX IT immediately → verify → move to next
- Click buttons, scroll, fill forms
- Capture screenshots, console errors, network failures

The browser stays OPEN while fixes are applied, so the user sees everything.
"""

import json
import time
import re
from pathlib import Path
from typing import Dict, List, Any, Optional, Callable


class BrowserTester:
    """
    Playwright-based browser tester with FIX-AS-YOU-GO pattern.
    
    Instead of testing everything then fixing, this:
    1. Opens browser (stays open)
    2. Tests page 1 → if broken → calls fix_callback → retests → moves on
    3. Tests page 2 → if broken → calls fix_callback → retests → moves on
    4. ... until all pages tested
    5. Tests interactions, APIs
    6. Closes browser
    """

    def __init__(self, project_root: Path, frontend_url: str = "http://localhost:5173",
                 backend_url: str = "http://localhost:3000", headless: bool = False,
                 slow_mo: int = 300):
        self.project_root = project_root
        self.frontend_url = (frontend_url or "http://localhost:5173").rstrip('/')
        self.backend_url = (backend_url or "http://localhost:3000").rstrip('/')
        self.headless = headless
        self.slow_mo = slow_mo
        self.screenshots_dir = project_root / ".artifacts" / "testing" / "screenshots"
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)
        
        # Playwright objects — kept alive across tests
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None
        
        # Results
        self.results: Dict[str, Any] = {
            "frontend_url": frontend_url,
            "backend_url": backend_url,
            "page_tests": [],
            "api_tests": [],
            "interaction_tests": [],
            "server_health": {},
            "console_errors": [],
            "network_failures": [],
            "screenshots": [],
            "errors": [],
            "fixes_applied": [],
            "summary": {}
        }

    # ─── Browser Lifecycle ───────────────────────────────────────────────

    def launch(self) -> bool:
        """Launch the visible browser. Returns True if successful."""
        try:
            from playwright.sync_api import sync_playwright
            self._playwright = sync_playwright().start()
        except ImportError:
            print("[BROWSER] Playwright not installed.")
            return False

        try:
            self._browser = self._playwright.chromium.launch(
                headless=self.headless,
                slow_mo=self.slow_mo,
                args=[
                    '--start-maximized',
                    '--disable-blink-features=AutomationControlled',
                    '--no-first-run',
                    '--no-default-browser-check',
                    '--disable-infobars',
                    '--window-size=1920,1080',
                ]
            )
        except Exception as e:
            print(f"[BROWSER] Chromium launch failed: {e}, trying install...")
            try:
                import subprocess
                subprocess.run(["playwright", "install", "chromium"], check=True, timeout=120)
                self._browser = self._playwright.chromium.launch(
                    headless=self.headless, slow_mo=self.slow_mo,
                    args=['--start-maximized', '--disable-blink-features=AutomationControlled']
                )
            except Exception as e2:
                print(f"[BROWSER] Cannot launch browser: {e2}")
                self._playwright.stop()
                self._playwright = None
                return False

        self._context = self._browser.new_context(
            viewport={"width": 1920, "height": 1080},
            ignore_https_errors=True,
            has_touch=False,
            java_script_enabled=True,
            # Record a HAR file for performance/network analysis
            record_har_path=str(self.screenshots_dir / "network.har") if not self.headless else None,
        )
        self._page = self._context.new_page()

        # === CRITICAL: Inject early error catcher BEFORE any page JS loads ===
        # This is equivalent to having F12 Console open before page load.
        # Catches module loading errors, syntax errors, import failures that
        # happen before React even boots (the #1 cause of white screens).
        self._page.add_init_script("""
            window.__playwright_captured_errors = [];
            window.addEventListener('error', function(e) {
                window.__playwright_captured_errors.push({
                    type: 'error',
                    message: e.message || String(e),
                    filename: e.filename || '',
                    lineno: e.lineno || 0,
                    colno: e.colno || 0,
                    stack: e.error ? (e.error.stack || '') : ''
                });
            });
            window.addEventListener('unhandledrejection', function(e) {
                window.__playwright_captured_errors.push({
                    type: 'unhandledrejection',
                    message: e.reason ? (e.reason.message || String(e.reason)) : 'Unknown rejection',
                    stack: e.reason ? (e.reason.stack || '') : ''
                });
            });
        """)

        self._setup_listeners()
        self._inject_testing_mode_ui()
        print("[BROWSER] Browser launched with F12-level error capture + testing mode overlay.")
        return True

    def _inject_testing_mode_ui(self):
        """
        Inject testing-mode UI into EVERY page via context-level init script:

        1. Light violet glowing border around the entire viewport — user instantly
           knows this browser is owned by the testing agent.
        2. Fixed top banner: "MUMMY TESTING AGENT ACTIVE — DO NOT INTERACT"
        3. Transparent pointer-events overlay — intercepts user clicks/keyboard
           and shows a warning shake animation instead of letting clicks through.
           Playwright's CDP-based click() bypasses this overlay via force mode.

        This fires before ANY page JavaScript, on every navigation.
        """
        try:
            self._context.add_init_script("""
(function() {
    'use strict';

    // ── Run as soon as <body> is available ─────────────────────────────
    function injectTestingUI() {
        if (document.getElementById('__mummy_style__')) return; // already injected

        // ── 1. VIOLET BORDER + GLOW (on <html>) ──────────────────────
        const style = document.createElement('style');
        style.id = '__mummy_style__';
        style.textContent = `
            html {
                outline: 5px solid rgba(139, 92, 246, 0.85) !important;
                outline-offset: -5px !important;
                box-shadow: 0 0 0 3px rgba(167, 139, 250, 0.35),
                            0 0 28px rgba(139, 92, 246, 0.25) !important;
            }
            @keyframes __mummy_shake__ {
                0%,100%{transform:translateX(0)}
                20%{transform:translateX(-6px)}
                40%{transform:translateX(6px)}
                60%{transform:translateX(-4px)}
                80%{transform:translateX(4px)}
            }
            #__mummy_banner__ {
                position: fixed !important;
                top: 0 !important; left: 0 !important; right: 0 !important;
                z-index: 2147483647 !important;
                background: linear-gradient(90deg,
                    rgba(91,33,182,0.96) 0%,
                    rgba(124,58,237,0.96) 40%,
                    rgba(139,92,246,0.96) 60%,
                    rgba(91,33,182,0.96) 100%) !important;
                color: #f5f3ff !important;
                font: 600 11px/1 -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif !important;
                letter-spacing: 0.1em !important;
                text-align: center !important;
                padding: 7px 16px !important;
                pointer-events: none !important;
                user-select: none !important;
                box-shadow: 0 2px 16px rgba(109,40,217,0.55) !important;
                text-transform: uppercase !important;
            }
            /* Visual-only overlay — pointer-events:none so Playwright automation
               clicks still reach the underlying elements correctly. */
            #__mummy_cursor_overlay__ {
                position: fixed !important;
                inset: 0 !important;
                z-index: 2147483644 !important;
                background: transparent !important;
                cursor: not-allowed !important;
                pointer-events: none !important;
            }
            #__mummy_warn__ {
                position: fixed !important;
                bottom: 24px !important; left: 50% !important;
                transform: translateX(-50%) translateY(80px) !important;
                z-index: 2147483647 !important;
                background: rgba(91,33,182,0.93) !important;
                color: #f5f3ff !important;
                font: 600 13px -apple-system,sans-serif !important;
                padding: 10px 22px !important;
                border-radius: 8px !important;
                box-shadow: 0 4px 20px rgba(0,0,0,0.4) !important;
                pointer-events: none !important;
                user-select: none !important;
                white-space: nowrap !important;
                transition: transform 0.25s cubic-bezier(.34,1.56,.64,1) !important;
            }
            #__mummy_warn__.visible {
                transform: translateX(-50%) translateY(0) !important;
            }
        `;
        document.head.appendChild(style);

        // ── 2. TOP BANNER (pointer-events:none — doesn't block automation) ──
        const banner = document.createElement('div');
        banner.id = '__mummy_banner__';
        banner.innerHTML = '🔮&nbsp;&nbsp;MUMMY TESTING AGENT ACTIVE&nbsp;&nbsp;—&nbsp;&nbsp;DO NOT INTERACT WITH THIS BROWSER&nbsp;&nbsp;🔮';
        document.body.insertBefore(banner, document.body.firstChild);

        // ── 3. NOT-ALLOWED CURSOR overlay (visual only, no pointer blocking) ─
        const cursorOverlay = document.createElement('div');
        cursorOverlay.id = '__mummy_cursor_overlay__';
        document.body.appendChild(cursorOverlay);

        // ── 4. SLIDE-UP WARNING TOAST ─────────────────────────────────
        const warn = document.createElement('div');
        warn.id = '__mummy_warn__';
        warn.textContent = '⛔  Testing agent is controlling this browser. Please wait.';
        document.body.appendChild(warn);

        let warnTimer = null;
        function showWarn() {
            warn.classList.add('visible');
            clearTimeout(warnTimer);
            warnTimer = setTimeout(() => warn.classList.remove('visible'), 2500);
        }

        // Block KEYBOARD input from the human (capture phase).
        // Playwright's CDP synthetic key events also fire here, but Playwright
        // does NOT use keyboard input during its page testing — it uses clicks
        // and evaluate() — so this is safe.
        window.addEventListener('keydown', function(e) {
            // Allow F-keys and browser shortcuts (user may legitimately use F12)
            if (e.key.startsWith('F') || e.ctrlKey || e.metaKey || e.altKey) return;
            showWarn();
        }, true);

        // On mouse movement over the page, switch cursor to not-allowed
        // (visually), but do NOT preventDefault — automation still works.
        document.addEventListener('mousemove', function() {
            document.documentElement.style.cursor = 'not-allowed';
        }, { passive: true });
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', injectTestingUI);
    } else {
        injectTestingUI();
    }
})();
""")
        except Exception as e:
            print(f"[BROWSER] Could not inject testing mode UI: {e}")

    def close(self):
        """Close the browser."""
        try:
            if self._browser:
                self._browser.close()
            if self._playwright:
                self._playwright.stop()
        except Exception:
            pass
        self._browser = None
        self._context = None
        self._page = None
        self._playwright = None

    @property
    def is_open(self) -> bool:
        return self._page is not None and self._browser is not None

    # ─── Health Checks ───────────────────────────────────────────────────

    def check_server_health(self, url: str, name: str) -> Dict[str, Any]:
        """Navigate to server root and check if it responds."""
        if not self.is_open:
            return {"status": "BROWSER_NOT_OPEN", "error": "Browser not launched"}

        print(f"[BROWSER] Checking {name} at {url}...")
        start = time.time()
        try:
            resp = self._page.goto(url, wait_until="domcontentloaded", timeout=15000)
            elapsed = round((time.time() - start) * 1000)
            status_code = resp.status if resp else 0
            result = {
                "status": "HEALTHY" if status_code < 400 else "ERROR",
                "status_code": status_code,
                "response_time_ms": elapsed
            }
            self.results["server_health"][name] = result
            print(f"[BROWSER] {'OK' if status_code < 400 else 'ERROR'} {name}: HTTP {status_code} ({elapsed}ms)")
            return result
        except Exception as e:
            result = {"status": "UNREACHABLE", "error": str(e)[:300]}
            self.results["server_health"][name] = result
            self.results["errors"].append(f"{name} unreachable: {str(e)[:200]}")
            print(f"[BROWSER] UNREACHABLE {name}: {str(e)[:200]}")
            return result

    # ─── Single Page Test ────────────────────────────────────────────────

    def test_page(self, route_path: str) -> Dict[str, Any]:
        """
        Navigate to a single page, scroll, screenshot, and analyze.
        Returns the result dict for this one page.
        The user watches this happen in the browser.
        """
        if not self.is_open:
            return {"route": route_path, "passed": False, "issues": ["Browser not open"]}

        url = f"{self.frontend_url}{route_path}"
        safe_name = re.sub(r'[^\w\-]', '_', route_path.strip('/') or 'root')
        screenshot_path = self.screenshots_dir / f"page_{safe_name}.png"

        result = {
            "route": route_path,
            "url": url,
            "passed": False,
            "status_code": 0,
            "content_length": 0,
            "title": "",
            "has_content": False,
            "visible_text_length": 0,
            "interactive_elements": {"buttons": 0, "links": 0, "inputs": 0, "forms": 0},
            "has_error_overlay": False,
            "has_blank_screen": False,
            "error_overlay_text": "",
            "screenshot": str(screenshot_path),
            "issues": [],
            "console_errors_on_page": [],
            "dom_summary": ""
        }

        print(f"\n[BROWSER] Navigating to: {route_path}")

        # Clear page-specific console errors
        page_console_before = len(self.results["console_errors"])

        try:
            resp = self._page.goto(url, wait_until="networkidle", timeout=20000)
            result["status_code"] = resp.status if resp else 0
            self._page.wait_for_timeout(1500)
            result["title"] = self._page.title()

            # Scroll — user sees this
            print(f"[BROWSER] Scrolling: {route_path}")
            self._smooth_scroll()

            # Screenshot
            try:
                self._page.screenshot(path=str(screenshot_path), full_page=True)
                self.results["screenshots"].append({"route": route_path, "path": str(screenshot_path)})
            except Exception:
                pass

            # Analyze DOM — deep DevTools-level error detection
            # This does what pressing F12 does: finds hidden errors, shadow DOM overlays, etc.
            dom_info = self._page.evaluate("""() => {
                const body = document.body;
                const text = body ? body.innerText : '';
                const buttons = document.querySelectorAll('button, [role="button"], input[type="submit"]');
                const links = document.querySelectorAll('a[href]');
                const inputs = document.querySelectorAll('input, textarea, select');
                const forms = document.querySelectorAll('form');
                
                // === F12-LEVEL ERROR DETECTION ===
                // 1. Standard error overlays
                const errorOverlay = document.querySelector(
                    '#webpack-dev-server-client-overlay, .error-overlay, ' +
                    '[data-reactroot] .error, vite-error-overlay, #vite-error-overlay'
                );
                
                // 2. Vite error overlay lives in SHADOW DOM — invisible without F12!
                let viteErrorText = '';
                const viteOverlay = document.querySelector('vite-error-overlay');
                if (viteOverlay && viteOverlay.shadowRoot) {
                    const shadowText = viteOverlay.shadowRoot.textContent || '';
                    viteErrorText = shadowText.substring(0, 1000);
                }
                
                // 3. React error boundary detection (catches runtime crashes)
                const reactError = document.querySelector(
                    '.error-boundary, [data-error-boundary], ' +
                    '#error-page, .error-page, [role="alert"]'
                );
                let reactErrorText = reactError ? (reactError.innerText || '').substring(0, 500) : '';
                
                // 4. Next.js / CRA error overlay (also shadow DOM)
                const nextError = document.querySelector('nextjs-portal');
                let nextErrorText = '';
                if (nextError && nextError.shadowRoot) {
                    nextErrorText = (nextError.shadowRoot.textContent || '').substring(0, 500);
                }
                
                // 5. Check for red error text anywhere in the page
                let redErrorText = '';
                const allElements = document.querySelectorAll('pre, code, .error, .Error, [class*="error"], [class*="Error"]');
                for (const el of Array.from(allElements).slice(0, 10)) {
                    const computed = window.getComputedStyle(el);
                    const elText = (el.innerText || '').trim();
                    if (elText.length > 10 && (
                        computed.color === 'rgb(255, 0, 0)' ||
                        computed.color === 'red' ||
                        el.className.toString().toLowerCase().includes('error') ||
                        elText.includes('Error:') || elText.includes('error:')
                    )) {
                        redErrorText += elText.substring(0, 300) + '\n';
                    }
                }
                
                // 6. Check for script errors in the DOM itself
                let inlineErrors = '';
                const scripts = document.querySelectorAll('script[type="text/plain"]');
                for (const s of scripts) {
                    if (s.textContent && s.textContent.includes('Error')) {
                        inlineErrors += s.textContent.substring(0, 200) + '\n';
                    }
                }
                
                // Combine all error text for diagnosis
                const allErrorText = [
                    errorOverlay ? (errorOverlay.innerText || '').substring(0, 500) : '',
                    viteErrorText,
                    reactErrorText,
                    nextErrorText,
                    redErrorText,
                    inlineErrors
                ].filter(t => t.length > 0).join('\n---\n');
                
                const headings = Array.from(document.querySelectorAll('h1, h2, h3'))
                    .slice(0, 5).map(h => h.innerText.trim()).filter(t => t.length > 0);
                
                return {
                    textLength: text.length,
                    textPreview: text.substring(0, 500),
                    buttonCount: buttons.length,
                    linkCount: links.length,
                    inputCount: inputs.length,
                    formCount: forms.length,
                    hasErrorOverlay: !!errorOverlay || !!viteOverlay || !!reactError || !!nextError,
                    hasReactError: !!reactError,
                    hasViteError: !!viteOverlay && viteErrorText.length > 0,
                    errorOverlayText: allErrorText.substring(0, 1500),
                    viteErrorText: viteErrorText,
                    redErrorText: redErrorText.substring(0, 500),
                    headings: headings,
                    rootChildCount: document.getElementById('root')?.childNodes?.length ||
                                   document.getElementById('app')?.childNodes?.length || 0,
                    htmlLength: document.documentElement.outerHTML.length
                };
            }""")

            result["content_length"] = dom_info.get("htmlLength", 0)
            result["visible_text_length"] = dom_info.get("textLength", 0)
            result["has_content"] = dom_info.get("textLength", 0) > 20
            result["interactive_elements"] = {
                "buttons": dom_info.get("buttonCount", 0),
                "links": dom_info.get("linkCount", 0),
                "inputs": dom_info.get("inputCount", 0),
                "forms": dom_info.get("formCount", 0)
            }
            result["has_error_overlay"] = dom_info.get("hasErrorOverlay", False) or dom_info.get("hasReactError", False)
            result["error_overlay_text"] = dom_info.get("errorOverlayText", "")
            result["has_blank_screen"] = dom_info.get("textLength", 0) < 10 and dom_info.get("rootChildCount", 0) <= 1

            headings = dom_info.get("headings", [])
            result["dom_summary"] = (
                f"Title: {result['title']}, "
                f"Headings: {headings[:3]}, "
                f"Text: {dom_info.get('textLength', 0)} chars, "
                f"Buttons: {dom_info.get('buttonCount', 0)}, "
                f"Links: {dom_info.get('linkCount', 0)}, "
                f"Inputs: {dom_info.get('inputCount', 0)}"
            )

            # Collect console errors that appeared on THIS page (from Playwright listener)
            page_console_after = len(self.results["console_errors"])
            if page_console_after > page_console_before:
                result["console_errors_on_page"] = [
                    e["text"] for e in self.results["console_errors"][page_console_before:]
                ]

            # === F12 DEEP SCAN: Read injected error catcher ===
            # This catches errors that fire DURING module loading / before React boots
            # — the exact errors you see when you press F12 after seeing a white screen
            try:
                captured_early = self._page.evaluate("""() => {
                    const errs = window.__playwright_captured_errors || [];
                    // Clear after reading so we don't double-count
                    window.__playwright_captured_errors = [];
                    return errs.slice(0, 15);
                }""")
                if captured_early:
                    for cerr in captured_early:
                        err_msg = cerr.get("message", "")
                        err_file = cerr.get("filename", "")
                        err_line = cerr.get("lineno", 0)
                        err_stack = cerr.get("stack", "")
                        err_type = cerr.get("type", "error")
                        
                        # Build a rich F12-style error message
                        parts = [f"[{err_type.upper()}]"]
                        if err_msg:
                            parts.append(err_msg[:300])
                        if err_file:
                            file_short = err_file.split('/')[-1] if '/' in err_file else err_file
                            parts.append(f"at {file_short}:{err_line}")
                        # Include first useful line of stack trace
                        if err_stack and "at " in err_stack:
                            stack_lines = [l.strip() for l in err_stack.split('\n') if 'at ' in l]
                            if stack_lines:
                                parts.append(f"Stack: {stack_lines[0][:150]}")
                        
                        full_msg = ' | '.join(parts)
                        
                        # Add to console errors if not already captured
                        if not any(err_msg[:50] in existing for existing in result["console_errors_on_page"]):
                            result["console_errors_on_page"].append(full_msg)
                        
                        # Also print immediately — this is the F12 output
                        print(f"[BROWSER] 🔍 F12 CAUGHT: {full_msg[:250]}")
            except Exception:
                pass  # Page may have navigated away

            # === F12-STYLE ISSUE CLASSIFICATION ===
            # Like pressing F12 in the browser: show the REAL error, not just "blank screen"
            vite_error = dom_info.get("viteErrorText", "")
            red_error = dom_info.get("redErrorText", "")
            
            if result["has_error_overlay"]:
                overlay_text = result['error_overlay_text'][:600]
                result["issues"].append(f"ERROR OVERLAY (F12 details): {overlay_text}")
                if vite_error:
                    result["issues"].append(f"VITE ERROR: {vite_error[:400]}")
            
            if result["has_blank_screen"]:
                # Don't just say "blank screen" — say WHY like F12 would
                if result["console_errors_on_page"]:
                    # The console has the answer — show ALL of them
                    top_errors = result["console_errors_on_page"][:5]
                    error_detail = '\n  → '.join(e[:250] for e in top_errors)
                    result["issues"].append(
                        f"BLANK SCREEN (WHITE PAGE) — F12 Console shows:\n  → {error_detail}"
                    )
                elif vite_error:
                    result["issues"].append(
                        f"BLANK SCREEN — Vite error overlay (F12): {vite_error[:300]}"
                    )
                elif red_error:
                    result["issues"].append(
                        f"BLANK SCREEN — Error visible in DOM (F12): {red_error[:300]}"
                    )
                else:
                    # Last resort: check if bundle even loaded
                    try:
                        bundle_check = self._page.evaluate("""() => {
                            const scripts = Array.from(document.querySelectorAll('script[src]'));
                            const root = document.getElementById('root') || document.getElementById('app');
                            return {
                                scriptCount: scripts.length,
                                scriptSrcs: scripts.map(s => s.src).slice(0, 5),
                                rootEmpty: root ? root.innerHTML.trim().length === 0 : true,
                                rootHTML: root ? root.innerHTML.substring(0, 200) : 'NO ROOT ELEMENT'
                            };
                        }""")
                        diag = (f"Scripts loaded: {bundle_check.get('scriptCount', 0)}, "
                                f"Root empty: {bundle_check.get('rootEmpty', True)}, "
                                f"Root HTML: {bundle_check.get('rootHTML', 'N/A')[:150]}")
                        result["issues"].append(
                            f"BLANK SCREEN — no JS errors captured. F12 DOM inspection: {diag}"
                        )
                    except Exception:
                        result["issues"].append(
                            "BLANK SCREEN — no visible content and no console errors detected"
                        )
            
            if result["status_code"] == 404 and not result["issues"]:
                result["issues"].append("Page returned 404")
            
            # Add red text errors as supplementary info
            if red_error and not any('red' in i.lower() or 'Error visible' in i for i in result["issues"]):
                result["issues"].append(f"DOM error text (F12): {red_error[:200]}")
            
            # Add any remaining console errors as supplementary info even if page passed visual checks
            if result["console_errors_on_page"] and not result["has_blank_screen"] and not result["has_error_overlay"]:
                top = result["console_errors_on_page"][:3]
                result["issues"].append(f"Console errors (F12): {'; '.join(e[:150] for e in top)}")

            # Pass/fail
            result["passed"] = (
                200 <= result["status_code"] < 400 and
                not result["has_blank_screen"] and
                not result["has_error_overlay"] and
                result["has_content"]
            )

            icon = "PASS" if result["passed"] else "FAIL"
            print(f"[BROWSER] [{icon}] {route_path} — HTTP {result['status_code']}, "
                  f"{result['visible_text_length']} chars, "
                  f"{result['interactive_elements']['buttons']} btns, "
                  f"{result['interactive_elements']['links']} links"
                  + (f" | ISSUES: {'; '.join(result['issues'][:2])}" if result["issues"] else ""))
            
            # Print FULL F12 diagnosis if page failed
            if not result["passed"] and result["console_errors_on_page"]:
                print(f"[BROWSER] ════════ F12 CONSOLE ({route_path}) ════════")
                for i, err in enumerate(result["console_errors_on_page"][:8], 1):
                    print(f"[BROWSER]  {i}. {err[:300]}")
                print(f"[BROWSER] ════════════════════════════════════════")

        except Exception as e:
            result["issues"].append(f"Navigation error: {str(e)[:300]}")
            print(f"[BROWSER] [FAIL] {route_path} — Error: {str(e)[:200]}")

            # CRITICAL: Even when navigation throws, the Playwright console listener
            # may have captured real errors BEFORE the throw. Grab them.
            try:
                page_console_after = len(self.results["console_errors"])
                if page_console_after > page_console_before:
                    result["console_errors_on_page"] = [
                        e_item["text"] for e_item in self.results["console_errors"][page_console_before:]
                    ]
                    print(f"[BROWSER] ════════ F12 CONSOLE ({route_path}) — captured despite nav error ════════")
                    for idx, err in enumerate(result["console_errors_on_page"][:8], 1):
                        print(f"[BROWSER]  {idx}. {err[:300]}")
                    print(f"[BROWSER] ════════════════════════════════════════")

                # Also try to grab early captured errors from the injected script
                if self._page:
                    captured_early = self._page.evaluate("""() => {
                        const errs = window.__playwright_captured_errors || [];
                        window.__playwright_captured_errors = [];
                        return errs.slice(0, 15);
                    }""")
                    if captured_early:
                        for cerr in captured_early:
                            err_msg = cerr.get("message", "")
                            if err_msg and not any(err_msg[:50] in existing for existing in result["console_errors_on_page"]):
                                result["console_errors_on_page"].append(f"[{cerr.get('type', 'error').upper()}] {err_msg[:300]}")
                                print(f"[BROWSER] 🔍 F12 CAUGHT (post-nav): {err_msg[:250]}")
            except Exception:
                pass  # Best-effort capture

        return result

    def retest_page(self, route_path: str) -> Dict[str, Any]:
        """
        Re-test a page after a fix was applied.
        Reloads the page (HMR might have already updated, but we force reload).
        """
        if not self.is_open:
            return {"route": route_path, "passed": False, "issues": ["Browser not open"]}

        print(f"[BROWSER] RE-TESTING after fix: {route_path}")

        # Force a hard reload to pick up changes
        try:
            self._page.reload(wait_until="networkidle", timeout=20000)
            self._page.wait_for_timeout(2000)
        except Exception:
            pass

        return self.test_page(route_path)

    # ─── Interaction Tests ───────────────────────────────────────────────

    def test_nav_links(self) -> List[Dict[str, Any]]:
        """Test navigation links on the current page. User watches each click."""
        if not self.is_open:
            return []

        results = []
        print("[BROWSER] Testing navigation links...")

        try:
            # Go to root
            self._page.goto(f"{self.frontend_url}/", wait_until="networkidle", timeout=15000)
            self._page.wait_for_timeout(1000)

            nav_links = self._page.evaluate("""() => {
                const links = document.querySelectorAll('nav a, header a, .sidebar a, [role="navigation"] a');
                return Array.from(links).slice(0, 15).map(a => ({
                    text: a.innerText.trim(),
                    href: a.getAttribute('href') || '',
                    visible: a.offsetParent !== null
                })).filter(l => l.text && l.visible && l.text.length < 50);
            }""")

            for link_info in nav_links[:10]:
                link_text = link_info.get("text", "")
                link_href = link_info.get("href", "")
                if not link_text or link_href.startswith("http") or link_href.startswith("mailto"):
                    continue

                r = {"type": "nav_click", "element": f"Link: '{link_text}' -> {link_href}",
                     "passed": False, "before_url": self._page.url, "after_url": "", "issues": []}

                try:
                    print(f"[BROWSER] Clicking: '{link_text}'")
                    self._page.click(f"text='{link_text}'", timeout=5000)
                    self._page.wait_for_timeout(1500)
                    r["after_url"] = self._page.url

                    has_content = self._page.evaluate("() => document.body.innerText.length > 10")
                    has_error = self._page.evaluate("""() => !!document.querySelector(
                        'vite-error-overlay, #webpack-dev-server-client-overlay, .error-overlay'
                    )""")

                    if has_error:
                        r["issues"].append("Error overlay after click")
                    elif not has_content:
                        r["issues"].append("Blank page after navigation")
                    else:
                        r["passed"] = True

                    print(f"[BROWSER]   {'PASS' if r['passed'] else 'FAIL'} -> {r['after_url']}")
                except Exception as e:
                    r["issues"].append(f"Click failed: {str(e)[:200]}")

                results.append(r)
                self.results["interaction_tests"].append(r)

        except Exception as e:
            print(f"[BROWSER] Nav link test error: {e}")

        return results

    def test_buttons(self) -> List[Dict[str, Any]]:
        """Test buttons on the current page."""
        if not self.is_open:
            return []

        results = []
        print("[BROWSER] Testing buttons...")

        try:
            self._page.goto(f"{self.frontend_url}/", wait_until="networkidle", timeout=15000)
            self._page.wait_for_timeout(1000)

            buttons = self._page.evaluate("""() => {
                const btns = document.querySelectorAll('button:not([disabled]), [role="button"]:not([disabled])');
                return Array.from(btns).slice(0, 10).map(b => ({
                    text: b.innerText.trim().substring(0, 50),
                    visible: b.offsetParent !== null
                })).filter(b => b.text && b.visible && !b.text.includes('x') && b.text.length > 0 && b.text.length < 40);
            }""")

            for btn_info in buttons[:8]:
                btn_text = btn_info.get("text", "").strip()
                if not btn_text:
                    continue

                r = {"type": "button_click", "element": f"Button: '{btn_text}'", "passed": False, "issues": []}

                try:
                    print(f"[BROWSER] Clicking button: '{btn_text}'")
                    self._page.click(f"button:has-text('{btn_text}')", timeout=5000)
                    self._page.wait_for_timeout(1000)

                    has_error = self._page.evaluate("""() => !!document.querySelector(
                        'vite-error-overlay, #webpack-dev-server-client-overlay, .error-overlay, .error-boundary'
                    )""")
                    r["passed"] = not has_error
                    if has_error:
                        r["issues"].append("Error after button click")
                    print(f"[BROWSER]   {'PASS' if r['passed'] else 'FAIL'} Button '{btn_text}'")
                except Exception as e:
                    r["issues"].append(f"Click failed: {str(e)[:200]}")

                results.append(r)
                self.results["interaction_tests"].append(r)

        except Exception as e:
            print(f"[BROWSER] Button test error: {e}")

        return results

    def test_form(self, route_path: str) -> Optional[Dict[str, Any]]:
        """Navigate to a page and fill any forms found."""
        if not self.is_open:
            return None

        url = f"{self.frontend_url}{route_path}"
        try:
            self._page.goto(url, wait_until="networkidle", timeout=15000)
            self._page.wait_for_timeout(1000)

            form_data = self._page.evaluate("""() => {
                const inputs = document.querySelectorAll('input:not([type="hidden"]), textarea, select');
                return Array.from(inputs).slice(0, 10).map(inp => ({
                    type: inp.getAttribute('type') || inp.tagName.toLowerCase(),
                    name: inp.getAttribute('name') || inp.getAttribute('id') || '',
                    placeholder: inp.getAttribute('placeholder') || '',
                    visible: inp.offsetParent !== null,
                    tag: inp.tagName.toLowerCase()
                })).filter(i => i.visible);
            }""")

            if not form_data:
                return None

            print(f"[BROWSER] Filling form on {route_path} ({len(form_data)} inputs)")
            r = {"type": "form_fill", "element": f"Form on {route_path} ({len(form_data)} inputs)",
                 "passed": False, "inputs_filled": 0, "issues": []}

            filled = 0
            for inp in form_data:
                try:
                    inp_type = inp.get("type", "text").lower()
                    inp_name = inp.get("name", "")
                    placeholder = inp.get("placeholder", "")

                    if inp.get("tag") == "select" or inp_type in ("checkbox", "radio", "file", "color"):
                        continue

                    selector = f'input[name="{inp_name}"]' if inp_name else f'input[placeholder="{placeholder}"]'
                    if inp.get("tag") == "textarea":
                        selector = f'textarea[name="{inp_name}"]' if inp_name else "textarea"

                    test_value = self._get_test_value(inp_type, inp_name, placeholder)
                    if test_value is None:
                        continue

                    self._page.fill(selector, test_value, timeout=3000)
                    filled += 1
                    self._page.wait_for_timeout(200)
                except Exception:
                    pass

            r["inputs_filled"] = filled
            r["passed"] = filled > 0

            # Try submit
            if filled > 0:
                try:
                    submit_btn = self._page.query_selector(
                        'button[type="submit"], input[type="submit"], '
                        'button:has-text("Submit"), button:has-text("Sign"), '
                        'button:has-text("Log"), button:has-text("Register")'
                    )
                    if submit_btn:
                        btn_text = submit_btn.inner_text() or "Submit"
                        print(f"[BROWSER]   Submitting: '{btn_text[:30]}'")
                        submit_btn.click()
                        self._page.wait_for_timeout(2000)
                        has_error = self._page.evaluate("""() => !!document.querySelector(
                            'vite-error-overlay, .error-overlay, .error-boundary'
                        )""")
                        if has_error:
                            r["issues"].append("Error after form submission")
                            r["passed"] = False
                except Exception as e:
                    r["issues"].append(f"Submit failed: {str(e)[:100]}")

            print(f"[BROWSER]   {'PASS' if r['passed'] else 'FAIL'} Form: filled {filled}/{len(form_data)}")
            self.results["interaction_tests"].append(r)
            return r

        except Exception as e:
            print(f"[BROWSER] Form test error on {route_path}: {e}")
            return None

    # ─── API Tests ───────────────────────────────────────────────────────

    def test_api(self, endpoint: str, method: str = "GET") -> Dict[str, Any]:
        """Test an API endpoint using browser's fetch()."""
        if not self.is_open:
            return {"endpoint": endpoint, "passed": False, "issues": ["Browser not open"]}

        url = f"{self.backend_url}{endpoint}"
        r = {"endpoint": endpoint, "method": method, "url": url,
             "passed": False, "status_code": 0, "is_json": False,
             "response_preview": "", "issues": []}

        print(f"[BROWSER] API: {method} {endpoint}")

        try:
            body_str = "body: JSON.stringify({test: true})," if method in ("POST", "PUT", "PATCH") else ""
            api_result = self._page.evaluate(f"""async () => {{
                try {{
                    const resp = await fetch('{url}', {{
                        method: '{method}',
                        headers: {{ 'Accept': 'application/json', 'Content-Type': 'application/json' }},
                        {body_str}
                    }});
                    const text = await resp.text();
                    let isJson = false;
                    try {{ JSON.parse(text); isJson = true; }} catch(e) {{}}
                    return {{ status: resp.status, ok: resp.ok, isJson, preview: text.substring(0, 500) }};
                }} catch(e) {{
                    return {{ status: 0, ok: false, error: e.message, isJson: false, preview: '' }};
                }}
            }}""")

            r["status_code"] = api_result.get("status", 0)
            r["is_json"] = api_result.get("isJson", False)
            r["response_preview"] = api_result.get("preview", "")[:500]

            if api_result.get("error"):
                r["issues"].append(f"Fetch error: {api_result['error']}")
            elif r["status_code"] in (401, 403):
                r["passed"] = True
                r["issues"].append(f"Auth required ({r['status_code']}) — expected")
            elif 200 <= r["status_code"] < 400:
                r["passed"] = True
            elif r["status_code"] == 404:
                r["issues"].append("Endpoint not found (404)")
            else:
                r["issues"].append(f"HTTP {r['status_code']} error")

            print(f"[BROWSER]   {'PASS' if r['passed'] else 'FAIL'} {method} {endpoint} -> {r['status_code']}")

        except Exception as e:
            r["issues"].append(f"Test error: {str(e)[:200]}")

        self.results["api_tests"].append(r)
        return r

    # ─── Responsive Test ─────────────────────────────────────────────────

    def test_responsive(self):
        """Test root page at different viewport sizes."""
        if not self.is_open:
            return

        viewports = [("Mobile", 375, 812), ("Tablet", 768, 1024), ("Desktop", 1440, 900)]

        try:
            self._page.goto(f"{self.frontend_url}/", wait_until="networkidle", timeout=15000)
            self._page.wait_for_timeout(800)
        except Exception:
            return

        for name, width, height in viewports:
            try:
                print(f"[BROWSER] Responsive: {name} ({width}x{height})")
                self._page.set_viewport_size({"width": width, "height": height})
                self._page.wait_for_timeout(800)

                ss_path = self.screenshots_dir / f"responsive_{name.lower()}.png"
                self._page.screenshot(path=str(ss_path))
                self.results["screenshots"].append({
                    "route": f"/ ({name})", "path": str(ss_path), "viewport": f"{width}x{height}"
                })

                overflow = self._page.evaluate("""() => ({
                    hasOverflow: document.documentElement.scrollWidth > window.innerWidth + 5,
                    docWidth: document.documentElement.scrollWidth,
                    viewWidth: window.innerWidth
                })""")

                if overflow.get("hasOverflow"):
                    print(f"[BROWSER]   OVERFLOW at {name}: {overflow['docWidth']}px > {overflow['viewWidth']}px")
                else:
                    print(f"[BROWSER]   OK at {name}")
            except Exception:
                pass

        try:
            self._page.set_viewport_size({"width": 1440, "height": 900})
        except Exception:
            pass

    # ─── Utility Methods ─────────────────────────────────────────────────

    def add_page_result(self, result: Dict[str, Any]):
        """Store a page test result."""
        self.results["page_tests"].append(result)

    def record_fix(self, route: str, issue: str, fix_description: str, succeeded: bool):
        """Record that a fix was applied for a specific issue."""
        self.results["fixes_applied"].append({
            "route": route,
            "issue": issue,
            "fix": fix_description,
            "succeeded": succeeded,
            "timestamp": time.strftime("%H:%M:%S")
        })

    def get_results(self) -> Dict[str, Any]:
        """Get all accumulated test results with summary."""
        self._build_summary()
        return self.results

    def _setup_listeners(self):
        """Attach console error and network failure listeners."""
        page = self._page
        results = self.results

        def on_console(msg):
            if msg.type in ("error", "warning"):
                results["console_errors"].append({
                    "type": msg.type, "text": msg.text[:500], "url": page.url
                })
                if msg.type == "error":
                    print(f"[BROWSER] CONSOLE ERROR: {msg.text[:200]}")

        def on_pageerror(error):
            results["console_errors"].append({
                "type": "page_error", "text": str(error)[:500], "url": page.url
            })
            print(f"[BROWSER] PAGE ERROR: {str(error)[:200]}")

        def on_request_failed(request):
            results["network_failures"].append({
                "url": request.url, "method": request.method,
                "failure": request.failure or "unknown", "resource_type": request.resource_type
            })
            if request.resource_type not in ("image", "font", "stylesheet"):
                print(f"[BROWSER] NETWORK FAIL: {request.method} {request.url[:100]}")

        page.on("console", on_console)
        page.on("pageerror", on_pageerror)
        page.on("requestfailed", on_request_failed)

    def _smooth_scroll(self):
        """Scroll page smoothly so user sees content loading."""
        try:
            self._page.evaluate("""async () => {
                if (!document.body) return;
                const delay = ms => new Promise(r => setTimeout(r, ms));
                const height = document.body.scrollHeight;
                const step = Math.max(300, Math.floor(height / 5));
                for (let y = 0; y < height; y += step) {
                    window.scrollTo({ top: y, behavior: 'smooth' });
                    await delay(300);
                }
                window.scrollTo({ top: 0, behavior: 'smooth' });
                await delay(200);
            }""")
        except Exception:
            pass

    def _get_test_value(self, input_type: str, name: str, placeholder: str) -> Optional[str]:
        """Generate test data for form inputs."""
        key = (name + placeholder).lower()
        if input_type == "email" or "email" in key:
            return "test@example.com"
        elif input_type == "password" or "password" in key:
            return "TestPassword123!"
        elif input_type == "tel" or "phone" in key:
            return "+1234567890"
        elif input_type == "url" or "url" in key or "website" in key:
            return "https://example.com"
        elif input_type == "number":
            return "25"
        elif "first" in key:
            return "John"
        elif "last" in key:
            return "Doe"
        elif "name" in key:
            return "Test User"
        elif "search" in key:
            return "test query"
        elif "title" in key:
            return "Test Title"
        elif "description" in key or "message" in key:
            return "This is automated test content."
        elif input_type in ("text", ""):
            return "test value"
        elif input_type == "date":
            return "2025-01-15"
        else:
            return None

    def _build_summary(self):
        """Build results summary."""
        pt = self.results.get("page_tests", [])
        at = self.results.get("api_tests", [])
        it = self.results.get("interaction_tests", [])
        self.results["summary"] = {
            "total_pages_tested": len(pt),
            "pages_passed": sum(1 for t in pt if t.get("passed")),
            "pages_failed": sum(1 for t in pt if not t.get("passed")),
            "total_api_tested": len(at),
            "api_passed": sum(1 for t in at if t.get("passed")),
            "api_failed": sum(1 for t in at if not t.get("passed")),
            "total_interactions_tested": len(it),
            "interactions_passed": sum(1 for t in it if t.get("passed")),
            "interactions_failed": sum(1 for t in it if not t.get("passed")),
            "console_errors": len(self.results.get("console_errors", [])),
            "network_failures": len(self.results.get("network_failures", [])),
            "screenshots_taken": len(self.results.get("screenshots", [])),
            "fixes_applied": len(self.results.get("fixes_applied", [])),
            "frontend_server": self.results["server_health"].get("frontend", {}).get("status", "UNKNOWN"),
            "backend_server": self.results["server_health"].get("backend", {}).get("status", "UNKNOWN")
        }
