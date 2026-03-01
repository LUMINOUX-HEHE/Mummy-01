"""
Production Readiness Enforcer
Ensures code is deployment-ready
"""

import re
from pathlib import Path
from typing import List, Dict
from dataclasses import dataclass


@dataclass
class Secret:
    """Detected secret"""
    file: str
    line: int
    pattern: str
    context: str


@dataclass
class ProductionReport:
    """Production readiness report"""
    is_production_ready: bool
    secrets_found: List[Secret]
    missing_files: List[str]
    issues: List[str]
    
    def to_dict(self) -> Dict:
        return {
            "is_production_ready": self.is_production_ready,
            "secrets_found": [
                {
                    "file": s.file,
                    "line": s.line,
                    "pattern": s.pattern,
                    "context": s.context
                }
                for s in self.secrets_found
            ],
            "missing_files": self.missing_files,
            "issues": self.issues
        }


class ProductionEnforcer:
    """Enforce production standards"""
    
    SECRET_PATTERNS = [
        (r'api[_-]?key\s*[=:]\s*["\']([^"\']+)["\']', 'API Key'),
        (r'password\s*[=:]\s*["\']([^"\']+)["\']', 'Password'),
        (r'secret\s*[=:]\s*["\']([^"\']+)["\']', 'Secret'),
        (r'token\s*[=:]\s*["\']([^"\']+)["\']', 'Token'),
        (r'["\'][A-Za-z0-9]{32,}["\']', 'Potential Secret'),
    ]
    
    REQUIRED_FILES = [
        "README.md",
        ".gitignore"
    ]
    
    def detect_hardcoded_secrets(self, project_root: Path) -> List[Secret]:
        """
        Scan codebase for hardcoded secrets
        
        Returns:
            List of detected secrets
        """
        secrets = []
        
        # Scan JS files
        for js_file in project_root.glob("**/*.js"):
            if 'node_modules' in str(js_file):
                continue
                
            try:
                content = js_file.read_text(encoding='utf-8')
                lines = content.split('\n')
                
                for line_num, line in enumerate(lines, 1):
                    for pattern, pattern_name in self.SECRET_PATTERNS:
                        if re.search(pattern, line, re.IGNORECASE):
                            secrets.append(Secret(
                                file=str(js_file.relative_to(project_root)),
                                line=line_num,
                                pattern=pattern_name,
                                context=line.strip()[:100]
                            ))
            except Exception:
                continue
        
        return secrets
    
    def validate_folder_structure(self, project_root: Path) -> List[str]:
        """
        Check for required files
        
        Returns:
            List of missing files
        """
        missing = []
        
        for required_file in self.REQUIRED_FILES:
            if not (project_root / required_file).exists():
                missing.append(required_file)
        
        return missing
    
    def validate_production_readiness(
        self,
        project_root: Path
    ) -> ProductionReport:
        """
        Comprehensive production readiness check
        
        Returns:
            ProductionReport with all issues
        """
        secrets = self.detect_hardcoded_secrets(project_root)
        missing_files = self.validate_folder_structure(project_root)
        
        issues = []
        
        if secrets:
            issues.append(f"Found {len(secrets)} potential hardcoded secrets")
        
        if missing_files:
            issues.append(f"Missing required files: {', '.join(missing_files)}")
        
        # Check for console.log in production
        console_logs = 0
        for js_file in project_root.glob("**/*.js"):
            if 'node_modules' in str(js_file):
                continue
            try:
                content = js_file.read_text(encoding='utf-8')
                console_logs += content.count('console.log')
            except Exception:
                continue
        
        if console_logs > 0:
            issues.append(f"Found {console_logs} console.log statements (should be removed for production)")
        
        is_ready = len(secrets) == 0 and len(missing_files) == 0
        
        return ProductionReport(
            is_production_ready=is_ready,
            secrets_found=secrets,
            missing_files=missing_files,
            issues=issues
        )
