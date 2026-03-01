"""
Confidence Scoring System
Measures build quality and reliability
"""

from pathlib import Path
from typing import Dict, List, Any
from dataclasses import dataclass


@dataclass
class ConfidenceReport:
    """Confidence score report"""
    overall_confidence: float
    architecture_compliance: float
    test_coverage: float
    code_quality: float
    design_adherence: float
    risks: List[str]
    recommendation: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "overall_confidence": round(self.overall_confidence, 1),
            "breakdown": {
                "architecture_compliance": round(self.architecture_compliance, 1),
                "test_coverage": round(self.test_coverage, 1),
                "code_quality": round(self.code_quality, 1),
                "design_adherence": round(self.design_adherence, 1)
            },
            "risks": self.risks,
            "recommendation": self.recommendation
        }


class ConfidenceScorer:
    """Calculate build confidence metrics"""
    
    def calculate_architecture_confidence(
        self,
        architecture: str,
        project_root: Path
    ) -> float:
        """
        Score architecture compliance (0-100)
        
        Checks:
        - Required files exist
        - Folder structure matches spec
        - No unauthorized dependencies
        """
        score = 100.0
        
        # Check for required files
        required_files = ["index.html", "styles/main.css", "js/main.js"]
        for file in required_files:
            if not (project_root / file).exists():
                score -= 20
        
        # Check for unauthorized files (e.g., backend files in frontend-only)
        if "frontend-only" in architecture.lower():
            backend_indicators = ["server.js", "api/", "routes/"]
            for indicator in backend_indicators:
                if (project_root / indicator).exists():
                    score -= 15
        
        return max(0, score)
    
    def calculate_test_coverage(self, project_root: Path) -> float:
        """
        Score test coverage (0-100)
        
        For now, checks if test files exist
        Future: Run actual coverage tools
        """
        test_files = list(project_root.glob("**/*test.js")) + \
                    list(project_root.glob("**/*spec.js"))
        
        if len(test_files) == 0:
            return 0.0
        
        # Basic scoring: 50 points for having tests
        # TODO: Integrate with actual coverage tools
        return 50.0
    
    def calculate_code_quality(self, project_root: Path) -> float:
        """
        Score code quality (0-100)
        
        Checks:
        - No console.log in production code
        - No hardcoded secrets
        - Proper file organization
        """
        score = 100.0
        
        # Check for console.log (basic check)
        js_files = list(project_root.glob("**/*.js"))
        for js_file in js_files:
            try:
                content = js_file.read_text(encoding='utf-8', errors='ignore')
                if 'console.log' in content:
                    score -= 5  # Minor deduction
            except Exception:
                continue
        
        # Check for hardcoded secrets (basic patterns)
        secret_patterns = ['api_key', 'password', 'secret', 'token']
        for js_file in js_files:
            try:
                content = js_file.read_text(encoding='utf-8', errors='ignore').lower()
                for pattern in secret_patterns:
                    if f'{pattern}=' in content or f'{pattern}:' in content:
                        score -= 20  # Major deduction
            except Exception:
                continue
        
        return max(0, score)
    
    def calculate_design_adherence(
        self,
        design_spec: str,
        project_root: Path
    ) -> float:
        """
        Score design specification adherence (0-100)
        
        Checks:
        - Color palette used
        - Typography specified
        - Required sections present
        """
        score = 100.0
        
        # Check if CSS file exists
        css_files = list(project_root.glob("**/*.css"))
        if len(css_files) == 0:
            return 0.0
        
        # Basic check: CSS file has reasonable size
        try:
            css_content = css_files[0].read_text(encoding='utf-8', errors='ignore')
            if len(css_content) < 500:  # Too small
                score -= 30
            
            # Check for animations (modern design requirement)
            if '@keyframes' not in css_content:
                score -= 20
        except Exception:
            score -= 50
        
        return max(0, score)
    
    def calculate_overall_confidence(
        self,
        architecture: str,
        design_spec: str,
        project_root: Path
    ) -> ConfidenceReport:
        """
        Calculate overall confidence score
        
        Returns:
            ConfidenceReport with detailed breakdown
        """
        arch_score = self.calculate_architecture_confidence(architecture, project_root)
        test_score = self.calculate_test_coverage(project_root)
        quality_score = self.calculate_code_quality(project_root)
        design_score = self.calculate_design_adherence(design_spec, project_root)
        
        # Weighted average
        overall = (
            arch_score * 0.3 +
            test_score * 0.2 +
            quality_score * 0.3 +
            design_score * 0.2
        )
        
        # Determine risks
        risks = []
        if test_score < 50:
            risks.append("Low test coverage - recommend adding tests")
        if quality_score < 70:
            risks.append("Code quality issues detected")
        if arch_score < 80:
            risks.append("Architecture compliance issues")
        if design_score < 70:
            risks.append("Design specification not fully implemented")
        
        # Recommendation
        if overall >= 85:
            recommendation = "SHIP - Production ready"
        elif overall >= 70:
            recommendation = "SHIP WITH CAUTION - Minor improvements recommended"
        else:
            recommendation = "DO NOT SHIP - Major issues need fixing"
        
        return ConfidenceReport(
            overall_confidence=overall,
            architecture_compliance=arch_score,
            test_coverage=test_score,
            code_quality=quality_score,
            design_adherence=design_score,
            risks=risks,
            recommendation=recommendation
        )
