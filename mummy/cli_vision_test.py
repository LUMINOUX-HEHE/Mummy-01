#!/usr/bin/env python3
"""
Vision Test CLI

Command-line interface for running vision-enabled tests on web applications.

Usage:
    python -m mummy.cli_vision_test --help
    python -m mummy.cli_vision_test test --routes / /about /contact
    python -m mummy.cli_vision_test explore --routes /dashboard
    python -m mummy.cli_vision_test a11y --routes / /login
    python -m mummy.cli_vision_test responsive --routes /
"""

import sys
import argparse
import json
from pathlib import Path
from typing import List, Optional

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent))


def discover_routes(project_root: Path) -> List[str]:
    """Auto-discover routes from the project"""
    routes = ["/"]
    
    # Check common locations for route definitions
    possible_locations = [
        project_root / "src" / "App.tsx",
        project_root / "src" / "App.jsx",
        project_root / "src" / "router.tsx",
        project_root / "src" / "router.jsx",
        project_root / "src" / "routes.tsx",
        project_root / "src" / "routes.jsx",
    ]
    
    for loc in possible_locations:
        if loc.exists():
            content = loc.read_text(encoding='utf-8', errors='ignore')
            
            # Find route paths
            import re
            route_matches = re.findall(r'path=["\']([^"\']+)["\']|path=[\'"]([^"\']+)["\']|Route\s+path=["\']([^"\']+)["\']', content)
            for match in route_matches:
                route = match[0] or match[1] or match[2]
                if route and route not in routes and not route.startswith('*'):
                    routes.append(route)
    
    # Deduplicate and return
    return list(set(routes))


def run_comprehensive_test(project_root: str, routes: List[str], 
                          frontend_url: str = "http://localhost:5173",
                          output: str = "json") -> int:
    """Run comprehensive vision-enabled tests"""
    from enhanced_browser_tester import EnhancedBrowserTester
    
    root = Path(project_root)
    tester = EnhancedBrowserTester(root, frontend_url, headless=False)
    
    print(f"\n🚀 Starting Comprehensive Vision Tests")
    print(f"   Project: {project_root}")
    print(f"   Frontend: {frontend_url}")
    print(f"   Routes: {', '.join(routes)}\n")
    
    if not tester.launch():
        print("❌ Failed to launch browser")
        return 1
    
    try:
        # Run tests on each route
        for i, route in enumerate(routes, 1):
            print(f"\n[{i}/{len(routes)}] Testing: {route}")
            result = tester.test_page_comprehensive(route)
            
            # Print quick summary
            status = "✅ PASS" if result.passed else "❌ FAIL"
            print(f"    {status} | Load: {result.load_time_ms}ms | "
                  f"A11y: {result.accessibility_score}/100 | "
                  f"Issues: {len(result.issues)}")
        
        # Generate report
        print("\n📊 Generating Report...")
        report = tester.generate_comprehensive_report()
        
        # Output results
        if output == "json":
            output_file = root / ".artifacts" / "testing" / "comprehensive_report.json"
            output_file.parent.mkdir(parents=True, exist_ok=True)
            with open(output_file, 'w') as f:
                json.dump(report, f, indent=2, default=str)
            print(f"   Report saved to: {output_file}")
        else:
            # Print summary
            summary = report.get("summary", {})
            print(f"\n{'='*50}")
            print("📊 TEST SUMMARY")
            print(f"{'='*50}")
            print(f"   Pages Tested: {summary.get('total_pages_tested', 'N/A')}")
            print(f"   Passed: {summary.get('pages_passed', 'N/A')}")
            print(f"   Failed: {summary.get('pages_failed', 'N/A')}")
            print(f"   Critical Issues: {summary.get('critical_issues', 'N/A')}")
            print(f"   Avg Accessibility: {summary.get('accessibility_score_avg', 0):.1f}/100")
            print(f"{'='*50}")
        
        return 0
        
    except Exception as e:
        print(f"❌ Error during testing: {e}")
        import traceback
        traceback.print_exc()
        return 1
    finally:
        tester.close()


def run_quick_test(project_root: str, routes: List[str],
                  frontend_url: str = "http://localhost:5173") -> int:
    """Run quick sanity tests"""
    from vision_test_agent import quick_test
    
    print(f"\n⚡ Quick Test Mode")
    print(f"   Routes: {', '.join(routes)}\n")
    
    result = quick_test(project_root, routes, frontend_url)
    
    if "error" in result:
        print(f"❌ Error: {result['error']}")
        return 1
    
    summary = result.get("summary", {})
    print(f"\n{'='*50}")
    print("⚡ QUICK TEST RESULTS")
    print(f"{'='*50}")
    print(f"   Routes Tested: {summary.get('total_routes', 'N/A')}")
    print(f"   Passed: {summary.get('passed', 'N/A')}")
    print(f"   Failed: {summary.get('failed', 'N/A')}")
    print(f"   Pass Rate: {summary.get('pass_rate', 'N/A')}")
    print(f"{'='*50}")
    
    return 0


def run_exploratory_test(project_root: str, routes: List[str],
                        frontend_url: str = "http://localhost:5173") -> int:
    """Run exploratory tests"""
    from exploratory_test_agent import run_exploratory_test
    
    print(f"\n🔍 Exploratory Test Mode")
    print(f"   Routes: {', '.join(routes)}\n")
    
    result = run_exploratory_test(project_root, routes, frontend_url)
    
    if "error" in result:
        print(f"❌ Error: {result['error']}")
        return 1
    
    coverage = result.get("coverage", {})
    print(f"\n{'='*50}")
    print("🔍 EXPLORATORY TEST RESULTS")
    print(f"{'='*50}")
    print(f"   Total Tests: {coverage.get('total_tests', 'N/A')}")
    print(f"   Passed: {coverage.get('passed', 'N/A')}")
    print(f"   Failed: {coverage.get('failed', 'N/A')}")
    print(f"   Bugs Found: {coverage.get('bugs_found', 'N/A')}")
    print(f"   Pass Rate: {coverage.get('pass_rate', 'N/A')}")
    print(f"{'='*50}")
    
    if result.get("observations"):
        print("\n💡 Observations:")
        for obs in result["observations"][:5]:
            print(f"   - {obs}")
    
    return 0


def run_accessibility_test(project_root: str, routes: List[str],
                          frontend_url: str = "http://localhost:5173") -> int:
    """Run focused accessibility tests"""
    from vision_test_agent import VisionTestAgent
    
    print(f"\n♿ Accessibility Test Mode")
    print(f"   Routes: {', '.join(routes)}\n")
    
    agent = VisionTestAgent(Path(project_root), frontend_url)
    
    if not agent.launch_browser():
        print("❌ Failed to launch browser")
        return 1
    
    try:
        result = agent.run_accessibility_tests(routes)
        
        print(f"\n{'='*50}")
        print("♿ ACCESSIBILITY TEST RESULTS")
        print(f"{'='*50}")
        print(f"   Pages Tested: {result.get('total_routes_tested', 'N/A')}")
        print(f"   Total Issues: {result.get('total_accessibility_issues', 'N/A')}")
        
        by_severity = result.get("issues_by_severity", {})
        print(f"\n   By Severity:")
        print(f"     Critical: {by_severity.get('critical', 0)}")
        print(f"     High: {by_severity.get('high', 0)}")
        print(f"     Medium: {by_severity.get('medium', 0)}")
        print(f"     Low: {by_severity.get('low', 0)}")
        print(f"{'='*50}")
        
        # Save issues
        output_file = Path(project_root) / ".artifacts" / "testing" / "a11y_issues.json"
        output_file.parent.mkdir(parents=True, exist_ok=True)
        with open(output_file, 'w') as f:
            json.dump(result, f, indent=2, default=str)
        print(f"\n   Full report saved to: {output_file}")
        
        return 0
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        return 1
    finally:
        agent.close_browser()


def run_responsive_test(project_root: str, routes: List[str],
                      frontend_url: str = "http://localhost:5173") -> int:
    """Run responsive layout tests"""
    from vision_test_agent import VisionTestAgent
    
    print(f"\n📱 Responsive Test Mode")
    print(f"   Routes: {', '.join(routes)}\n")
    
    agent = VisionTestAgent(Path(project_root), frontend_url)
    
    if not agent.launch_browser():
        print("❌ Failed to launch browser")
        return 1
    
    try:
        result = agent.run_responsive_tests(routes)
        
        print(f"\n{'='*50}")
        print("📱 RESPONSIVE TEST RESULTS")
        print(f"{'='*50}")
        print(f"   Pages Tested: {result.get('total_routes_tested', 'N/A')}")
        print(f"   Issues Found: {result.get('total_responsive_issues', 'N/A')}")
        print(f"{'='*50}")
        
        # Save report
        output_file = Path(project_root) / ".artifacts" / "testing" / "responsive_issues.json"
        output_file.parent.mkdir(parents=True, exist_ok=True)
        with open(output_file, 'w') as f:
            json.dump(result, f, indent=2, default=str)
        print(f"\n   Full report saved to: {output_file}")
        
        return 0
        
    except Exception as e:
        print(f"❌ Error: {e}")
        return 1
    finally:
        agent.close_browser()


def main():
    parser = argparse.ArgumentParser(
        description="Vision-Enabled Test Agent - CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Run comprehensive tests on common routes
  python -m mummy.cli_vision_test test --project /path/to/project

  # Test specific routes
  python -m mummy.cli_vision_test test --routes / /about /contact

  # Run quick sanity test
  python -m mummy.cli_vision_test quick --project /path/to/project

  # Run exploratory tests
  python -m mummy.cli_vision_test explore --routes /dashboard

  # Run accessibility tests
  python -m mummy.cli_vision_test a11y --routes / /login

  # Run responsive tests
  python -m mummy.cli_vision_test responsive --routes /
        """
    )
    
    parser.add_argument("--project", "-p", 
                       default=".",
                       help="Project root directory (default: current directory)")
    parser.add_argument("--frontend-url", "-f",
                       default="http://localhost:5173",
                       help="Frontend URL (default: http://localhost:5173)")
    parser.add_argument("--output", "-o",
                       choices=["json", "text"],
                       default="json",
                       help="Output format (default: json)")
    
    subparsers = parser.add_subparsers(dest="command", help="Test command")
    
    # Comprehensive test command
    test_parser = subparsers.add_parser("test", help="Run comprehensive vision tests")
    test_parser.add_argument("--routes", "-r",
                            nargs="+",
                            help="Routes to test")
    
    # Quick test command
    quick_parser = subparsers.add_parser("quick", help="Run quick sanity tests")
    quick_parser.add_argument("--routes", "-r",
                             nargs="+",
                             help="Routes to test")
    
    # Exploratory test command
    explore_parser = subparsers.add_parser("explore", help="Run exploratory tests")
    explore_parser.add_argument("--routes", "-r",
                               nargs="+",
                               help="Routes to test")
    
    # Accessibility test command
    a11y_parser = subparsers.add_parser("a11y", help="Run accessibility tests")
    a11y_parser.add_argument("--routes", "-r",
                           nargs="+",
                           help="Routes to test")
    
    # Responsive test command
    responsive_parser = subparsers.add_parser("responsive", help="Run responsive tests")
    responsive_parser.add_argument("--routes", "-r",
                                  nargs="+",
                                  help="Routes to test")
    
    args = parser.parse_args()
    
    # Default routes if none specified
    if not args.routes:
        args.routes = discover_routes(Path(args.project))
        if not args.routes:
            args.routes = ["/"]
    
    # Route command
    if args.command == "test":
        return run_comprehensive_test(
            args.project, 
            args.routes, 
            args.frontend_url,
            args.output
        )
    elif args.command == "quick":
        return run_quick_test(
            args.project,
            args.routes,
            args.frontend_url
        )
    elif args.command == "explore":
        return run_exploratory_test(
            args.project,
            args.routes,
            args.frontend_url
        )
    elif args.command == "a11y":
        return run_accessibility_test(
            args.project,
            args.routes,
            args.frontend_url
        )
    elif args.command == "responsive":
        return run_responsive_test(
            args.project,
            args.routes,
            args.frontend_url
        )
    else:
        # Default: run comprehensive test
        return run_comprehensive_test(
            args.project,
            args.routes,
            args.frontend_url,
            args.output
        )


if __name__ == "__main__":
    sys.exit(main())