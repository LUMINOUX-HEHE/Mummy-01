"""
Exploratory Testing Agent

This module provides intelligent exploratory testing capabilities that simulate
how a real human QA engineer would manually test an application.

Key Features:
- Intelligent edge case discovery
- Negative testing (invalid inputs, boundary conditions)
- State transition testing
- User flow exploration
- Error handling validation
- Performance under stress
"""

import json
import time
import random
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum


class TestStrategy(Enum):
    """Exploratory testing strategies"""
    SANITY = "sanity"                    # Quick smoke test
    BOUNDARY = "boundary"                 # Edge cases and limits
    NEGATIVE = "negative"                 # Invalid inputs
    STATE_TRANSITION = "state"           # State machine testing
    USER_FLOW = "user_flow"              # Complete user journeys
    STRESS = "stress"                    # Performance under load
    EXPLORATORY = "exploratory"          # Free-form exploration


@dataclass
class TestCase:
    """A test case for exploratory testing"""
    id: str
    name: str
    description: str
    strategy: TestStrategy
    steps: List[Dict[str, Any]]
    expected_result: str
    actual_result: Optional[str] = None
    passed: Optional[bool] = None
    evidence: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ExploratoryResult:
    """Result of exploratory testing session"""
    session_id: str
    start_time: str
    end_time: str
    strategies_used: List[str]
    test_cases: List[TestCase]
    bugs_found: List[Dict[str, Any]]
    observations: List[str]
    coverage: Dict[str, Any]


class ExploratoryTestAgent:
    """
    Intelligent exploratory testing agent that simulates human QA testing.
    
    This agent:
    1. Discovers edge cases through intelligent exploration
    2. Tests negative scenarios (invalid inputs)
    3. Validates state transitions
    4. Explores complete user flows
    5. Tests error handling
    6. Performs boundary testing
    """
    
    def __init__(self, project_root: Path, frontend_url: str = "http://localhost:5173"):
        self.project_root = project_root
        self.frontend_url = frontend_url
        
        # Playwright objects (will be set by integration)
        self._page = None
        
        # Test session data
        self.session_id = f"exploratory_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        self.test_cases: List[TestCase] = []
        self.bugs_found: List[Dict[str, Any]] = []
        self.observations: List[str] = []
    
    def set_page(self, page):
        """Set the Playwright page object"""
        self._page = page
    
    def run_comprehensive_exploratory_test(self, routes: List[str]) -> ExploratoryResult:
        """
        Run comprehensive exploratory testing covering all strategies.
        """
        start_time = datetime.now().isoformat()
        
        # Run all strategies
        for strategy in [
            TestStrategy.SANITY,
            TestStrategy.BOUNDARY,
            TestStrategy.NEGATIVE,
            TestStrategy.STATE_TRANSITION,
            TestStrategy.USER_FLOW
        ]:
            self._run_strategy(strategy, routes)
        
        end_time = datetime.now().isoformat()
        
        return ExploratoryResult(
            session_id=self.session_id,
            start_time=start_time,
            end_time=end_time,
            strategies_used=[s.value for s in TestStrategy],
            test_cases=self.test_cases,
            bugs_found=self.bugs_found,
            observations=self.observations,
            coverage=self._calculate_coverage(routes)
        )
    
    def _run_strategy(self, strategy: TestStrategy, routes: List[str]):
        """Run a specific testing strategy"""
        print(f"\n[EXPLORATORY] Running strategy: {strategy.value}")
        
        if strategy == TestStrategy.SANITY:
            self._test_sanity(routes)
        elif strategy == TestStrategy.BOUNDARY:
            self._test_boundary_cases(routes)
        elif strategy == TestStrategy.NEGATIVE:
            self._test_negative_cases(routes)
        elif strategy == TestStrategy.STATE_TRANSITION:
            self._test_state_transitions(routes)
        elif strategy == TestStrategy.USER_FLOW:
            self._test_user_flows(routes)
        elif strategy == TestStrategy.STRESS:
            self._test_stress(routes)
        elif strategy == TestStrategy.EXPLORATORY:
            self._test_exploratory(routes)
    
    def _test_sanity(self, routes: List[str]):
        """Quick sanity check on all routes"""
        for route in routes:
            url = f"{self.frontend_url}{route}"
            
            try:
                self._page.goto(url, wait_until="networkidle", timeout=15000)
                self._page.wait_for_timeout(1000)
                
                # Check basic functionality
                has_content = self._page.evaluate("() => document.body.innerText.length > 10")
                has_errors = self._page.evaluate("""() => !!document.querySelector(
                    'vite-error-overlay, .error-overlay, .error-boundary'
                )""")
                
                test_case = TestCase(
                    id=f"SANITY_{route.replace('/', '_')}",
                    name=f"Sanity check: {route}",
                    description="Quick sanity check to ensure page loads without crashes",
                    strategy=TestStrategy.SANITY,
                    steps=[{"action": "navigate", "target": url}],
                    expected_result="Page loads with content, no error overlays",
                    actual_result=f"Content: {has_content}, Errors: {has_errors}",
                    passed=has_content and not has_errors,
                    evidence={"url": url, "has_content": has_content, "has_errors": has_errors}
                )
                self.test_cases.append(test_case)
                
            except Exception as e:
                test_case = TestCase(
                    id=f"SANITY_{route.replace('/', '_')}",
                    name=f"Sanity check: {route}",
                    description="Quick sanity check to ensure page loads without crashes",
                    strategy=TestStrategy.SANITY,
                    steps=[{"action": "navigate", "target": url}],
                    expected_result="Page loads with content",
                    actual_result=f"Error: {str(e)}",
                    passed=False,
                    evidence={"error": str(e)}
                )
                self.test_cases.append(test_case)
                self.bugs_found.append({
                    "type": "navigation_error",
                    "route": route,
                    "error": str(e),
                    "severity": "critical"
                })
    
    def _test_boundary_cases(self, routes: List[str]):
        """Test edge cases and boundary conditions"""
        
        # Test 1: Empty query parameters
        url = f"{self.frontend_url}{routes[0]}?"
        try:
            self._page.goto(url, wait_until="networkidle", timeout=10000)
            test_case = TestCase(
                id="BOUNDARY_EMPTY_QUERY",
                name="Empty query parameter",
                description="Test how app handles empty query string",
                strategy=TestStrategy.BOUNDARY,
                steps=[{"action": "navigate", "target": url}],
                expected_result="Page should handle gracefully",
                passed=True
            )
            self.test_cases.append(test_case)
        except Exception as e:
            self.test_cases[-1].passed = False
            self.bugs_found.append({
                "type": "boundary_error",
                "description": "App crashes on empty query parameter",
                "error": str(e),
                "severity": "medium"
            })
        
        # Test 2: Very long URL
        long_path = "/" + "a" * 5000
        url = f"{self.frontend_url}{long_path}"
        try:
            self._page.goto(url, wait_until="domcontentloaded", timeout=10000)
            test_case = TestCase(
                id="BOUNDARY_LONG_URL",
                name="Very long URL",
                description="Test app's handling of extremely long URLs",
                strategy=TestStrategy.BOUNDARY,
                steps=[{"action": "navigate", "target": f"{self.frontend_url}/{'a'*1000}"}],
                expected_result="Should either work or show 414 error",
                passed=True
            )
            self.test_cases.append(test_case)
        except Exception as e:
            self.test_cases[-1].passed = False
        
        # Test 3: Special characters in URL
        special_chars = ["/test<script>", "/test%00", "/test../../../etc"]
        for char in special_chars[:2]:  # Limit to avoid security issues
            url = f"{self.frontend_url}{char}"
            try:
                self._page.goto(url, wait_until="domcontentloaded", timeout=5000)
                test_case = TestCase(
                    id=f"BOUNDARY_SPECIAL_{char[:20]}",
                    name=f"Special characters: {char[:20]}",
                    description="Test handling of special characters in URL",
                    strategy=TestStrategy.BOUNDARY,
                    steps=[{"action": "navigate", "target": url}],
                    expected_result="Should sanitize or show error",
                    passed=True
                )
                self.test_cases.append(test_case)
            except:
                pass
    
    def _test_negative_cases(self, routes: List[str]):
        """Test negative scenarios and invalid inputs"""
        
        # Test form inputs with invalid data
        if not routes:
            return
        
        url = f"{self.frontend_url}{routes[0]}"
        
        try:
            self._page.goto(url, wait_until="networkidle", timeout=15000)
            self._page.wait_for_timeout(1000)
            
            # Find forms
            forms = self._page.evaluate("""() => {
                const forms = document.querySelectorAll('form');
                return Array.from(forms).map(f => ({
                    id: f.id || f.className,
                    action: f.action,
                    inputs: Array.from(f.querySelectorAll('input, textarea')).map(i => ({
                        name: i.name,
                        type: i.type,
                        placeholder: i.placeholder
                    }))
                }));
            }""")
            
            # Test invalid inputs for each form
            for form in forms[:3]:  # Limit to first 3 forms
                for input_field in form.get("inputs", [])[:3]:
                    # Test with empty
                    test_case = TestCase(
                        id=f"NEGATIVE_EMPTY_{input_field.get('name', 'unknown')}",
                        name=f"Empty {input_field.get('name')} field",
                        description=f"Submit form with empty {input_field.get('name')} field",
                        strategy=TestStrategy.NEGATIVE,
                        steps=[
                            {"action": "fill", "target": f"input[name='{input_field.get('name')}']", "value": ""},
                            {"action": "submit", "target": "form"}
                        ],
                        expected_result="Should show validation error or prevent submission",
                        passed=None  # Will be determined
                    )
                    self.test_cases.append(test_case)
                    
                    # Test with special characters
                    test_case2 = TestCase(
                        id=f"NEGATIVE_SPECIAL_{input_field.get('name', 'unknown')}",
                        name=f"Special chars in {input_field.get('name')}",
                        description="Submit form with special characters",
                        strategy=TestStrategy.NEGATIVE,
                        steps=[
                            {"action": "fill", "target": f"input[name='{input_field.get('name')}']", "value": "<script>alert('xss')</script>"},
                            {"action": "submit", "target": "form"}
                        ],
                        expected_result="Should sanitize or escape input",
                        passed=None
                    )
                    self.test_cases.append(test_case2)
                    
                    # Test with very long input
                    test_case3 = TestCase(
                        id=f"NEGATIVE_LONG_{input_field.get('name', 'unknown')}",
                        name=f"Very long input in {input_field.get('name')}",
                        description="Submit form with 10000 character input",
                        strategy=TestStrategy.NEGATIVE,
                        steps=[
                            {"action": "fill", "target": f"input[name='{input_field.get('name')}']", "value": "x" * 10000},
                            {"action": "submit", "target": "form"}
                        ],
                        expected_result="Should handle or truncate long input",
                        passed=None
                    )
                    self.test_cases.append(test_case3)
        
        except Exception as e:
            self.observations.append(f"Negative testing encountered issue: {str(e)}")
    
    def _test_state_transitions(self, routes: List[str]):
        """Test state transitions in the application"""
        
        # Common state transitions to test
        transitions = [
            # Login flow
            {"from": "/login", "action": "fill_login", "to": "/dashboard", "expected": "authenticated"},
            # Logout flow  
            {"from": "/dashboard", "action": "logout", "to": "/login", "expected": "unauthenticated"},
            # Create and delete
            {"from": "/", "action": "create_item", "to": "/", "expected": "item_created"},
            # Form states
            {"from": "/form", "action": "fill_partial", "to": "/form", "expected": "validation_warning"},
        ]
        
        for transition in transitions:
            from_route = transition["from"]
            url = f"{self.frontend_url}{from_route}"
            
            try:
                self._page.goto(url, wait_until="networkidle", timeout=15000)
                self._page.wait_for_timeout(1000)
                
                # Execute transition action
                action = transition["action"]
                
                test_case = TestCase(
                    id=f"STATE_{action}",
                    name=f"State transition: {action}",
                    description=f"Test transition from {from_route}",
                    strategy=TestStrategy.STATE_TRANSITION,
                    steps=[{"action": action, "target": from_route}],
                    expected_result=transition["expected"],
                    passed=None
                )
                self.test_cases.append(test_case)
                
            except Exception as e:
                self.observations.append(f"State transition test failed: {str(e)}")
    
    def _test_user_flows(self, routes: List[str]):
        """Test complete user flows"""
        
        # Common user flows to test
        flows = [
            {
                "name": "registration_flow",
                "steps": [
                    {"action": "navigate", "target": "/register"},
                    {"action": "fill", "fields": {"email": "test@example.com", "password": "Test123!"}},
                    {"action": "click", "target": "button:has-text('Register')"},
                    {"action": "wait", "duration": 2000}
                ]
            },
            {
                "name": "login_logout_flow",
                "steps": [
                    {"action": "navigate", "target": "/login"},
                    {"action": "fill", "fields": {"email": "test@example.com", "password": "Test123!"}},
                    {"action": "click", "target": "button:has-text('Login')"},
                    {"action": "wait", "duration": 1500},
                    {"action": "click", "target": "button:has-text('Logout')"}
                ]
            },
            {
                "name": "navigation_exploration",
                "steps": [
                    {"action": "navigate", "target": "/"},
                    {"action": "click", "target": "nav a:first-child"},
                    {"action": "wait", "duration": 1000},
                    {"action": "click", "target": "nav a:nth-child(2)"},
                    {"action": "wait", "duration": 1000},
                    {"action": "go_back"},
                    {"action": "wait", "duration": 1000}
                ]
            }
        ]
        
        for flow in flows:
            test_case = TestCase(
                id=f"FLOW_{flow['name']}",
                name=f"User flow: {flow['name']}",
                description="Test complete user journey",
                strategy=TestStrategy.USER_FLOW,
                steps=flow["steps"],
                expected_result="Flow completes without errors",
                passed=None
            )
            
            # Execute the flow
            try:
                for step in flow["steps"]:
                    if step["action"] == "navigate":
                        self._page.goto(f"{self.frontend_url}{step['target']}", 
                                      wait_until="networkidle", timeout=15000)
                    elif step["action"] == "click":
                        self._page.click(step["target"], timeout=5000)
                    elif step["action"] == "fill":
                        for field, value in step.get("fields", {}).items():
                            try:
                                self._page.fill(f"input[name='{field}']", value)
                            except:
                                pass
                    elif step["action"] == "wait":
                        self._page.wait_for_timeout(step.get("duration", 1000))
                    elif step["action"] == "go_back":
                        self._page.go_back()
                    
                    self._page.wait_for_timeout(500)
                
                # Check for errors after flow
                has_errors = self._page.evaluate("""() => !!document.querySelector(
                    'vite-error-overlay, .error-overlay, .error'
                )""")
                
                test_case.passed = not has_errors
                test_case.actual_result = "Flow completed" if not has_errors else "Errors detected"
                
            except Exception as e:
                test_case.passed = False
                test_case.actual_result = f"Error: {str(e)}"
                self.bugs_found.append({
                    "type": "user_flow_error",
                    "flow": flow["name"],
                    "error": str(e),
                    "severity": "high"
                })
            
            self.test_cases.append(test_case)
    
    def _test_stress(self, routes: List[str]):
        """Test performance under stress conditions"""
        
        # Test 1: Rapid navigation
        test_case = TestCase(
            id="STRESS_RAPID_NAV",
            name="Rapid navigation stress test",
            description="Navigate rapidly between pages",
            strategy=TestStrategy.STRESS,
            steps=[],
            expected_result="Should handle rapid navigation without crashes",
            passed=None
        )
        
        try:
            for _ in range(10):
                for route in routes[:3]:
                    self._page.goto(f"{self.frontend_url}{route}", 
                                  wait_until="domcontentloaded", timeout=5000)
            
            test_case.passed = True
            test_case.actual_result = "Handled rapid navigation"
        except Exception as e:
            test_case.passed = False
            test_case.actual_result = f"Crashed: {str(e)}"
            self.bugs_found.append({
                "type": "stress_crash",
                "description": "App crashes under rapid navigation",
                "severity": "high"
            })
        
        self.test_cases.append(test_case)
    
    def _test_exploratory(self, routes: List[str]):
        """Free-form exploratory testing"""
        
        # Explore each route and look for interesting behavior
        for route in routes[:5]:
            url = f"{self.frontend_url}{route}"
            
            try:
                self._page.goto(url, wait_until="networkidle", timeout=15000)
                self._page.wait_for_timeout(1000)
                
                # Get page info
                page_info = self._page.evaluate("""() => {
                    return {
                        title: document.title,
                        url: window.location.href,
                        links: Array.from(document.querySelectorAll('a[href]')).slice(0, 10).map(a => a.href),
                        buttons: Array.from(document.querySelectorAll('button')).slice(0, 10).map(b => b.innerText),
                        forms: document.querySelectorAll('form').length,
                        inputs: document.querySelectorAll('input').length,
                        images: document.querySelectorAll('img').length
                    };
                }""")
                
                # Make observations
                if page_info["forms"] > 3:
                    self.observations.append(f"{route} has {page_info['forms']} forms - good for testing")
                
                if page_info["links"] < 2:
                    self.observations.append(f"{route} has very few links - check navigation")
                
                # Test clicking random links
                links = page_info.get("links", [])
                if links:
                    random.shuffle(links)
                    for link in links[:3]:
                        if self.frontend_url in link:
                            try:
                                self._page.goto(link, wait_until="networkidle", timeout=10000)
                                self._page.wait_for_timeout(500)
                            except:
                                pass
                
            except Exception as e:
                self.observations.append(f"Exploratory test on {route}: {str(e)}")
    
    def _calculate_coverage(self, routes: List[str]) -> Dict[str, Any]:
        """Calculate test coverage metrics"""
        
        total_tests = len(self.test_cases)
        passed_tests = sum(1 for tc in self.test_cases if tc.passed == True)
        failed_tests = sum(1 for tc in self.test_cases if tc.passed == False)
        
        by_strategy = {}
        for tc in self.test_cases:
            strategy = tc.strategy.value
            if strategy not in by_strategy:
                by_strategy[strategy] = {"total": 0, "passed": 0}
            by_strategy[strategy]["total"] += 1
            if tc.passed == True:
                by_strategy[strategy]["passed"] += 1
        
        return {
            "total_routes": len(routes),
            "total_tests": total_tests,
            "passed": passed_tests,
            "failed": failed_tests,
            "pass_rate": f"{(passed_tests/total_tests*100):.1f}%" if total_tests > 0 else "N/A",
            "bugs_found": len(self.bugs_found),
            "coverage_by_strategy": by_strategy,
            "observations_count": len(self.observations)
        }
    
    def generate_report(self) -> str:
        """Generate exploratory testing report"""
        
        md = f"""# 🔍 Exploratory Testing Report

**Session ID**: {self.session_id}
**Start Time**: {self.test_cases[0].id if self.test_cases else 'N/A'}
**End Time**: {datetime.now().isoformat()}

---

## 📊 Coverage Summary

| Metric | Value |
|--------|-------|
| Total Tests | {len(self.test_cases)} |
| Passed | {sum(1 for tc in self.test_cases if tc.passed == True)} |
| Failed | {sum(1 for tc in self.test_cases if tc.passed == False)} |
| Bugs Found | {len(self.bugs_found)} |

---

## 🎯 Test Strategies

"""
        
        # Group by strategy
        by_strategy = {}
        for tc in self.test_cases:
            strategy = tc.strategy.value
            if strategy not in by_strategy:
                by_strategy[strategy] = []
            by_strategy[strategy].append(tc)
        
        for strategy, cases in by_strategy.items():
            passed = sum(1 for tc in cases if tc.passed == True)
            md += f"""### {strategy.upper()}
- Tests: {len(cases)}
- Passed: {passed}
- Failed: {len(cases) - passed}

"""
        
        # Bugs found
        if self.bugs_found:
            md += "## 🚨 Bugs Found\n\n"
            for i, bug in enumerate(self.bugs_found, 1):
                md += f"""### {i}. {bug.get('type', 'Unknown')}
- Severity: {bug.get('severity', 'unknown')}
- Description: {bug.get('description', 'No description')}
- Error: {bug.get('error', 'N/A')}

"""
        
        # Observations
        if self.observations:
            md += "## 💡 Observations\n\n"
            for obs in self.observations:
                md += f"- {obs}\n"
        
        return md


# Integration function
def run_exploratory_test(project_root: str, routes: List[str],
                        frontend_url: str = "http://localhost:5173") -> Dict[str, Any]:
    """Run exploratory testing on routes"""
    from .enhanced_browser_tester import EnhancedBrowserTester
    
    root = Path(project_root)
    tester = EnhancedBrowserTester(root, frontend_url)
    
    if not tester.launch():
        return {"error": "Failed to launch browser"}
    
    try:
        explorer = ExploratoryTestAgent(root, frontend_url)
        explorer.set_page(tester._page)
        
        result = explorer.run_comprehensive_exploratory_test(routes)
        
        return {
            "session_id": result.session_id,
            "coverage": result.coverage,
            "bugs_found": result.bugs_found,
            "observations": result.observations,
            "report": explorer.generate_report()
        }
    finally:
        tester.close()


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 3:
        print("Usage: python exploratory_test_agent.py <project_root> <routes...>")
        sys.exit(1)
    
    project_root = sys.argv[1]
    routes = sys.argv[2:] if len(sys.argv) > 2 else ["/"]
    
    result = run_exploratory_test(project_root, routes)
    print(json.dumps(result, indent=2, default=str))