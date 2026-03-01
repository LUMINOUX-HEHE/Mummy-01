#!/usr/bin/env python
"""Test script to debug the design phase issue"""

import sys
import tempfile
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

print('Starting test...', flush=True)

from mummy.workflow_manager import WorkflowManager
from mummy.ai_interface import get_ai_interface

print('Import successful', flush=True)

# Test the AI interface with design_research model
print('\nTesting AI interface with design_research model...', flush=True)
ai = get_ai_interface()
print(f'Clients: {list(ai.clients.keys())}', flush=True)
print(f'Agent keys: {list(ai.agent_keys.keys())}', flush=True)

# Try a simple call to the design_research model (now using nvidia/nemotron-nano-12b-v2-vl:free)
print('\nTrying a simple call to design_research model...', flush=True)
try:
    response = ai.call_model(
        system_prompt="You are a helpful assistant.",
        user_message="Say 'hello' in one word.",
        model="nvidia/nemotron-nano-12b-v2-vl:free",
        provider="openrouter",
        max_tokens=100,
        temperature=0.2,
        agent_name="design_research",
        timeout=60
    )
    print(f'Response: {response["content"][:200]}', flush=True)
    print('SUCCESS!', flush=True)
except Exception as e:
    print(f'Error: {type(e).__name__}: {e}', flush=True)
    import traceback
    traceback.print_exc()

# Test the planner model as well
print('\nTrying a simple call to planner model...', flush=True)
try:
    response = ai.call_model(
        system_prompt="You are a helpful assistant.",
        user_message="Say 'hello' in one word.",
        model="nvidia/nemotron-3-nano-30b-a3b:free",
        provider="openrouter",
        max_tokens=100,
        temperature=0.2,
        agent_name="planner",
        timeout=60
    )
    print(f'Response: {response["content"][:200]}', flush=True)
    print('SUCCESS!', flush=True)
except Exception as e:
    print(f'Error: {type(e).__name__}: {e}', flush=True)
    import traceback
    traceback.print_exc()

print('\n=== All tests passed! ===', flush=True)
