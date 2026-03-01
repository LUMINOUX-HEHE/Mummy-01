"""
Error Pattern Detector
Automated system to learn from build and test failures.
"""

import json
from pathlib import Path
from typing import Any
from .contextual_memory import ContextualMemory

class ErrorDetector:
    """
    Analyzes failures to extract reusable 'error_fix' memories.
    """
    
    def __init__(self, project_root: Path, contextual_memory: ContextualMemory, ai_interface: Any):
        self.project_root = project_root
        self.memory = contextual_memory
        self.ai = ai_interface
        self.ai_interface = ai_interface  # Alias for test compatibility
        
    def analyze_failure(self, phase: str, error_log: str):
        """
        Analyze a failure and store the lesson learned.
        """
        print(f"[ERROR_DETECTOR] Analyzing failure in {phase}...")
        
        # Truncate log if too huge
        if len(error_log) > 8000:
            error_log = error_log[-8000:] + "\n...(truncated)"

        # Invoke AI to analyze error
        try:
            # Construct manual prompt inputs
            prompt_template = (Path(__file__).parent.parent / "agents" / "error_analyzer_prompt.txt").read_text(encoding='utf-8')
            
            # Safe formatting
            system_prompt = prompt_template.replace("{phase}", phase)\
                                           .replace("{error_log}", error_log)
            
            response = self.ai.call_model(
                system_prompt=system_prompt,
                user_message="Analyze this error.",
                # Use verified working model - google/gemini-2.0-flash-001 may not be available
                # Fallback to meta-llama which is reliable and available on OpenRouter
                model="meta-llama/llama-3.3-70b-instruct:free",
                provider="openrouter",
                max_tokens=2000,
                temperature=0.2,
                agent_name="error_analyzer"
            )
            
            content = response.get('content', '')
            self._process_ai_response(content, phase)
            
        except Exception as e:
            print(f"[ERROR_DETECTOR] Analysis failed: {e}")

    def _process_ai_response(self, content: str, phase: str):
        """Parse JSON response and store memory"""
        try:
            # Clean markdown code blocks
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
                
            data = json.loads(content)
            
            # Allow for both single object or list format from AI
            items = [data] if isinstance(data, dict) else data
            if "memories" in data: items = data["memories"] # Handle generic list wrapper
            
            for item in items:
                self.memory.add_memory(
                    content=item.get("content"),
                    type="error_fix",
                    tags=item.get("tags", []) + ["failure"],
                    context=item.get("context", {"phase": phase})
                )
                
            print(f"[ERROR_DETECTOR] Learned {len(items)} lessons from this failure.")
            
        except json.JSONDecodeError:
            print(f"[ERROR_DETECTOR] Failed to parse AI response: {content[:100]}...")
        except Exception as e:
            print(f"[ERROR_DETECTOR] Error processing failure: {e}")
