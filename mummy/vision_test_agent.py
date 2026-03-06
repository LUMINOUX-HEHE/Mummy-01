"""
Vision-Enabled Test Agent Integration

This module integrates the enhanced browser tester with the AI agent
to provide comprehensive, vision-based testing capabilities.

Key Features:
- Seamless integration with workflow orchestrator
- AI-powered test analysis with visual context
- Automatic test generation and execution
- Comprehensive reporting
"""

import json
import time
import re
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from datetime import datetime
from dataclasses import dataclass, asdict

from .enhanced_browser_tester import EnhancedBrowserTester, PageTestResult


@dataclass
class TestContext:
    """Context for test execution"""
    project_root: Path
    frontend_url: str
    backend_url: str
    routes: List[str]
    design_spec: Optional[Dict[str, Any]] = None
    architecture_spec: Optional[Dict[str, Any]] = None
    project_requirements: Optional[Dict[str, Any]] = None
    test_type: str = "comprehensive"  # comprehensive, quick, regression


class VisionTestAgent:
    """
    Vision-enabled test agent that combines automated testing with AI analysis.
    
    This agent:
    1. Uses Playwright for real browser testing
    2. Captures visual context (screenshots, computed styles, layout)
    3. Performs accessibility, performance, and responsive testing
    4. Uses AI to analyze results and generate actionable reports
    """
    
    def __init__(self, project_root: Path, 
                 frontend_url: str = "http://localhost:5173",
                 backend_url: str = "http://localhost:3000",
                 ai_interface=None):
        self.project_root = project_root
        self.frontend_url = frontend_url
        self.backend_url = backend_url
        self.ai = ai_interface
        
        # Initialize enhanced browser tester
        self.tester = EnhancedBrowserTester(
            project_root=project_root,
            frontend_url=frontend_url,
            backend_url=backend_url,
            headless=False  # Keep visible for user to watch
        )
        
        # Results storage
        self.context: Optional[TestContext] = None
        self.test_results: List[PageTestResult] = []
        self.final_report: Optional[Dict[str, Any]] = None
    
    def launch_browser(self) -> bool:
        """Launch the browser for testing"""
        return self.tester.launch()
    
    def close_browser(self):
        """Close the browser"""
        self.tester.close()
    
    def prepare_context(self, routes: List[str],
                       design_spec: Optional[Dict] = None,
                       architecture_spec: Optional[Dict] = None,
                       project_requirements: Optional[Dict] = None) -> TestContext:
        """Prepare testing context"""
        self.context = TestContext(
            project_root=self.project_root,
            frontend_url=self.frontend_url,
            backend_url=self.backend_url,
            routes=routes,
            design_spec=design_spec,
            architecture_spec=architecture_spec,
            project_requirements=project_requirements
        )
        return self.context
    
    def run_comprehensive_tests(self, routes: List[str] = None) -> Dict[str, Any]:
        """
        Run comprehensive tests on all routes.
        
        This performs:
        1. Page load testing
        2. Visual element extraction
        3. Accessibility audit
        4. Performance metrics
        5. Responsive testing
        6. Screenshot capture
        """
        if routes is None:
            routes = self.context.routes if self.context else ["/"]
        
        if not self.tester.is_open:
            if not self.tester.launch():
                return {"error": "Failed to launch browser"}
        
        print(f"\n{'='*70}")
        print(f"VISION-ENABLED TEST AGENT - COMPREHENSIVE TESTING")
        print(f"{'='*70}")
        print(f"Testing {len(routes)} routes: {', '.join(routes)}")
        print(f"{'='*70}\n")
        
        # Run tests on each route
        for i, route in enumerate(routes, 1):
            print(f"\n[TEST {i}/{len(routes)}] Testing route: {route}")
            result = self.tester.test_page_comprehensive(route)
            self.test_results.append(result)
            
            # Brief pause between tests
            if i < len(routes):
                time.sleep(500)
        
        # Generate comprehensive report
        print(f"\n{'='*70}")
        print("GENERATING FINAL REPORT")
        print(f"{'='*70}")
        
        self.final_report = self.tester.generate_comprehensive_report()
        
        # Add AI analysis if available
        if self.ai:
            print("\n[AI] Analyzing test results...")
            self.final_report["ai_analysis"] = self._generate_ai_analysis()
        
        return self.final_report
    
    def run_quick_tests(self, routes: List[str] = None) -> Dict[str, Any]:
        """Run quick tests focusing on critical issues only"""
        if routes is None:
            routes = self.context.routes if self.context else ["/"]
        
        if not self.tester.is_open:
            if not self.tester.launch():
                return {"error": "Failed to launch browser"}
        
        print(f"\n[QUICK TEST] Testing {len(routes)} routes (critical issues only)")
        
        # Quick test - just check page load and critical errors
        for route in routes:
            result = self.tester.test_page_comprehensive(route)
            self.test_results.append(result)
        
        # Quick report
        passed = sum(1 for r in self.test_results if r.passed)
        total = len(self.test_results)
        
        return {
            "test_run_id": datetime.now().strftime("%Y%m%d_%H%M%S"),
            "summary": {
                "total_routes": total,
                "passed": passed,
                "failed": total - passed,
                "pass_rate": f"{(passed/total*100):.1f}%" if total > 0 else "N/A"
            },
            "routes_tested": routes,
            "results": [r.to_dict() for r in self.test_results]
        }
    
    def run_accessibility_tests(self, routes: List[str] = None) -> Dict[str, Any]:
        """Run focused accessibility tests"""
        if routes is None:
            routes = self.context.routes if self.context else ["/"]
        
        if not self.tester.is_open:
            if not self.tester.launch():
                return {"error": "Failed to launch browser"}
        
        print(f"\n[ACCESSIBILITY TEST] Running WCAG compliance checks")
        
        all_issues = []
        
        for route in routes:
            result = self.tester.test_page_comprehensive(route)
            self.test_results.append(result)
            
            # Collect accessibility issues
            for issue in result.accessibility_issues:
                all_issues.append({
                    "route": route,
                    "issue": asdict(issue)
                })
        
        # Generate accessibility report
        return {
            "test_run_id": datetime.now().strftime("%Y%m%d_%H%M%S"),
            "total_routes_tested": len(routes),
            "total_accessibility_issues": len(all_issues),
            "issues_by_severity": {
                "critical": len([i for i in all_issues if i["issue"]["severity"] == "critical"]),
                "high": len([i for i in all_issues if i["issue"]["severity"] == "high"]),
                "medium": len([i for i in all_issues if i["issue"]["severity"] == "medium"]),
                "low": len([i for i in all_issues if i["issue"]["severity"] == "low"])
            },
            "issues": all_issues,
            "recommendations": self._generate_a11y_recommendations(all_issues)
        }
    
    def run_responsive_tests(self, routes: List[str] = None) -> Dict[str, Any]:
        """Run responsive layout tests"""
        if routes is None:
            routes = self.context.routes if self.context else ["/"]
        
        if not self.tester.is_open:
            if not self.tester.launch():
                return {"error": "Failed to launch browser"}
        
        print(f"\n[RESPONSIVE TEST] Testing layouts across viewports")
        
        responsive_issues = []
        
        for route in routes:
            result = self.tester.test_page_comprehensive(route)
            self.test_results.append(result)
            
            # Check responsive results
            for resp_result in result.responsive_results:
                if resp_result.broken_layout:
                    responsive_issues.append({
                        "route": route,
                        "viewport": resp_result.viewport,
                        "issues": resp_result.issues,
                        "overflow_elements": resp_result.overflow_elements
                    })
        
        return {
            "test_run_id": datetime.now().strftime("%Y%M%d_%H%M%S"),
            "total_routes_tested": len(routes),
            "total_responsive_issues": len(responsive_issues),
            "issues": responsive_issues
        }
    
    def test_interaction(self, route: str, action_type: str, 
                        selector: str = None, value: str = None) -> Dict[str, Any]:
        """Test a specific user interaction"""
        if not self.tester.is_open:
            return {"error": "Browser not open"}
        
        url = f"{self.frontend_url}{route}"
        
        try:
            # Navigate to page
            self.tester._page.goto(url, wait_until="networkidle", timeout=20000)
            self.tester._page.wait_for_timeout(1000)
            
            # Perform action
            if action_type == "click":
                if selector:
                    self.tester._page.click(selector, timeout=5000)
                else:
                    return {"error": "Selector required for click action"}
            
            elif action_type == "fill":
                if selector and value:
                    self.tester._page.fill(selector, value)
                else:
                    return {"error": "Selector and value required for fill action"}
            
            elif action_type == "navigate":
                if selector:
                    self.tester._page.click(selector, timeout=5000)
                    self.tester._page.wait_for_timeout(1500)
                    return {
                        "success": True,
                        "new_url": self.tester._page.url,
                        "new_route": self.tester._page.url.replace(self.frontend_url, "")
                    }
            
            self.tester._page.wait_for_timeout(1000)
            
            # Check for errors after action
            error_data = self.tester._check_for_errors()
            
            return {
                "success": not error_data.get("has_error_overlay", False),
                "has_error": error_data.get("has_error_overlay", False),
                "console_errors": error_data.get("console_errors", [])[:3]
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    def _generate_ai_analysis(self) -> Dict[str, Any]:
        """Generate AI-powered analysis of test results"""
        if not self.ai:
            return {"error": "AI interface not available"}
        
        # Prepare summary for AI
        summary = {
            "total_pages": len(self.test_results),
            "passed_pages": sum(1 for r in self.test_results if r.passed),
            "total_issues": sum(len(r.issues) for r in self.test_results),
            "critical_issues": sum(
                len([i for i in r.issues if i.severity == "critical"])
                for r in self.test_results
            ),
            "accessibility_score_avg": sum(r.accessibility_score for r in self.test_results) / max(len(self.test_results), 1),
            "performance_summary": {
                "avg_lcp": sum(r.performance_metrics.lcp for r in self.test_results) / max(len(self.test_results), 1),
                "avg_cls": sum(r.performance_metrics.cls for r in self.test_results) / max(len(self.test_results), 1)
            }
        }
        
        # Build prompt for AI
        prompt = f"""
You are a Senior QA Engineer analyzing test results.

Test Summary:
- Pages tested: {summary['total_pages']}
- Pages passed: {summary['passed_pages']}
- Total issues: {summary['total_issues']}
- Critical issues: {summary['critical_issues']}
- Avg accessibility score: {summary['accessibility_score_avg']:.1f}/100
- Avg LCP: {summary['performance_summary']['avg_lcp']:.0f}ms
- Avg CLS: {summary['performance_summary']['avg_cls']:.3f}

Provide:
1. Overall assessment (pass/fail with explanation)
2. Top 3 most important issues to fix
3. Recommendations for next steps

Be specific and actionable.
"""
        
        try:
            response = self.ai.call_model(
                system_prompt="You are a Senior QA Engineer analyzing test results.",
                user_message=prompt,
                model="claude-sonnet-4-20250514",
                provider="anthropic",
                max_tokens=2000,
                temperature=0.3
            )
            
            return {
                "summary": summary,
                "analysis": response.get("content", "No analysis available"),
                "timestamp": datetime.now().isoformat()
            }
            
        except Exception as e:
            return {
                "summary": summary,
                "analysis_error": str(e),
                "timestamp": datetime.now().isoformat()
            }
    
    def _generate_a11y_recommendations(self, issues: List[Dict]) -> List[Dict]:
        """Generate accessibility recommendations"""
        recommendations = []
        
        # Group by issue type
        by_type = {}
        for issue in issues:
            itype = issue["issue"]["type"]
            if itype not in by_type:
                by_type[itype] = []
            by_type[itype].append(issue)
        
        # Generate recommendations for common issues
        if "missing_alt" in by_type:
            recommendations.append({
                "category": "Images",
                "issue": "Missing alt text on images",
                "count": len(by_type["missing_alt"]),
                "recommendation": "Add descriptive alt attributes to all images. For decorative images, use alt=''"
            })
        
        if "missing_label" in by_type or "missing_input_label" in by_type:
            recommendations.append({
                "category": "Forms",
                "issue": "Missing form labels",
                "count": len(by_type.get("missing_label", []) + by_type.get("missing_input_label", [])),
                "recommendation": "Add <label> elements or aria-label attributes to all form inputs"
            })
        
        if "no_h1" in by_type:
            recommendations.append({
                "category": "Structure",
                "issue": "Missing or multiple H1 headings",
                "count": len(by_type["no_h1"]),
                "recommendation": "Add exactly one H1 element per page describing the page content"
            })
        
        return recommendations
    
    def generate_markdown_report(self) -> str:
        """Generate human-readable markdown report"""
        if not self.final_report:
            return "No test results available"
        
        report = self.final_report
        summary = report.get("summary", {})
        
        md = f"""# 🔬 Vision QA Test Report

**Test Run ID**: {report.get('test_run_id', 'N/A')}
**Generated**: {datetime.now().isoformat()}

---

## 📊 Summary

| Metric | Value |
|--------|-------|
| Total Pages Tested | {summary.get('total_pages_tested', 'N/A')} |
| Pages Passed | {summary.get('pages_passed', 'N/A')} |
| Pages Failed | {summary.get('pages_failed', 'N/A')} |
| Total Issues | {summary.get('total_issues', 'N/A')} |
| Critical Issues | {summary.get('critical_issues', 'N/A')} |
| Accessibility Score | {summary.get('accessibility_score_avg', 'N/A'):.1f}/100 |

---

## 📄 Page Results

"""
        
        for page in report.get("page_results", []):
            route = page.get("route", "Unknown")
            status = "✅ PASS" if page.get("passed", False) else "❌ FAIL"
            
            md += f"""### {route} - {status}

- **Load Time**: {page.get('load_time_ms', 'N/A')}ms
- **Status Code**: {page.get('status_code', 'N/A')}
- **Accessibility**: {page.get('accessibility_score', 'N/A')}/100
- **Issues Found**: {len(page.get('issues', []))}

"""
            
            # List critical issues
            critical = [i for i in page.get("issues", []) if i.get("severity") == "critical"]
            if critical:
                md += "#### 🚨 Critical Issues\n\n"
                for issue in critical:
                    md += f"- **{issue.get('title', 'Unknown')}**: {issue.get('description', '')}\n"
                md += "\n"
            
            high = [i for i in page.get("issues", []) if i.get("severity") == "high"]
            if high:
                md += "#### 🔴 High Priority Issues\n\n"
                for issue in high:
                    md += f"- **{issue.get('title', 'Unknown')}**: {issue.get('description', '')}\n"
                    if issue.get('suggested_fix'):
                        md += f"  - Fix: {issue.get('suggested_fix')}\n"
                md += "\n"
        
        # Add recommendations
        if report.get("recommendations"):
            md += "---\n\n## 🎯 Recommendations\n\n"
            for rec in report["recommendations"]:
                md += f"""### {rec.get('priority', 'N/A')}: {rec.get('category', 'General')}

{rec.get('action', 'No action specified')}

_{rec.get('details', '')}_

"""
        
        return md
    
    def export_results(self, format: str = "json") -> str:
        """Export test results in specified format"""
        if not self.final_report:
            return "No results to export"
        
        output_dir = self.project_root / ".artifacts" / "testing" / "exports"
        output_dir.mkdir(parents=True, exist_ok=True)
        
        filename = f"test_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        if format == "json":
            filepath = output_dir / f"{filename}.json"
            with open(filepath, 'w') as f:
                json.dump(self.final_report, f, indent=2, default=str)
            return str(filepath)
        
        elif format == "markdown":
            filepath = output_dir / f"{filename}.md"
            with open(filepath, 'w') as f:
                f.write(self.generate_markdown_report())
            return str(filepath)
        
        return "Unknown format"


# Integration with workflow orchestrator
def create_test_agent(project_root: str, 
                      frontend_url: str = "http://localhost:5173",
                      backend_url: str = "http://localhost:3000",
                      ai_interface = None) -> VisionTestAgent:
    """Factory function to create a test agent"""
    return VisionTestAgent(
        project_root=Path(project_root),
        frontend_url=frontend_url,
        backend_url=backend_url,
        ai_interface=ai_interface
    )


# Quick test runner for CLI usage
def quick_test(project_root: str, 
               routes: List[str],
               frontend_url: str = "http://localhost:5173") -> Dict[str, Any]:
    """Quick test runner for CLI usage"""
    agent = VisionTestAgent(
        project_root=Path(project_root),
        frontend_url=frontend_url
    )
    
    if not agent.launch_browser():
        return {"error": "Failed to launch browser"}
    
    try:
        return agent.run_quick_tests(routes)
    finally:
        agent.close_browser()


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) < 3:
        print("Usage: python vision_test_agent.py <project_root> <routes...>")
        print("Example: python vision_test_agent.py /path/to/project / /about /contact")
        sys.exit(1)
    
    project_root = sys.argv[1]
    routes = sys.argv[2:] if len(sys.argv) > 2 else ["/"]
    
    result = quick_test(project_root, routes)
    print(json.dumps(result, indent=2))