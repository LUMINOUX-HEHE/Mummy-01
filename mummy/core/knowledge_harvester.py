"""
Knowledge Harvester
Automated system to extract reusable patterns from successful project builds.
"""

import json
from pathlib import Path
from typing import List, Any
from .contextual_memory import ContextualMemory

class KnowledgeHarvester:
    """
    Harvests knowledge (patterns, preferences) from successful builds
    and stores them in ContextualMemory.
    """
    
    def __init__(self, project_root: Path, contextual_memory: ContextualMemory, ai_interface: Any):
        self.project_root = project_root
        self.memory = contextual_memory
        self.ai = ai_interface
        self.ai_interface = ai_interface  # Alias for test compatibility
        
    def harvest(self, project_type: str, tech_stack: List[str]):
        """
        Scan project files and extract insights using AI.
        """
        print("[HARVESTER] Starting knowledge harvest...")
        
        # 1. Gather meaningful source code
        # We don't want to read everything, just key files that likely contain patterns
        key_files = self._find_key_files()
        if not key_files:
            print("[HARVESTER] No key files found to harvest.")
            return
            
        source_code_snippet = ""
        for file_path in key_files:
            try:
                content = file_path.read_text(encoding='utf-8')
                # Truncate very large files
                if len(content) > 5000:
                    content = content[:5000] + "...(truncated)"
                
                rel_path = file_path.relative_to(self.project_root)
                source_code_snippet += f"\n--- File: {rel_path} ---\n{content}\n"
            except Exception as e:
                print(f"[HARVESTER] Failed to read {file_path}: {e}")
                
        if not source_code_snippet:
            return

        # 2. Invoke AI to extract memories
        try:
            # Construct manual prompt inputs since this isn't a standard workflow agent
            prompt_template = (Path(__file__).parent.parent / "agents" / "knowledge_harvester_prompt.txt").read_text(encoding='utf-8')
            
            # Safe formatting
            system_prompt = prompt_template.replace("{project_type}", project_type)\
                                           .replace("{tech_stack}", ", ".join(tech_stack))\
                                           .replace("{source_code}", source_code_snippet)
            
            # Helper to allow both {curly} braces in prompt and format replacement
            # Actual implementation in WorkflowManager handles this better, 
            # here we do a simple replace for specific placeholders keys.
            
            response = self.ai.call_model(
                system_prompt=system_prompt,
                user_message="Analyze the code and extract memories.",
                model="google/gemini-2.0-flash-001", # Good, fast model for analysis
                provider="openrouter",
                max_tokens=4000,
                temperature=0.3,
                agent_name="knowledge_harvester"
            )
            
            content = response.get('content', '')
            self._process_ai_response(content)
            
        except Exception as e:
            print(f"[HARVESTER] Harvest failed: {e}")

    def _find_key_files(self) -> List[Path]:
        """Find representative files to analyze"""
        candidates = []
        
        # Priority list of interesting files
        patterns = [
            "app/page.tsx", "app/layout.tsx", "src/App.tsx", # Frontend entry
            "backend/main.py", "app.py", "server.js",        # Backend entry
            "*.config.js", "*.config.ts", "*.config.py",     # Configs
            "requirements.txt", "package.json",              # Deps
            "Dockerfile", "docker-compose.yml"               # Infra
        ]
        
        for p in patterns:
            found = list(self.project_root.glob(p))
            # recursive search for some
            if not found:
                found = list(self.project_root.glob(f"**/{p}"))
            candidates.extend(found)
            
        # Deduplicate and limit
        unique_files = list(set(candidates))
        return unique_files[:5] # Limit to top 5 files to save tokens

    def _process_ai_response(self, content: str):
        """Parse JSON response and store memories"""
        try:
            # Clean markdown code blocks if present
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
                
            data = json.loads(content)
            memories = data.get("memories", [])
            
            count = 0
            for mem in memories:
                self.memory.add_memory(
                    content=mem.get("content"),
                    type=mem.get("type", "pattern"),
                    tags=mem.get("tags", []),
                    context=mem.get("context", {})
                )
                count += 1
                
            print(f"[HARVESTER] Successfully harvested {count} new memories.")
            
        except json.JSONDecodeError:
            print(f"[HARVESTER] Failed to parse AI response as JSON: {content[:100]}...")
        except Exception as e:
            print(f"[HARVESTER] Error processing memories: {e}")
