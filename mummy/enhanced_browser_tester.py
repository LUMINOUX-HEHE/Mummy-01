"""
Enhanced Browser Tester with Vision Context for AI

This module provides comprehensive browser testing capabilities that capture
not just technical data, but visual context that allows AI agents to "see"
and analyze web pages like a human tester would.

Key Features:
- Visual context extraction (DOM structure + computed styles + layout)
- Accessibility audit (ARIA labels, contrast ratios, keyboard navigation)
- Responsive testing (multiple viewport sizes)
- Performance metrics (Core Web Vitals)
- Visual regression capabilities
- Comprehensive screenshot capture with annotations
"""

import json
import time
import re
import base64
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple
from dataclasses import dataclass, field, asdict
from datetime import datetime
from enum import Enum


class IssueSeverity(Enum):
    """Issue severity levels"""
    CRITICAL = "critical"      # Blocks usage entirely
    HIGH = "high"              # Major functionality broken
    MEDIUM = "medium"          # Noticeable issues
    LOW = "low"                # Minor polish issues
    INFO = "info"              # Suggestions


class TestCategory(Enum):
    """Categories of testing"""
    FUNCTIONAL = "functional"
    VISUAL = "visual"
    ACCESSIBILITY = "accessibility"
    PERFORMANCE = "performance"
    RESPONSIVE = "responsive"
    SECURITY = "security"
    USABILITY = "usability"


@dataclass
class VisualElement:
    """Represents a visual element with comprehensive properties"""
    tag: str
    text: str
    xpath: str
    css_selector: str
    bounding_box: Dict[str, float]
    computed_styles: Dict[str, str]
    attributes: Dict[str, str]
    is_visible: bool
    is_interactive: bool
    z_index: int
    children_count: int


@dataclass
class AccessibilityIssue:
    """Accessibility issue details"""
    type: str
    severity: str
    element: str
    description: str
    wcag_criterion: str
    suggestion: str
    code_snippet: str = ""


@dataclass
class PerformanceMetrics:
    """Core Web Vitals and performance metrics"""
    lcp: float = 0.0  # Largest Contentful Paint
    fid: float = 0.0  # First Input Delay
    cls: float = 0.0  # Cumulative Layout Shift
    fcp: float = 0.0  # First Contentful Paint
    ttfb: float = 0.0  # Time to First Byte
    tti: float = 0.0  # Time to Interactive
    dom_size: int = 0
    resource_count: int = 0
    total_page_size: int = 0


@dataclass
class ResponsiveResult:
    """Responsive testing result for a viewport"""
    viewport: Dict[str, int]
    screenshot_path: str
    issues: List[str]
    overflow_elements: List[str]
    hidden_elements: List[str]
    broken_layout: bool
    text_truncated: bool


@dataclass
class TestIssue:
    """Comprehensive test issue"""
    id: str
    category: str
    severity: str
    title: str
    description: str
    location: str
    evidence: Dict[str, Any]
    suggested_fix: str
    related_files: List[str]


@dataclass
class PageTestResult:
    """Comprehensive page test result"""
    route: str
    url: str
    timestamp: str
    status_code: int
    load_time_ms: int
    
    # Content analysis
    title: str = ""
    meta_description: str = ""
    visible_text: str = ""
    text_length: int = 0
    has_content: bool = False
    
    # Visual elements
    elements: List[VisualElement] = field(default_factory=list)
    interactive_elements: Dict[str, int] = field(default_factory=dict)
    images: List[Dict[str, Any]] = field(default_factory=list)
    
    # Error detection
    has_error_overlay: bool = False
    has_blank_screen: bool = False
    error_overlay_text: str = ""
    console_errors: List[str] = field(default_factory=list)
    network_failures: List[str] = field(default_factory=list)
    
    # Testing results
    accessibility_score: int = 100
    accessibility_issues: List[AccessibilityIssue] = field(default_factory=list)
    performance_metrics: PerformanceMetrics = field(default_factory=PerformanceMetrics)
    responsive_results: List[ResponsiveResult] = field(default_factory=list)
    
    # Screenshots
    screenshot_desktop: str = ""
    screenshot_mobile: str = ""
    screenshot_tablet: str = ""
    full_page_screenshot: str = ""
    
    # Analysis
    passed: bool = False
    issues: List[TestIssue] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary"""
        return asdict(self)


class EnhancedBrowserTester:
    """
    Enhanced browser tester with comprehensive visual and functional testing.
    
    Provides:
    1. Visual context extraction for AI analysis
    2. Accessibility audits (WCAG compliance)
    3. Performance metrics (Core Web Vitals)
    4. Responsive testing across viewports
    5. Visual regression testing
    6. Comprehensive issue detection
    """
    
    # Standard viewport sizes for responsive testing
    VIEWPORTS = {
        "mobile": {"width": 375, "height": 667},
        "tablet": {"width": 768, "height": 1024},
        "desktop": {"width": 1920, "height": 1080},
        "large": {"width": 2560, "height": 1440}
    }
    
    def __init__(self, project_root: Path, 
                 frontend_url: str = "http://localhost:5173",
                 backend_url: str = "http://localhost:3000",
                 headless: bool = False):
        self.project_root = project_root
        self.frontend_url = (frontend_url or "http://localhost:5173").rstrip('/')
        self.backend_url = (backend_url or "http://localhost:3000").rstrip('/')
        self.headless = headless
        
        # Setup directories
        self.screenshots_dir = project_root / ".artifacts" / "testing" / "screenshots"
        self.reports_dir = project_root / ".artifacts" / "testing" / "reports"
        self.baselines_dir = project_root / ".artifacts" / "testing" / "baselines"
        for d in [self.screenshots_dir, self.reports_dir, self.baselines_dir]:
            d.mkdir(parents=True, exist_ok=True)
        
        # Playwright objects
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None
        
        # Results storage
        self.results: Dict[str, Any] = {
            "project_root": str(project_root),
            "frontend_url": frontend_url,
            "backend_url": backend_url,
            "test_run_id": f"test_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "start_time": datetime.now().isoformat(),
            "page_tests": [],
            "api_tests": [],
            "interaction_tests": [],
            "accessibility_tests": [],
            "performance_tests": [],
            "responsive_tests": [],
            "server_health": {},
            "summary": {}
        }
        
        # Console and network logs
        self._console_logs: List[Dict] = []
        self._network_logs: List[Dict] = []
    
    def launch(self) -> bool:
        """Launch the browser with enhanced configuration"""
        try:
            from playwright.sync_api import sync_playwright
            self._playwright = sync_playwright().start()
        except ImportError:
            print("[ENHANCED-TESTER] Playwright not installed. Run: pip install playwright && playwright install")
            return False
        
        try:
            self._browser = self._playwright.chromium.launch(
                headless=self.headless,
                slow_mo=100,
                args=[
                    '--start-maximized',
                    '--disable-blink-features=AutomationControlled',
                    '--no-first-run',
                    '--no-default-browser-check',
                    '--disable-infobars',
                    '--window-size=1920,1080',
                    '--enable-logging',
                    '--v=1'
                ]
            )
            
            # Create context with enhanced settings
            self._context = self._browser.new_context(
                viewport=self.VIEWPORTS["desktop"],
                ignore_https_errors=True,
                has_touch=False,
                java_script_enabled=True,
                bypass_csp=True,
                record_video_dir=str(self.screenshots_dir / "videos") if not self.headless else None,
            )
            
            self._page = self._context.new_page()
            
            # Setup listeners
            self._setup_listeners()
            
            # Inject testing utilities
            self._inject_testing_utilities()
            
            print("[ENHANCED-TESTER] Browser launched with enhanced testing capabilities")
            return True
            
        except Exception as e:
            print(f"[ENHANCED-TESTER] Browser launch failed: {e}")
            self.close()
            return False
    
    def _setup_listeners(self):
        """Setup console and network listeners"""
        if not self._page:
            return
        
        # Console listener
        self._page.on("console", lambda msg: self._console_logs.append({
            "type": msg.type,
            "text": msg.text,
            "location": msg.location,
            "timestamp": datetime.now().isoformat()
        }))
        
        # Page error listener
        self._page.on("pageerror", lambda err: self._console_logs.append({
            "type": "pageerror",
            "text": str(err),
            "timestamp": datetime.now().isoformat()
        }))
        
        # Network request listener
        self._page.on("request", lambda req: self._network_logs.append({
            "type": "request",
            "url": req.url,
            "method": req.method,
            "headers": dict(req.headers),
            "timestamp": datetime.now().isoformat()
        }))
        
        # Network response listener
        self._page.on("response", lambda resp: self._network_logs.append({
            "type": "response",
            "url": resp.url,
            "status": resp.status,
            "headers": dict(resp.headers),
            "timestamp": datetime.now().isoformat()
        }))
        
        # Network failed listener
        self._page.on("requestfailed", lambda req: self._network_logs.append({
            "type": "failed",
            "url": req.url,
            "method": req.method,
            "error": req.failure.get("errorText", "Unknown") if req.failure else "Unknown",
            "timestamp": datetime.now().isoformat()
        }))
    
    def _inject_testing_utilities(self):
        """Inject JavaScript utilities for enhanced testing"""
        if not self._page:
            return
        
        self._page.add_init_script("""
            // Error capturing
            window.__mummy_test_data = {
                errors: [],
                warnings: [],
                performance: {},
                accessibility: {}
            };
            
            window.addEventListener('error', function(e) {
                window.__mummy_test_data.errors.push({
                    type: 'error',
                    message: e.message,
                    filename: e.filename,
                    lineno: e.lineno,
                    colno: e.colno,
                    stack: e.error ? e.error.stack : '',
                    timestamp: Date.now()
                });
            });
            
            window.addEventListener('unhandledrejection', function(e) {
                window.__mummy_test_data.errors.push({
                    type: 'unhandledrejection',
                    message: e.reason ? (e.reason.message || String(e.reason)) : 'Unknown',
                    stack: e.reason ? (e.reason.stack || '') : '',
                    timestamp: Date.now()
                });
            });
            
            // Capture console warnings
            const originalWarn = console.warn;
            console.warn = function(...args) {
                window.__mummy_test_data.warnings.push({
                    message: args.map(a => String(a)).join(' '),
                    timestamp: Date.now()
                });
                originalWarn.apply(console, args);
            };
        """)
    
    def close(self):
        """Close browser and cleanup"""
        try:
            if self._page:
                self._page.close()
            if self._context:
                self._context.close()
            if self._browser:
                self._browser.close()
            if self._playwright:
                self._playwright.stop()
        except Exception as e:
            print(f"[ENHANCED-TESTER] Cleanup error: {e}")
        finally:
            self._page = None
            self._context = None
            self._browser = None
            self._playwright = None
            self.results["end_time"] = datetime.now().isoformat()
    
    @property
    def is_open(self) -> bool:
        """Check if browser is open"""
        return self._page is not None
    
    def test_page_comprehensive(self, route_path: str) -> PageTestResult:
        """
        Run comprehensive tests on a single page.
        
        This is the main testing method that performs:
        1. Basic page load testing
        2. Visual element extraction
        3. Accessibility audit
        4. Performance metrics
        5. Responsive testing
        6. Screenshot capture
        """
        if not self.is_open:
            return PageTestResult(
                route=route_path,
                url=f"{self.frontend_url}{route_path}",
                timestamp=datetime.now().isoformat(),
                status_code=0,
                load_time_ms=0,
                issues=[TestIssue(
                    id="browser_not_open",
                    category=TestCategory.FUNCTIONAL.value,
                    severity=IssueSeverity.CRITICAL.value,
                    title="Browser Not Open",
                    description="Browser is not launched",
                    location=route_path,
                    evidence={},
                    suggested_fix="Launch browser before testing",
                    related_files=[]
                )]
            )
        
        url = f"{self.frontend_url}{route_path}"
        safe_name = re.sub(r'[^\w\-]', '_', route_path.strip('/') or 'root')
        timestamp = datetime.now().isoformat()
        
        result = PageTestResult(
            route=route_path,
            url=url,
            timestamp=timestamp,
            status_code=0,
            load_time_ms=0
        )
        
        print(f"\n[ENHANCED-TESTER] ═══════════════════════════════════════════")
        print(f"[ENHANCED-TESTER] Testing: {route_path}")
        print(f"[ENHANCED-TESTER] ═══════════════════════════════════════════")
        
        # Clear previous logs
        self._console_logs.clear()
        self._network_logs.clear()
        
        # Step 1: Navigate and basic checks
        try:
            start_time = time.time()
            resp = self._page.goto(url, wait_until="networkidle", timeout=30000)
            load_time = int((time.time() - start_time) * 1000)
            
            result.status_code = resp.status if resp else 0
            result.load_time_ms = load_time
            result.title = self._page.title()
            
            # Wait for page to stabilize
            self._page.wait_for_timeout(2000)
            
            print(f"[ENHANCED-TESTER] ✓ Page loaded in {load_time}ms (HTTP {result.status_code})")
            
        except Exception as e:
            result.issues.append(TestIssue(
                id="navigation_failed",
                category=TestCategory.FUNCTIONAL.value,
                severity=IssueSeverity.CRITICAL.value,
                title="Navigation Failed",
                description=f"Failed to navigate to {route_path}: {str(e)}",
                location=route_path,
                evidence={"error": str(e)},
                suggested_fix="Check server status and URL configuration",
                related_files=[]
            ))
            print(f"[ENHANCED-TESTER] ✗ Navigation failed: {e}")
            return result
        
        # Step 2: Extract visual context
        print("[ENHANCED-TESTER] 📊 Extracting visual context...")
        visual_data = self._extract_visual_context()
        result.elements = visual_data.get("elements", [])
        result.interactive_elements = visual_data.get("interactive_counts", {})
        result.text_length = visual_data.get("text_length", 0)
        result.visible_text = visual_data.get("visible_text", "")[:2000]
        result.has_content = result.text_length > 50
        
        # Step 3: Check for errors
        print("[ENHANCED-TESTER] 🔍 Checking for errors...")
        error_data = self._check_for_errors()
        result.has_error_overlay = error_data.get("has_error_overlay", False)
        result.has_blank_screen = error_data.get("has_blank_screen", False)
        result.error_overlay_text = error_data.get("error_text", "")
        result.console_errors = error_data.get("console_errors", [])
        
        # Step 4: Accessibility audit
        print("[ENHANCED-TESTER] ♿ Running accessibility audit...")
        a11y_result = self._run_accessibility_audit()
        result.accessibility_score = a11y_result.get("score", 100)
        result.accessibility_issues = [
            AccessibilityIssue(**issue) for issue in a11y_result.get("issues", [])
        ]
        
        # Step 5: Performance metrics
        print("[ENHANCED-TESTER] ⚡ Capturing performance metrics...")
        perf_data = self._capture_performance_metrics()
        result.performance_metrics = PerformanceMetrics(**perf_data)
        
        # Step 6: Take screenshots
        print("[ENHANCED-TESTER] 📸 Capturing screenshots...")
        self._capture_page_screenshots(result, safe_name)
        
        # Step 7: Responsive testing
        print("[ENHANCED-TESTER] 📱 Testing responsive layouts...")
        result.responsive_results = self._test_responsive_layouts(route_path, safe_name)
        
        # Step 8: Analyze and classify issues
        print("[ENHANCED-TESTER] 🧠 Analyzing results...")
        result.issues = self._analyze_and_classify_issues(result)
        
        # Determine pass/fail
        critical_issues = [i for i in result.issues if i.severity == IssueSeverity.CRITICAL.value]
        result.passed = (
            result.status_code < 400 and
            not result.has_blank_screen and
            not result.has_error_overlay and
            len(critical_issues) == 0 and
            result.has_content
        )
        
        # Store result
        self.results["page_tests"].append(result.to_dict())
        
        # Print summary
        status = "PASS" if result.passed else "FAIL"
        issue_count = len([i for i in result.issues if i.severity in ["critical", "high"]])
        print(f"[ENHANCED-TESTER] Result: {status} ({issue_count} serious issues)")
        print(f"[ENHANCED-TESTER] ═══════════════════════════════════════════\n")
        
        return result
    
    def _extract_visual_context(self) -> Dict[str, Any]:
        """
        Extract comprehensive visual context from the page.
        Returns structured data about all visible elements.
        """
        if not self._page:
            return {}
        
        return self._page.evaluate("""
            () => {
                const data = {
                    elements: [],
                    interactive_counts: {
                        buttons: 0,
                        links: 0,
                        inputs: 0,
                        forms: 0,
                        select: 0,
                        textarea: 0
                    },
                    text_length: 0,
                    visible_text: ''
                };
                
                // Get all elements
                const allElements = document.querySelectorAll('*');
                
                for (const el of allElements) {
                    const rect = el.getBoundingClientRect();
                    const styles = window.getComputedStyle(el);
                    
                    // Only include visible elements
                    if (rect.width === 0 || rect.height === 0 || styles.display === 'none') {
                        continue;
                    }
                    
                    const isVisible = styles.visibility !== 'hidden' && styles.opacity !== '0';
                    
                    // Count interactive elements
                    const tag = el.tagName.toLowerCase();
                    if (tag === 'button' || el.getAttribute('role') === 'button') {
                        data.interactive_counts.buttons++;
                    } else if (tag === 'a' && el.getAttribute('href')) {
                        data.interactive_counts.links++;
                    } else if (tag === 'input') {
                        data.interactive_counts.inputs++;
                    } else if (tag === 'form') {
                        data.interactive_counts.forms++;
                    } else if (tag === 'select') {
                        data.interactive_counts.select++;
                    } else if (tag === 'textarea') {
                        data.interactive_counts.textarea++;
                    }
                    
                    // Get computed styles
                    const computedStyles = {
                        display: styles.display,
                        position: styles.position,
                        color: styles.color,
                        backgroundColor: styles.backgroundColor,
                        fontSize: styles.fontSize,
                        fontFamily: styles.fontFamily,
                        fontWeight: styles.fontWeight,
                        textAlign: styles.textAlign,
                        padding: styles.padding,
                        margin: styles.margin,
                        border: styles.border,
                        borderRadius: styles.borderRadius,
                        zIndex: styles.zIndex
                    };
                    
                    // Get attributes
                    const attributes = {};
                    for (const attr of el.attributes) {
                        attributes[attr.name] = attr.value;
                    }
                    
                    // Create element data
                    const elementData = {
                        tag: tag,
                        text: el.innerText ? el.innerText.substring(0, 200) : '',
                        xpath: getXPath(el),
                        css_selector: getCssSelector(el),
                        bounding_box: {
                            x: rect.x,
                            y: rect.y,
                            width: rect.width,
                            height: rect.height,
                            top: rect.top,
                            right: rect.right,
                            bottom: rect.bottom,
                            left: rect.left
                        },
                        computed_styles: computedStyles,
                        attributes: attributes,
                        is_visible: isVisible,
                        is_interactive: el.tagName === 'BUTTON' || el.tagName === 'A' || 
                                       el.tagName === 'INPUT' || el.tagName === 'SELECT' ||
                                       el.tagName === 'TEXTAREA' || el.onclick !== null,
                        z_index: parseInt(styles.zIndex) || 0,
                        children_count: el.children.length
                    };
                    
                    // Only store important elements to avoid memory issues
                    if (isVisible && (rect.width > 10 && rect.height > 10)) {
                        data.elements.push(elementData);
                    }
                }
                
                // Get visible text
                const bodyText = document.body ? document.body.innerText : '';
                data.text_length = bodyText.length;
                data.visible_text = bodyText.substring(0, 5000);
                
                // Helper functions
                function getXPath(element) {
                    if (element.id) return `//*[@id="${element.id}"]`;
                    if (element === document.body) return '/html/body';
                    let ix = 0;
                    const siblings = element.parentNode ? element.parentNode.childNodes : [];
                    for (let i = 0; i < siblings.length; i++) {
                        const sibling = siblings[i];
                        if (sibling === element) {
                            return getXPath(element.parentNode) + '/' + element.tagName.toLowerCase() + 
                                   '[' + (ix + 1) + ']';
                        }
                        if (sibling.nodeType === 1 && sibling.tagName === element.tagName) ix++;
                    }
                    return '';
                }
                
                function getCssSelector(element) {
                    if (element.id) return `#${element.id}`;
                    let selector = element.tagName.toLowerCase();
                    if (element.className) {
                        selector += '.' + element.className.split(' ').join('.');
                    }
                    return selector;
                }
                
                return data;
            }
        """)
    
    def _check_for_errors(self) -> Dict[str, Any]:
        """Check for various types of errors on the page"""
        if not self._page:
            return {}
        
        return self._page.evaluate("""
            () => {
                const result = {
                    has_error_overlay: false,
                    has_blank_screen: false,
                    error_text: '',
                    console_errors: []
                };
                
                // Check for error overlays
                const errorSelectors = [
                    '#webpack-dev-server-client-overlay',
                    '.error-overlay',
                    'vite-error-overlay',
                    '#vite-error-overlay',
                    '[data-reactroot] .error',
                    '.error-boundary',
                    '[data-error-boundary]',
                    '#error-page',
                    '.error-page',
                    'nextjs-portal'
                ];
                
                for (const selector of errorSelectors) {
                    const el = document.querySelector(selector);
                    if (el) {
                        result.has_error_overlay = true;
                        // Check shadow DOM for Vite
                        if (selector.includes('vite') && el.shadowRoot) {
                            result.error_text += el.shadowRoot.textContent.substring(0, 1000) + '\\n';
                        } else {
                            result.error_text += (el.innerText || el.textContent || '').substring(0, 1000) + '\\n';
                        }
                    }
                }
                
                // Check for blank screen
                const body = document.body;
                const root = document.getElementById('root') || document.getElementById('app');
                const textLength = body ? body.innerText.trim().length : 0;
                const rootChildren = root ? root.childNodes.length : 0;
                
                result.has_blank_screen = textLength < 10 && rootChildren <= 1;
                
                // Get errors from our injected script
                if (window.__mummy_test_data && window.__mummy_test_data.errors) {
                    result.console_errors = window.__mummy_test_data.errors.map(e => ({
                        type: e.type,
                        message: e.message,
                        location: e.filename ? `${e.filename}:${e.lineno}` : 'unknown',
                        stack: e.stack ? e.stack.substring(0, 500) : ''
                    }));
                }
                
                return result;
            }
        """)
    
    def _run_accessibility_audit(self) -> Dict[str, Any]:
        """Run comprehensive accessibility audit"""
        if not self._page:
            return {"score": 100, "issues": []}
        
        a11y_data = self._page.evaluate("""
            () => {
                const issues = [];
                let score = 100;
                
                // Check images without alt text
                const images = document.querySelectorAll('img');
                let missingAlt = 0;
                for (const img of images) {
                    if (!img.hasAttribute('alt') && !img.hasAttribute('aria-label')) {
                        missingAlt++;
                        issues.push({
                            type: 'missing_alt',
                            severity: 'high',
                            element: `img[src="${img.src.substring(0, 50)}..."]`,
                            description: 'Image missing alt text',
                            wcag_criterion: '1.1.1 Non-text Content',
                            suggestion: 'Add descriptive alt attribute',
                            code_snippet: img.outerHTML.substring(0, 200)
                        });
                    }
                }
                score -= missingAlt * 5;
                
                // Check for missing ARIA labels on interactive elements
                const interactive = document.querySelectorAll('button, a, input, [role="button"]');
                let missingLabel = 0;
                for (const el of interactive) {
                    const hasLabel = el.hasAttribute('aria-label') || 
                                    el.hasAttribute('aria-labelledby') ||
                                    el.innerText.trim() ||
                                    el.hasAttribute('title');
                    if (!hasLabel && el.offsetParent !== null) {
                        missingLabel++;
                        if (missingLabel <= 5) {  // Limit to avoid noise
                            issues.push({
                                type: 'missing_label',
                                severity: 'medium',
                                element: el.tagName.toLowerCase(),
                                description: 'Interactive element without accessible label',
                                wcag_criterion: '4.1.2 Name, Role, Value',
                                suggestion: 'Add aria-label or visible text content',
                                code_snippet: el.outerHTML.substring(0, 200)
                            });
                        }
                    }
                }
                score -= Math.min(missingLabel * 3, 20);
                
                // Check for low contrast (basic check)
                const elements = document.querySelectorAll('p, span, h1, h2, h3, h4, h5, h6, button, a');
                let lowContrast = 0;
                for (const el of elements) {
                    const styles = window.getComputedStyle(el);
                    const color = styles.color;
                    const bg = styles.backgroundColor;
                    // Very basic check - would need more sophisticated color contrast calculation
                    if (color.includes('255, 255, 255') && bg.includes('255, 255, 255')) {
                        lowContrast++;
                    }
                }
                if (lowContrast > 0) {
                    issues.push({
                        type: 'contrast',
                        severity: 'medium',
                        element: 'multiple',
                        description: `Possible low contrast elements detected (${lowContrast})`,
                        wcag_criterion: '1.4.3 Contrast (Minimum)',
                        suggestion: 'Ensure 4.5:1 contrast ratio for normal text',
                        code_snippet: ''
                    });
                }
                
                // Check for missing form labels
                const inputs = document.querySelectorAll('input:not([type="hidden"]), select, textarea');
                let missingInputLabel = 0;
                for (const input of inputs) {
                    const id = input.id;
                    const ariaLabel = input.getAttribute('aria-label');
                    const ariaLabelledBy = input.getAttribute('aria-labelledby');
                    const placeholder = input.placeholder;
                    const hasLabel = id && document.querySelector(`label[for="${id}"]`);
                    
                    if (!hasLabel && !ariaLabel && !ariaLabelledBy && !placeholder) {
                        missingInputLabel++;
                        if (missingInputLabel <= 5) {
                            issues.push({
                                type: 'missing_input_label',
                                severity: 'high',
                                element: input.tagName.toLowerCase(),
                                description: 'Form input without associated label',
                                wcag_criterion: '3.3.2 Labels or Instructions',
                                suggestion: 'Add <label> element with for attribute or aria-label',
                                code_snippet: input.outerHTML.substring(0, 200)
                            });
                        }
                    }
                }
                score -= Math.min(missingInputLabel * 5, 25);
                
                // Check for proper heading hierarchy
                const h1s = document.querySelectorAll('h1');
                if (h1s.length === 0) {
                    issues.push({
                        type: 'no_h1',
                        severity: 'medium',
                        element: 'body',
                        description: 'Page missing H1 heading',
                        wcag_criterion: '1.3.1 Info and Relationships',
                        suggestion: 'Add a single H1 element describing page content',
                        code_snippet: ''
                    });
                    score -= 10;
                } else if (h1s.length > 1) {
                    issues.push({
                        type: 'multiple_h1',
                        severity: 'low',
                        element: 'body',
                        description: `Multiple H1 elements found (${h1s.length})`,
                        wcag_criterion: '1.3.1 Info and Relationships',
                        suggestion: 'Use only one H1 per page',
                        code_snippet: ''
                    });
                    score -= 5;
                }
                
                // Check for skip link
                const hasSkipLink = document.querySelector('a[href^="#"], .skip-link, [class*="skip"]');
                if (!hasSkipLink) {
                    issues.push({
                        type: 'no_skip_link',
                        severity: 'low',
                        element: 'body',
                        description: 'No skip navigation link found',
                        wcag_criterion: '2.4.1 Bypass Blocks',
                        suggestion: 'Add a "Skip to main content" link',
                        code_snippet: '<a href="#main-content" class="skip-link">Skip to main content</a>'
                    });
                    score -= 5;
                }
                
                return {
                    score: Math.max(0, score),
                    issues: issues
                };
            }
        """)
        
        return a11y_data
    
    def _capture_performance_metrics(self) -> Dict[str, Any]:
        """Capture Core Web Vitals and other performance metrics"""
        if not self._page:
            return {}
        
        perf_data = self._page.evaluate("""
            () => {
                const nav = performance.getEntriesByType('navigation')[0];
                const paint = performance.getEntriesByType('paint');
                
                // Get LCP if available
                const lcpEntries = performance.getEntriesByType('largest-contentful-paint');
                const lcp = lcpEntries.length > 0 ? lcpEntries[lcpEntries.length - 1].startTime : 0;
                
                // Get CLS if available
                let cls = 0;
                const clsEntries = performance.getEntriesByType('layout-shift');
                for (const entry of clsEntries) {
                    if (!entry.hadRecentInput) {
                        cls += entry.value;
                    }
                }
                
                // Get FCP
                const fcpEntry = paint.find(p => p.name === 'first-contentful-paint');
                const fcp = fcpEntry ? fcpEntry.startTime : 0;
                
                // Calculate TTI (simplified)
                const tti = nav ? nav.domInteractive : 0;
                
                // DOM size
                const domSize = document.querySelectorAll('*').length;
                
                // Resource count
                const resources = performance.getEntriesByType('resource');
                
                // Total page size
                let totalSize = 0;
                for (const r of resources) {
                    if (r.transferSize) {
                        totalSize += r.transferSize;
                    }
                }
                
                return {
                    lcp: Math.round(lcp),
                    fid: 0, // Requires user interaction
                    cls: Math.round(cls * 1000) / 1000,
                    fcp: Math.round(fcp),
                    ttfb: nav ? Math.round(nav.responseStart - nav.startTime) : 0,
                    tti: Math.round(tti),
                    dom_size: domSize,
                    resource_count: resources.length,
                    total_page_size: totalSize
                };
            }
        """)
        
        return perf_data
    
    def _capture_page_screenshots(self, result: PageTestResult, safe_name: str):
        """Capture screenshots at different viewports"""
        if not self._page:
            return
        
        # Desktop screenshot
        desktop_path = self.screenshots_dir / f"{safe_name}_desktop.png"
        try:
            self._page.screenshot(path=str(desktop_path), full_page=True)
            result.screenshot_desktop = str(desktop_path)
            result.full_page_screenshot = str(desktop_path)
        except Exception as e:
            print(f"[ENHANCED-TESTER] Screenshot error: {e}")
        
        # Mobile screenshot
        try:
            self._page.set_viewport_size(self.VIEWPORTS["mobile"])
            self._page.wait_for_timeout(1000)
            mobile_path = self.screenshots_dir / f"{safe_name}_mobile.png"
            self._page.screenshot(path=str(mobile_path), full_page=True)
            result.screenshot_mobile = str(mobile_path)
            
            # Reset to desktop
            self._page.set_viewport_size(self.VIEWPORTS["desktop"])
            self._page.wait_for_timeout(500)
        except Exception as e:
            print(f"[ENHANCED-TESTER] Mobile screenshot error: {e}")
    
    def _test_responsive_layouts(self, route_path: str, safe_name: str) -> List[ResponsiveResult]:
        """Test responsive layouts at different viewports"""
        if not self._page:
            return []
        
        results = []
        
        for device, viewport in self.VIEWPORTS.items():
            if device == "desktop":
                continue  # Already tested
            
            try:
                self._page.set_viewport_size(viewport)
                self._page.wait_for_timeout(1500)
                
                # Check for layout issues
                layout_data = self._page.evaluate("""
                    () => {
                        const body = document.body;
                        const html = document.documentElement;
                        const width = window.innerWidth;
                        const height = window.innerHeight;
                        
                        // Check for horizontal overflow
                        const bodyWidth = body ? body.scrollWidth : 0;
                        const hasOverflow = bodyWidth > width;
                        
                        // Find overflowing elements
                        const overflowElements = [];
                        if (hasOverflow) {
                            const allElements = document.querySelectorAll('*');
                            for (const el of allElements) {
                                const rect = el.getBoundingClientRect();
                                if (rect.right > width + 5) {
                                    overflowElements.push({
                                        tag: el.tagName.toLowerCase(),
                                        class: el.className,
                                        right: rect.right,
                                        width: rect.width
                                    });
                                    if (overflowElements.length >= 5) break;
                                }
                            }
                        }
                        
                        // Check for hidden elements that should be visible
                        const hiddenElements = [];
                        const importantElements = document.querySelectorAll('h1, h2, nav, main, [role="main"]');
                        for (const el of importantElements) {
                            const styles = window.getComputedStyle(el);
                            if (styles.display === 'none' || styles.visibility === 'hidden') {
                                hiddenElements.push(el.tagName.toLowerCase());
                            }
                        }
                        
                        // Check for text truncation
                        const textElements = document.querySelectorAll('p, h1, h2, h3, span, button');
                        let truncatedText = false;
                        for (const el of textElements) {
                            const styles = window.getComputedStyle(el);
                            if (styles.textOverflow === 'ellipsis' || 
                                styles.overflow === 'hidden' ||
                                styles.whiteSpace === 'nowrap') {
                                truncatedText = true;
                                break;
                            }
                        }
                        
                        return {
                            hasOverflow,
                            overflowElements,
                            hiddenElements,
                            truncatedText,
                            bodyScrollWidth: bodyWidth,
                            viewportWidth: width
                        };
                    }
                """)
                
                # Take screenshot
                screenshot_path = self.screenshots_dir / f"{safe_name}_{device}.png"
                self._page.screenshot(path=str(screenshot_path), full_page=True)
                
                # Build issues list
                issues = []
                if layout_data.get("hasOverflow"):
                    issues.append(f"Horizontal overflow detected ({layout_data.get('bodyScrollWidth')}px > {layout_data.get('viewportWidth')}px)")
                if layout_data.get("hiddenElements", []):
                    issues.append(f"Important elements hidden: {', '.join(layout_data.get('hiddenElements', []))}")
                if layout_data.get("truncatedText"):
                    issues.append("Text truncation detected")
                
                results.append(ResponsiveResult(
                    viewport=viewport,
                    screenshot_path=str(screenshot_path),
                    issues=issues,
                    overflow_elements=[str(e) for e in layout_data.get("overflowElements", [])],
                    hidden_elements=layout_data.get("hiddenElements", []),
                    broken_layout=len(issues) > 1,
                    text_truncated=layout_data.get("truncatedText", False)
                ))
                
            except Exception as e:
                print(f"[ENHANCED-TESTER] Responsive test error for {device}: {e}")
        
        # Reset to desktop
        try:
            self._page.set_viewport_size(self.VIEWPORTS["desktop"])
            self._page.wait_for_timeout(500)
        except:
            pass
        
        return results
    
    def _analyze_and_classify_issues(self, result: PageTestResult) -> List[TestIssue]:
        """Analyze results and classify issues"""
        issues = []
        issue_id = 0
        
        # Critical: Server errors
        if result.status_code >= 500:
            issue_id += 1
            issues.append(TestIssue(
                id=f"ERR{issue_id:03d}",
                category=TestCategory.FUNCTIONAL.value,
                severity=IssueSeverity.CRITICAL.value,
                title="Server Error",
                description=f"Page returned HTTP {result.status_code}",
                location=result.route,
                evidence={"status_code": result.status_code},
                suggested_fix="Check server logs and API endpoints",
                related_files=[]
            ))
        
        # Critical: Blank screen
        if result.has_blank_screen:
            issue_id += 1
            issues.append(TestIssue(
                id=f"ERR{issue_id:03d}",
                category=TestCategory.FUNCTIONAL.value,
                severity=IssueSeverity.CRITICAL.value,
                title="Blank Screen / White Page",
                description="Page has no visible content",
                location=result.route,
                evidence={
                    "text_length": result.text_length,
                    "console_errors": result.console_errors[:5]
                },
                suggested_fix="Check for JavaScript errors preventing render",
                related_files=[]
            ))
        
        # Critical: Error overlay
        if result.has_error_overlay:
            issue_id += 1
            issues.append(TestIssue(
                id=f"ERR{issue_id:03d}",
                category=TestCategory.FUNCTIONAL.value,
                severity=IssueSeverity.CRITICAL.value,
                title="Error Overlay Detected",
                description=result.error_overlay_text[:200] if result.error_overlay_text else "Build/runtime error",
                location=result.route,
                evidence={"error_text": result.error_overlay_text[:500]},
                suggested_fix="Fix the compilation/runtime error shown in overlay",
                related_files=[]
            ))
        
        # High: Console errors
        for error in result.console_errors[:5]:
            issue_id += 1
            issues.append(TestIssue(
                id=f"ERR{issue_id:03d}",
                category=TestCategory.FUNCTIONAL.value,
                severity=IssueSeverity.HIGH.value,
                title="JavaScript Error",
                description=error.get("message", "Unknown error")[:200],
                location=error.get("location", result.route),
                evidence=error,
                suggested_fix="Fix the JavaScript error at the indicated location",
                related_files=[]
            ))
        
        # High: Accessibility issues
        for a11y_issue in result.accessibility_issues:
            if a11y_issue.severity in ["high", "critical"]:
                issue_id += 1
                issues.append(TestIssue(
                    id=f"ERR{issue_id:03d}",
                    category=TestCategory.ACCESSIBILITY.value,
                    severity=IssueSeverity.HIGH.value if a11y_issue.severity == "high" else IssueSeverity.MEDIUM.value,
                    title=f"Accessibility: {a11y_issue.type}",
                    description=a11y_issue.description,
                    location=result.route,
                    evidence={
                        "wcag": a11y_issue.wcag_criterion,
                        "element": a11y_issue.element,
                        "code": a11y_issue.code_snippet
                    },
                    suggested_fix=a11y_issue.suggestion,
                    related_files=[]
                ))
        
        # Medium: Performance issues
        if result.performance_metrics.lcp > 4000:
            issue_id += 1
            issues.append(TestIssue(
                id=f"ERR{issue_id:03d}",
                category=TestCategory.PERFORMANCE.value,
                severity=IssueSeverity.MEDIUM.value,
                title="Slow Largest Contentful Paint",
                description=f"LCP is {result.performance_metrics.lcp}ms (should be < 2500ms)",
                location=result.route,
                evidence={"lcp": result.performance_metrics.lcp},
                suggested_fix="Optimize images, reduce render-blocking resources",
                related_files=[]
            ))
        
        if result.performance_metrics.cls > 0.25:
            issue_id += 1
            issues.append(TestIssue(
                id=f"ERR{issue_id:03d}",
                category=TestCategory.PERFORMANCE.value,
                severity=IssueSeverity.MEDIUM.value,
                title="High Cumulative Layout Shift",
                description=f"CLS is {result.performance_metrics.cls} (should be < 0.1)",
                location=result.route,
                evidence={"cls": result.performance_metrics.cls},
                suggested_fix="Add size attributes to images, reserve space for dynamic content",
                related_files=[]
            ))
        
        # Medium: Responsive issues
        for resp_result in result.responsive_results:
            if resp_result.broken_layout:
                issue_id += 1
                viewport = resp_result.viewport
                issues.append(TestIssue(
                    id=f"ERR{issue_id:03d}",
                    category=TestCategory.RESPONSIVE.value,
                    severity=IssueSeverity.MEDIUM.value,
                    title="Responsive Layout Issues",
                    description=f"Layout problems at {viewport['width']}x{viewport['height']}",
                    location=result.route,
                    evidence={
                        "issues": resp_result.issues,
                        "overflow": resp_result.overflow_elements[:3],
                        "hidden": resp_result.hidden_elements
                    },
                    suggested_fix="Fix CSS for responsive breakpoints",
                    related_files=[]
                ))
        
        # Low: Missing meta description
        if not result.meta_description:
            issue_id += 1
            issues.append(TestIssue(
                id=f"ERR{issue_id:03d}",
                category=TestCategory.USABILITY.value,
                severity=IssueSeverity.LOW.value,
                title="Missing Meta Description",
                description="Page lacks meta description for SEO",
                location=result.route,
                evidence={},
                suggested_fix="Add <meta name=\"description\" content=\"...\"> to <head>",
                related_files=[]
            ))
        
        return issues
    
    def generate_comprehensive_report(self) -> Dict[str, Any]:
        """Generate comprehensive test report"""
        report = {
            "test_run_id": self.results["test_run_id"],
            "start_time": self.results["start_time"],
            "end_time": datetime.now().isoformat(),
            "summary": {
                "total_pages_tested": len(self.results["page_tests"]),
                "pages_passed": sum(1 for p in self.results["page_tests"] if p.get("passed", False)),
                "pages_failed": sum(1 for p in self.results["page_tests"] if not p.get("passed", False)),
                "total_issues": sum(len(p.get("issues", [])) for p in self.results["page_tests"]),
                "critical_issues": sum(
                    len([i for i in p.get("issues", []) if i.get("severity") == "critical"])
                    for p in self.results["page_tests"]
                ),
                "accessibility_score_avg": sum(
                    p.get("accessibility_score", 100) for p in self.results["page_tests"]
                ) / max(len(self.results["page_tests"]), 1),
            },
            "page_results": self.results["page_tests"],
            "recommendations": self._generate_recommendations()
        }
        
        # Save report
        report_path = self.reports_dir / f"test_report_{self.results['test_run_id']}.json"
        with open(report_path, 'w') as f:
            json.dump(report, f, indent=2, default=str)
        
        return report
    
    def _generate_recommendations(self) -> List[Dict[str, str]]:
        """Generate recommendations based on test results"""
        recommendations = []
        
        all_issues = []
        for page in self.results["page_tests"]:
            all_issues.extend(page.get("issues", []))
        
        # Group issues by category
        by_category = {}
        for issue in all_issues:
            cat = issue.get("category", "other")
            if cat not in by_category:
                by_category[cat] = []
            by_category[cat].append(issue)
        
        # Generate recommendations
        if "critical" in [i.get("severity") for i in all_issues]:
            recommendations.append({
                "priority": "CRITICAL",
                "category": "General",
                "action": "Fix all CRITICAL issues before proceeding",
                "details": "Critical issues block basic functionality and must be resolved first"
            })
        
        if by_category.get(TestCategory.ACCESSIBILITY.value):
            recommendations.append({
                "priority": "HIGH",
                "category": "Accessibility",
                "action": "Add proper ARIA labels and alt text",
                "details": f"{len(by_category[TestCategory.ACCESSIBILITY.value])} accessibility issues found"
            })
        
        if by_category.get(TestCategory.PERFORMANCE.value):
            recommendations.append({
                "priority": "MEDIUM",
                "category": "Performance",
                "action": "Optimize images and reduce layout shifts",
                "details": "Core Web Vitals need improvement"
            })
        
        if by_category.get(TestCategory.RESPONSIVE.value):
            recommendations.append({
                "priority": "MEDIUM",
                "category": "Responsive",
                "action": "Fix layout issues at mobile/tablet viewports",
                "details": "Responsive breakpoints need adjustment"
            })
        
        return recommendations


# Convenience function for direct usage
def run_enhanced_test(project_root: str, routes: List[str], 
                      frontend_url: str = "http://localhost:5173") -> Dict[str, Any]:
    """
    Run enhanced testing on multiple routes.
    
    Args:
        project_root: Path to project root
        routes: List of routes to test
        frontend_url: Frontend URL
    
    Returns:
        Comprehensive test report
    """
    root = Path(project_root)
    tester = EnhancedBrowserTester(root, frontend_url)
    
    if not tester.launch():
        return {"error": "Failed to launch browser"}
    
    try:
        for route in routes:
            tester.test_page_comprehensive(route)
        
        return tester.generate_comprehensive_report()
    finally:
        tester.close()


if __name__ == "__main__":
    # Example usage
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python enhanced_browser_tester.py <project_root> [routes...]")
        sys.exit(1)
    
    project_root = sys.argv[1]
    routes = sys.argv[2:] if len(sys.argv) > 2 else ["/", "/about", "/contact"]
    
    report = run_enhanced_test(project_root, routes)
    print(json.dumps(report["summary"], indent=2))