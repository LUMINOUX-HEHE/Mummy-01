"""
Architecture Freeze Enforcement
Detects and prevents drift from frozen architecture specifications
"""

import hashlib
import json
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime


class ArchitectureEnforcer:
    """Enforce architecture freeze and detect drift"""
    
    def __init__(self, project_root: Path):
        """
        Initialize architecture enforcer
        
        Args:
            project_root: Project root directory
        """
        self.project_root = Path(project_root)
        self.artifacts_dir = self.project_root / ".artifacts"
        self.freeze_file = self.artifacts_dir / "architecture" / "ARCHITECTURE_FREEZE.json"
    
    def freeze_architecture(self, architecture_spec: str) -> Dict[str, Any]:
        """
        Freeze the architecture specification
        
        Args:
            architecture_spec: Architecture specification content
            
        Returns:
            Freeze metadata
        """
        # Generate hash of architecture
        arch_hash = hashlib.sha256(architecture_spec.encode()).hexdigest()
        
        # Create freeze metadata
        freeze_data = {
            "frozen_at": datetime.utcnow().isoformat(),
            "architecture_hash": arch_hash,
            "architecture_length": len(architecture_spec),
            "frozen": True,
            "version": "1.0"
        }
        
        # Save freeze file
        self.freeze_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.freeze_file, 'w') as f:
            json.dump(freeze_data, f, indent=2)
        
        print(f"[ARCH] Architecture frozen with hash: {arch_hash[:16]}...")
        
        return freeze_data
    
    def is_frozen(self) -> bool:
        """
        Check if architecture is frozen
        
        Returns:
            True if frozen, False otherwise
        """
        return self.freeze_file.exists()
    
    def get_freeze_metadata(self) -> Optional[Dict[str, Any]]:
        """
        Get freeze metadata
        
        Returns:
            Freeze metadata dict or None if not frozen
        """
        if not self.is_frozen():
            return None
        
        with open(self.freeze_file, 'r') as f:
            return json.load(f)
    
    def detect_drift(self, current_architecture: str) -> Dict[str, Any]:
        """
        Detect drift from frozen architecture
        
        Args:
            current_architecture: Current architecture specification
            
        Returns:
            Drift detection results
        """
        if not self.is_frozen():
            return {
                "has_drift": False,
                "reason": "Architecture not frozen",
                "frozen": False
            }
        
        freeze_data = self.get_freeze_metadata()
        current_hash = hashlib.sha256(current_architecture.encode()).hexdigest()
        frozen_hash = freeze_data["architecture_hash"]
        
        has_drift = current_hash != frozen_hash
        
        result = {
            "has_drift": has_drift,
            "frozen": True,
            "frozen_at": freeze_data["frozen_at"],
            "frozen_hash": frozen_hash[:16] + "...",
            "current_hash": current_hash[:16] + "...",
            "frozen_length": freeze_data["architecture_length"],
            "current_length": len(current_architecture)
        }
        
        if has_drift:
            result["drift_type"] = self._classify_drift(
                freeze_data["architecture_length"],
                len(current_architecture)
            )
        
        return result
    
    def _classify_drift(self, frozen_length: int, current_length: int) -> str:
        """
        Classify type of drift
        
        Args:
            frozen_length: Length of frozen architecture
            current_length: Length of current architecture
            
        Returns:
            Drift classification
        """
        diff = abs(current_length - frozen_length)
        percent_change = (diff / frozen_length) * 100 if frozen_length > 0 else 0
        
        if percent_change < 5:
            return "minor_modification"
        elif percent_change < 20:
            return "moderate_change"
        else:
            return "major_deviation"
    
    def validate_against_freeze(self, current_architecture: str) -> Dict[str, Any]:
        """
        Validate current architecture against freeze
        
        Args:
            current_architecture: Current architecture specification
            
        Returns:
            Validation results with pass/fail
        """
        drift_result = self.detect_drift(current_architecture)
        
        if not drift_result["frozen"]:
            return {
                "valid": True,
                "message": "Architecture not frozen - no validation required",
                "action": "none"
            }
        
        if not drift_result["has_drift"]:
            return {
                "valid": True,
                "message": "Architecture matches frozen specification",
                "action": "none"
            }
        
        # Drift detected
        drift_type = drift_result.get("drift_type", "unknown")
        
        if drift_type == "minor_modification":
            return {
                "valid": True,
                "message": f"Minor drift detected ({drift_type}) - within tolerance",
                "action": "warn",
                "drift_details": drift_result
            }
        else:
            return {
                "valid": False,
                "message": f"Significant drift detected ({drift_type}) - architecture freeze violated",
                "action": "block",
                "drift_details": drift_result
            }
    
    def unfreeze_architecture(self) -> bool:
        """
        Unfreeze the architecture (for major refactors)
        
        Returns:
            True if unfrozen, False if not frozen
        """
        if not self.is_frozen():
            return False
        
        self.freeze_file.unlink()
        print("[ARCH] Architecture unfrozen")
        return True
    
    def get_architecture_report(self, current_architecture: str) -> Dict[str, Any]:
        """
        Generate comprehensive architecture enforcement report
        
        Args:
            current_architecture: Current architecture specification
            
        Returns:
            Complete report
        """
        validation = self.validate_against_freeze(current_architecture)
        
        report = {
            "is_frozen": self.is_frozen(),
            "validation": validation,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        if self.is_frozen():
            freeze_data = self.get_freeze_metadata()
            report["freeze_metadata"] = freeze_data
        
        return report
