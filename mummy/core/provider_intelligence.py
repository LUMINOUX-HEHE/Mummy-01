"""
Provider Intelligence System
Manages AI provider health, load balancing, and smart routing
"""

import time
import threading
import json
from enum import Enum
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path

class ProviderStatus(Enum):
    UNKNOWN = "unknown"    # No data available yet
    ONLINE = "online"
    DEGRADED = "degraded"  # High latency or some errors
    OFFLINE = "offline"    # High error rate

@dataclass
class ProviderMetrics:
    """Metrics for a specific provider model"""
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    total_tokens: int = 0
    total_latency_ms: int = 0
    min_latency_ms: int = 0
    max_latency_ms: int = 0
    last_request_time: float = 0
    last_error_time: float = 0
    last_error_msg: str = ""
    consecutive_failures: int = 0
    
    @property
    def success_rate(self) -> float:
        if self.total_requests == 0:
            return 1.0
        return self.successful_requests / self.total_requests
    
    @property
    def avg_latency_ms(self) -> float:
        if self.successful_requests == 0:
            return 0
        return self.total_latency_ms / self.successful_requests
    
    @property
    def status(self) -> ProviderStatus:
        if self.consecutive_failures >= 3:
            return ProviderStatus.OFFLINE
        if self.consecutive_failures > 0 or self.success_rate < 0.8:
            return ProviderStatus.DEGRADED
        return ProviderStatus.ONLINE

class ProviderIntelligence:
    """
    Intelligence engine for AI provider management.
    Tracks health, routing, and fallbacks.
    """
    
    def __init__(self, persistence_path: Optional[str] = None):
        self.persistence_path = persistence_path
        self._metrics: Dict[str, ProviderMetrics] = {}
        self._lock = threading.RLock()
        
        # Load persisted metrics if available
        if self.persistence_path:
            self._load_metrics()
            
    def _get_key(self, provider: str, model: str) -> str:
        return f"{provider}:{model}"
        
    def record_request(self, provider: str, model: str):
        """Record start of a request"""
        # Primarily for active request tracking if needed in future
        pass
        
    def record_success(self, provider: str, model: str, latency_ms: int, tokens: int):
        """Record a successful API call with enhanced logging"""
        key = self._get_key(provider, model)
        with self._lock:
            if key not in self._metrics:
                self._metrics[key] = ProviderMetrics()
            
            m = self._metrics[key]
            m.total_requests += 1
            m.successful_requests += 1
            m.total_tokens += tokens
            m.total_latency_ms += latency_ms
            m.last_request_time = time.time()
            m.consecutive_failures = 0  # Reset failures on success
            
            # Track min/max latency
            if m.min_latency_ms == 0 or latency_ms < m.min_latency_ms:
                m.min_latency_ms = latency_ms
            if latency_ms > m.max_latency_ms:
                m.max_latency_ms = latency_ms
            
            self._save_metrics()
            
            # Enhanced logging
            print(f"[PROVIDER] Success recorded for {key}: latency={latency_ms}ms, tokens={tokens}, "
                  f"success_rate={m.success_rate:.1%}, avg_latency={m.avg_latency_ms:.0f}ms")

    def record_failure(self, provider: str, model: str, error_msg: str):
        """Record a failed API call with enhanced logging"""
        key = self._get_key(provider, model)
        with self._lock:
            if key not in self._metrics:
                self._metrics[key] = ProviderMetrics()
            
            m = self._metrics[key]
            m.total_requests += 1
            m.failed_requests += 1
            m.last_error_time = time.time()
            m.last_error_msg = str(error_msg)[:200]  # Truncate
            m.consecutive_failures += 1
            
            self._save_metrics()
            
            # Enhanced logging with status info
            status = m.status
            print(f"[PROVIDER] Failure recorded for {key}: {error_msg} "
                  f"(Consecutive: {m.consecutive_failures}, Status: {status.value})")

    def get_provider_status(self, provider: str, model: str) -> ProviderStatus:
        """Get current status of a provider"""
        key = self._get_key(provider, model)
        with self._lock:
            if key not in self._metrics:
                return ProviderStatus.UNKNOWN  # Return UNKNOWN for providers with no data
            return self._metrics[key].status

    def get_best_fallback(self, current_provider: str, current_model: str, candidates: List[Dict[str, str]]) -> Optional[Dict[str, str]]:
        """
        Select the best fallback provider from a list of candidates.
        
        Args:
            current_provider: The provider that failed (or is being checked)
            current_model: The model that failed
            candidates: List of dicts with 'provider' and 'model' keys
            
        Returns:
            Best candidate dict or None if no healthy candidates
        """
        best_candidate = None
        best_score = -1.0
        best_latency = float('inf')  # Track latency for tie-breaking
        
        with self._lock:
            for cand in candidates:
                p = cand['provider']
                m = cand['model']
                
                # Skip the current one
                if p == current_provider and m == current_model:
                    continue
                
                key = self._get_key(p, m)
                if key not in self._metrics:
                    # Unknown providers are treated as good candidates (score 1.0)
                    # But prefer known providers with good stats over unknown
                    score = 0.9
                    latency = float('inf')
                else:
                    metrics = self._metrics[key]
                    status = metrics.status
                    
                    if status == ProviderStatus.OFFLINE:
                        score = 0.0
                        latency = float('inf')
                    elif status == ProviderStatus.DEGRADED:
                        score = 0.5
                        latency = metrics.avg_latency_ms
                    else:
                        # Favor providers with lower latency and higher success rate
                        success_factor = metrics.success_rate
                        # Normalize latency (lower is better). Assume 1000ms is "good" base
                        # Lower latency gives higher factor (inverted)
                        latency_factor = 1000 / (metrics.avg_latency_ms + 1)
                        latency_factor = min(1.0, latency_factor)
                        
                        score = (success_factor * 0.7) + (latency_factor * 0.3)
                        latency = metrics.avg_latency_ms
                
                # Select based on score, with latency as tie-breaker
                if score > best_score or (score == best_score and latency < best_latency):
                    best_score = score
                    best_latency = latency
                    best_candidate = cand
        
        return best_candidate

    def _save_metrics(self):
        """Save metrics to disk"""
        if not self.persistence_path:
            return
            
        try:
            data = {k: asdict(v) for k, v in self._metrics.items()}
            Path(self.persistence_path).parent.mkdir(parents=True, exist_ok=True)
            with open(self.persistence_path, 'w') as f:
                json.dump(data, f, indent=2)
        except Exception as e:
            print(f"[WARNING] Failed to save provider metrics: {e}")

    def _load_metrics(self):
        """Load metrics from disk"""
        if not self.persistence_path or not Path(self.persistence_path).exists():
            return
            
        try:
            with open(self.persistence_path, 'r') as f:
                data = json.load(f)
                
            with self._lock:
                self._metrics = {}
                for k, v in data.items():
                    # Convert dict back to dataclass
                    self._metrics[k] = ProviderMetrics(**v)
        except Exception as e:
            print(f"[WARNING] Failed to load provider metrics: {e}")

    def get_dashboard_data(self) -> Dict[str, Any]:
        """Get summary data for dashboard"""
        with self._lock:
            return {
                "timestamp": datetime.now().isoformat(),
                "providers": {
                    k: {
                        "status": v.status.value,
                        "success_rate": f"{v.success_rate:.1%}",
                        "avg_latency": f"{v.avg_latency_ms:.0f}ms",
                        "total_requests": v.total_requests,
                        "consecutive_failures": v.consecutive_failures
                    }
                    for k, v in self._metrics.items()
                }
            }
    
    def get_metrics(self, provider: str, model: str) -> Optional[Dict[str, Any]]:
        """
        Get metrics for a specific provider/model combination.
        
        Returns a dict with metrics or None if no data exists.
        """
        key = self._get_key(provider, model)
        with self._lock:
            if key not in self._metrics:
                return None
            m = self._metrics[key]
            return {
                "total_calls": m.total_requests,
                "successful_calls": m.successful_requests,
                "failed_calls": m.failed_requests,
                "total_tokens": m.total_tokens,
                "avg_latency_ms": m.avg_latency_ms,
                "min_latency_ms": m.min_latency_ms,
                "max_latency_ms": m.max_latency_ms,
                "success_rate": m.success_rate,
                "status": m.status.value,
                "consecutive_failures": m.consecutive_failures
            }
    
    def save_metrics(self):
        """Public method to save metrics to disk."""
        self._save_metrics()
