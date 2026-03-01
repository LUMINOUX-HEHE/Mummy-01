"""
Deterministic Build System
Ensures reproducible builds with spec hashing
"""

import hashlib
import json
from datetime import datetime
from typing import Dict, Any, List


class BuildHasher:
    """Generate deterministic hashes for build reproducibility"""
    
    def hash_build_spec(
        self,
        prompt: str,
        architecture: str,
        design: str,
        model_config: Dict[str, Any]
    ) -> str:
        """
        Create SHA-256 hash of build specification
        
        Args:
            prompt: User's original prompt
            architecture: Architecture specification
            design: Design specification
            model_config: Model configuration used
            
        Returns:
            SHA-256 hash string
        """
        spec_data = {
            "prompt": prompt.strip(),
            "architecture": architecture.strip(),
            "design": design.strip(),
            "model_config": model_config
        }
        
        # Sort keys for deterministic JSON
        spec_json = json.dumps(spec_data, sort_keys=True)
        return hashlib.sha256(spec_json.encode()).hexdigest()
    
    def create_build_manifest(
        self,
        build_hash: str,
        spec: Dict[str, Any],
        output_files: List[str],
        model_versions: Dict[str, str]
    ) -> Dict[str, Any]:
        """
        Create build manifest for reproducibility tracking
        
        Returns:
            Build manifest dictionary
        """
        return {
            "build_hash": build_hash,
            "build_id": f"build-{datetime.utcnow().strftime('%Y%m%d-%H%M%S')}",
            "timestamp": datetime.utcnow().isoformat(),
            "spec": spec,
            "outputs": output_files,
            "model_versions": model_versions,
            "reproducible": True,
            "forge_version": "1.0.0"
        }
