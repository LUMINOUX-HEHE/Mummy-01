
import sys
import os
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

# Add parent directory to path to import mummy
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mummy.ai_interface import AIInterface
from mummy.core.provider_intelligence import ProviderIntelligence, ProviderStatus

def test_provider_intelligence():
    print("Testing Provider Intelligence System...")
    
    # Initialize Intelligence
    pi = ProviderIntelligence(persistence_path="test_metrics.json")
    
    # 1. Test Metrics Recording
    print("\n1. Testing Metrics Recording...")
    pi.record_success("nvidia", "qwen3", latency_ms=500, tokens=100)
    pi.record_success("nvidia", "qwen3", latency_ms=600, tokens=150)
    
    status = pi.get_provider_status("nvidia", "qwen3")
    print(f"Status (should be ONLINE): {status.name}")
    
    pi.record_failure("nvidia", "qwen3", "504 Gateway Timeout")
    pi.record_failure("nvidia", "qwen3", "504 Gateway Timeout")
    pi.record_failure("nvidia", "qwen3", "504 Gateway Timeout")
    
    status = pi.get_provider_status("nvidia", "qwen3")
    print(f"Status (should be OFFLINE): {status.name}")
    
    # 2. Test Smart Fallback Selection
    print("\n2. Testing Smart Fallback...")
    
    # Simulate candidates
    candidates = [
        {"provider": "nvidia", "model": "qwen3"},      # OFFLINE
        {"provider": "openrouter", "model": "claude"}, # UNKNOWN (assumed ONLINE)
        {"provider": "openai", "model": "gpt4"}        # UNKNOWN (assumed ONLINE)
    ]
    
    # Record some stats for openrouter to make it "better" (lower latency)
    pi.record_success("openrouter", "claude", latency_ms=200, tokens=100)
    
    best = pi.get_best_fallback("nvidia", "qwen3", candidates)
    print(f"Best fallback from offline Nvidia: {best}")
    
    # 3. Test Integration with AIInterface (Mocked)
    print("\n3. Testing AIInterface Integration...")
    
    ai = AIInterface()
    ai.provider_intelligence = pi # Use our test instance
    
    # Mock clients
    ai.clients = {
        "nvidia": MagicMock(),
        "openrouter": MagicMock()
    }
    
    # Mock Nvidia to fail
    ai._call_nvidia = MagicMock(side_effect=RuntimeError("504 Gateway Timeout"))
    # Mock OpenRouter to succeed
    ai._call_openrouter = MagicMock(return_value={"content": "Fallback success", "usage": {"total_tokens": 10}})
    
    try:
        print("Calling NVIDIA (expecting fallback)...")
        response = ai.call_model("sys", "user", "qwen3", provider="nvidia")
        print(f"Response: {response['content']}")
        print("✅ Fallback successful!")
    except Exception as e:
        print(f"❌ Fallback failed: {e}")

    # Clean up
    if os.path.exists("test_metrics.json"):
        os.remove("test_metrics.json")

if __name__ == "__main__":
    test_provider_intelligence()
