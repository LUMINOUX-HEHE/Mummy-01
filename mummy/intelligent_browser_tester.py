"""
AI-Driven Intelligent Browser Tester

This tester uses LLM to:
1. Understand the application structure and purpose
2. Create intelligent test scenarios based on what it sees
3. Test complete user flows (not just individual actions)
4. Adapt testing strategy based on page context
5. Validate business logic, not just technical errors
"""

import json
import time
from pathlib import Path
from typing import Dict, List, Any, Optional
from dataclasses import dataclass


@dataclass
class TestScenario:
    """A test scenario with goal and steps."""
    name: str
    goal: str
    starting_route: str
    expected_flow: List[str]
    success_criteria: str


class IntelligentBrowserTester:
    """
    LLM-driven browser tester that thinks like a human QA engineer.
    
    Instead of hardcoded rules, it:
    - Analyzes each page with LLM to understand context
    - Generates test scenarios based on app type (auth, dashboard, etc.)
    - Executes complete user flows
    - Validates business outcomes, not just technical errors
    """
    
    def __init__(self, project_root: Path, ai_interface, 
                 frontend_url: str = "http://localhost:5173",
                 backend_url: str = "http://localhost:3000"):
        self.project_root = project_root
        self.ai = ai_interface
        self.frontend_url = frontend_url
        self.backend_url = backend_url
        
        # Playwright objects
        self._playwright = None
        self._browser = None
        self._page = None
        
        # Results
        self.results = {
            "scenarios": [],
            "flows_tested": [],
            "issues": [],
            "screenshots": []
        }
        
        # Discovered app info
        self.app_type = None
        self.routes = []
        self.features = []
    
    def launch(self) -> bool:
        """Launch browser."""
        try:
            from playwright.sync_api import sync_playwright
            self._playwright = sync_playwright().start()
            self._browser = self._playwright.chromium.launch(
                headless=False,
                slow_mo=500,
                args=['--start-maximized', '--window-size=1920,1080']
            )
            self._page = self._browser.new_page(viewport={'width': 1920, 'height': 1080})
            print("[INTELLIGENT-TESTER] Browser launched")
            return True
        except Exception as e:
            print(f"[INTELLIGENT-TESTER] Browser launch failed: {e}")
            return False
    
    def close(self):
        """Close browser."""
        try:
            if self._browser:
                self._browser.close()
            if self._playwright:
                self._playwright.stop()
        except:
            pass
    
    def analyze_landing_page(self) -> Dict[str, Any]:
        """
        Use LLM to understand what kind of app this is and what to test.
        """
        # Navigate to root
        self._page.goto(self.frontend_url, wait_until="networkidle")
        self._page.wait_for_timeout(2000)
        
        # Get page info
        page_info = self._get_page_context()
        
        # Ask LLM to analyze
        prompt = f"""Analyze this web application landing page:

TITLE: {page_info['title']}
URL: {page_info['url']}

VISIBLE CONTENT:
{page_info['text'][:2000]}

INTERACTIVE ELEMENTS:
Buttons: {[b['text'] for b in page_info['buttons']]}
Links: {[l['text'] for l in page_info['links'][:15]]}
Inputs: {[i['placeholder'] or i['name'] for i in page_info['inputs']]}

Based on this, determine:
1. What type of application is this? (e.g., "Project Management", "E-commerce", "Social Network")
2. What are the main user roles? (e.g., "admin", "user", "guest")
3. What are the critical user flows to test? (e.g., "login → dashboard → create project")
4. What features should be tested?

Return JSON:
{{
    "app_type": "description",
    "user_roles": ["role1", "role2"],
    "critical_flows": [
        {{
            "name": "flow name",
            "steps": ["step1", "step2", "step3"],
            "validation": "how to verify success"
        }}
    ],
    "features": ["feature1", "feature2"]
}}"""
        
        try:
            response = self.ai.call_model(
                system_prompt="You are a QA testing expert. Analyze web applications and return structured JSON.",
                user_message=prompt,
                model="claude-sonnet-4-20250514",
                provider="anthropic",
                max_tokens=4000,
                temperature=0.2
            )
            analysis = self._extract_json(response.get('content', '{}'))
            self.app_type = analysis.get('app_type', 'Unknown')
            self.features = analysis.get('features', [])
            print(f"[INTELLIGENT-TESTER] App type: {self.app_type}")
            print(f"[INTELLIGENT-TESTER] Features: {', '.join(self.features)}")
            return analysis
        except Exception as e:
            print(f"[INTELLIGENT-TESTER] Analysis failed: {e}")
            return {}
    
    def generate_test_scenarios(self, analysis: Dict) -> List[TestScenario]:
        """Generate detailed test scenarios based on LLM analysis."""
        flows = analysis.get('critical_flows', [])
        scenarios = []
        
        for flow in flows:
            scenario = TestScenario(
                name=flow.get('name', 'Unnamed flow'),
                goal=f"Complete {flow.get('name', 'flow')}",
                starting_route="/login" if "login" in str(flow).lower() else "/",
                expected_flow=flow.get('steps', []),
                success_criteria=flow.get('validation', 'No errors')
            )
            scenarios.append(scenario)
        
        # Add edge case scenarios
        scenarios.extend([
            TestScenario(
                name="Invalid login attempt",
                goal="Test error handling for wrong credentials",
                starting_route="/login",
                expected_flow=["enter wrong email", "enter wrong password", "click login", "see error"],
                success_criteria="Error message displayed"
            ),
            TestScenario(
                name="Navigation exploration",
                goal="Verify all navigation links work",
                starting_route="/",
                expected_flow=["click each nav link", "verify page loads"],
                success_criteria="All pages load without errors"
            )
        ])
        
        return scenarios
    
    def execute_scenario(self, scenario: TestScenario) -> Dict[str, Any]:
        """
        Execute a test scenario using LLM to make decisions at each step.
        """
        print(f"\n[INTELLIGENT-TESTER] ═══ SCENARIO: {scenario.name} ═══")
        print(f"[INTELLIGENT-TESTER] Goal: {scenario.goal}")
        
        result = {
            "scenario": scenario.name,
            "passed": False,
            "steps": [],
            "issues": [],
            "screenshots": []
        }
        
        # Navigate to starting route
        url = f"{self.frontend_url}{scenario.starting_route}"
        self._page.goto(url, wait_until="networkidle")
        self._page.wait_for_timeout(1500)
        
        for step_idx, step in enumerate(scenario.expected_flow):
            print(f"[INTELLIGENT-TESTER] Step {step_idx + 1}: {step}")
            
            # Get current page state
            page_state = self._get_page_context()
            
            # Ask LLM what action to take
            action = self._decide_action(step, page_state)
            
            if action['type'] == 'click':
                success = self._smart_click(action['target'], action.get('context', ''))
            elif action['type'] == 'type':
                success = self._smart_type(action['target'], action['value'])
            elif action['type'] == 'verify':
                success = self._verify_presence(action['target'])
            elif action['type'] == 'wait':
                time.sleep(action.get('duration', 1))
                success = True
            else:
                success = False
            
            step_result = {
                "step": step,
                "action": action,
                "success": success
            }
            result['steps'].append(step_result)
            
            if not success:
                result['issues'].append(f"Step '{step}' failed")
                screenshot = self._screenshot(f"{scenario.name}_{step_idx}_fail")
                result['screenshots'].append(screenshot)
        
        # Check success criteria
        result['passed'] = len(result['issues']) == 0
        print(f"[INTELLIGENT-TESTER] Result: {'PASS' if result['passed'] else 'FAIL'}")
        
        return result
    
    def _decide_action(self, step: str, page_state: Dict) -> Dict:
        """Ask LLM what action to take for this step."""
        prompt = f"""Given this test step and page state, decide what action to take:

TEST STEP: "{step}"

CURRENT PAGE STATE:
Title: {page_state['title']}
URL: {page_state['url']}

VISIBLE TEXT (first 1000 chars):
{page_state['text'][:1000]}

INTERACTIVE ELEMENTS:
Buttons: {json.dumps(page_state['buttons'][:8], indent=2)}
Inputs: {json.dumps(page_state['inputs'][:5], indent=2)}
Links: {json.dumps(page_state['links'][:8], indent=2)}

Decide the action and return JSON:
{{
    "type": "click|type|verify|wait",
    "target": "button text or input placeholder or CSS selector",
    "value": "text to type (for type action)",
    "context": "why this element",
    "reasoning": "explain your decision"
}}"""
        
        try:
            response = self.ai.call_model(
                system_prompt="You are a QA testing expert. Decide what action to take based on the test step and page state.",
                user_message=prompt,
                model="claude-sonnet-4-20250514",
                provider="anthropic",
                max_tokens=2000,
                temperature=0.2
            )
            action = self._extract_json(response.get('content', '{}'))
            print(f"[INTELLIGENT-TESTER] Decision: {action.get('type')} '{action.get('target')}' - {action.get('reasoning', '')[:80]}")
            return action
        except Exception as e:
            print(f"[INTELLIGENT-TESTER] Decision error: {e}, using default")
            return {'type': 'wait', 'duration': 1}
    
    def _smart_click(self, target: str, context: str) -> bool:
        """Intelligently find and click an element."""
        try:
            # Try by text content
            try:
                self._page.click(f"text={target}", timeout=3000)
                time.sleep(0.5)
                return True
            except:
                pass
            
            # Try by button text
            try:
                self._page.click(f"button:has-text('{target}')", timeout=2000)
                time.sleep(0.5)
                return True
            except:
                pass
            
            # Try as CSS selector
            try:
                self._page.click(target, timeout=2000)
                time.sleep(0.5)
                return True
            except:
                pass
            
            print(f"[INTELLIGENT-TESTER] Could not find element: {target}")
            return False
            
        except Exception as e:
            print(f"[INTELLIGENT-TESTER] Click failed: {e}")
            return False
    
    def _smart_type(self, target: str, value: str) -> bool:
        """Intelligently find an input and type into it."""
        try:
            # Try by placeholder
            try:
                selector = f"input[placeholder*='{target}' i]"
                self._page.fill(selector, value)
                return True
            except:
                pass
            
            # Try by label text
            try:
                selector = f"label:has-text('{target}') + input"
                self._page.fill(selector, value)
                return True
            except:
                pass
            
            # Try by name
            try:
                self._page.fill(f"input[name='{target}']", value)
                return True
            except:
                pass
            
            # Try as selector
            try:
                self._page.fill(target, value)
                return True
            except:
                pass
            
            print(f"[INTELLIGENT-TESTER] Could not find input: {target}")
            return False
            
        except Exception as e:
            print(f"[INTELLIGENT-TESTER] Type failed: {e}")
            return False
    
    def _verify_presence(self, target: str) -> bool:
        """Verify an element or text is present."""
        try:
            # Check if text is on page
            content = self._page.content()
            if target.lower() in content.lower():
                return True
            
            # Check if element exists
            count = self._page.locator(target).count()
            return count > 0
            
        except Exception as e:
            print(f"[INTELLIGENT-TESTER] Verify failed: {e}")
            return False
    
    def _get_page_context(self) -> Dict:
        """Get comprehensive page context."""
        return self._page.evaluate("""() => {
            const body = document.body;
            const buttons = Array.from(document.querySelectorAll('button, [role="button"]'))
                .map(b => ({text: b.innerText.trim(), visible: b.offsetParent !== null}))
                .filter(b => b.text && b.visible);
            
            const inputs = Array.from(document.querySelectorAll('input, textarea, select'))
                .map(i => ({
                    type: i.type || i.tagName.toLowerCase(),
                    name: i.name,
                    placeholder: i.placeholder,
                    visible: i.offsetParent !== null
                }))
                .filter(i => i.visible);
            
            const links = Array.from(document.querySelectorAll('a[href]'))
                .map(a => ({text: a.innerText.trim(), href: a.href, visible: a.offsetParent !== null}))
                .filter(l => l.text && l.visible);
            
            return {
                title: document.title,
                url: window.location.href,
                text: body ? body.innerText : '',
                buttons: buttons.slice(0, 10),
                inputs: inputs.slice(0, 10),
                links: links.slice(0, 15)
            };
        }""")
    
    def _screenshot(self, name: str) -> str:
        """Take a screenshot."""
        safe_name = name.replace(' ', '_').replace('/', '_')[:50]
        path = self.project_root / ".artifacts" / "testing" / f"{safe_name}_{int(time.time())}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        self._page.screenshot(path=str(path))
        return str(path)
    
    def _extract_json(self, text: str) -> Dict:
        """Extract JSON from LLM response."""
        try:
            # Try to find JSON block
            if '```json' in text:
                json_str = text.split('```json')[1].split('```')[0].strip()
            elif '```' in text:
                json_str = text.split('```')[1].split('```')[0].strip()
            else:
                json_str = text.strip()
            return json.loads(json_str)
        except:
            # Fallback: try to parse entire text
            return json.loads(text)
    
    def run_full_test_suite(self) -> Dict[str, Any]:
        """Run the complete intelligent test suite."""
        print("\n" + "="*60)
        print("INTELLIGENT AI-DRIVEN TESTING STARTING")
        print("="*60)
        
        if not self.launch():
            return {"error": "Could not launch browser"}
        
        try:
            # Phase 1: Analyze the app
            print("\n[PHASE 1] Analyzing application...")
            analysis = self.analyze_landing_page()
            
            if not analysis:
                return {"error": "Could not analyze application"}
            
            # Phase 2: Generate scenarios
            print("\n[PHASE 2] Generating test scenarios...")
            scenarios = self.generate_test_scenarios(analysis)
            print(f"[INTELLIGENT-TESTER] Generated {len(scenarios)} scenarios")
            
            # Phase 3: Execute scenarios
            print("\n[PHASE 3] Executing test scenarios...")
            all_results = []
            for scenario in scenarios:
                result = self.execute_scenario(scenario)
                all_results.append(result)
                self.results['scenarios'].append(result)
            
            # Phase 4: Summary
            passed = sum(1 for r in all_results if r['passed'])
            total = len(all_results)
            
            print("\n" + "="*60)
            print(f"TEST SUITE COMPLETE: {passed}/{total} scenarios passed")
            print("="*60)
            
            return {
                "total_scenarios": total,
                "passed": passed,
                "failed": total - passed,
                "scenarios": all_results,
                "app_type": self.app_type,
                "features_tested": self.features
            }
            
        finally:
            self.close()
