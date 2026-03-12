#!/usr/bin/env python
"""Test NVIDIA API fix for z-ai/glm4.7 model"""

import sys
sys.path.insert(0, '.')

from mummy.ai_interface import AIInterface

def test_nvidia_glm47():
    print("Testing NVIDIA z-ai/glm4.7 model...")
    ai = AIInterface()
    
    try:
        response = ai.call_model(
            system_prompt='You are a helpful assistant.',
            user_message='Say hello in one sentence.',
            model='z-ai/glm4.7',
            provider='nvidia',
            max_tokens=100,
            temperature=0.7
        )
        
        content = response.get('content', '')
        print(f"SUCCESS! Response: {content[:200] if content else 'No content'}...")
        return True
    except Exception as e:
        print(f"FAILED: {e}")
        return False

if __name__ == "__main__":
    success = test_nvidia_glm47()
    sys.exit(0 if success else 1)
