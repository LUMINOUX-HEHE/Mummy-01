#!/usr/bin/env python3
"""Script to fix the syntax error in workflow_manager.py"""

# Read the file
with open('mummy/workflow_manager.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Find the problematic section and fix it
old_section = """        truncated_patterns = [
            r'```[\\w+-]*\\nFile:[^\\n]*\\n[\\s\\S]{1,50}(self, content: str, project_root: Path = None) -> List[str]:
        \"\"\"Extract and materialize files from direct file operations."""

new_section = """        truncated_patterns = [
            r'```[\\w+-]*\\nFile:[^\\n]*\\n[\\s\\S]{1,50}$',  # Incomplete block at end
            r'File:[^\\n]+\\n```[\\w+-]*$',  # File marker but no content
            r'```[\\w+-]*\\n[\\s\\S]{1,100}$',  # Very short block at end
        ]
        
        for trunc_pat in truncated_patterns:
            if re.search(trunc_pat, content):
                print(f\"[MANAGER] WARNING: Detected potentially truncated content (pattern: {trunc_pat})\")
        
        # CRITICAL: Validate that files were extracted
        if not materialized and raise_on_empty:
            # Check if content has any code blocks at all
            has_code_blocks = bool(re.search(r'```[\\w+-]*\\n', content))
            if has_code_blocks:
                error_msg = (
                    f\"FILE EXTRACTION FAILURE: Phase {phase.value} produced code blocks but \"
                    f\"NO files were extracted! This usually means the AI output format doesn't \"
                    f\"match the expected File: marker pattern. Check the AI response format.\"
                )
                print(f\"[MANAGER] ERROR: {error_msg}\")
                print(f\"[MANAGER] Pattern results: {pattern_results}\")
                # Log the content for debugging
                self._log_extraction_failure(phase, content, pattern_results)
                raise WorkflowException(error_msg)
            else:
                print(f\"[MANAGER] WARNING: Phase {phase.value} produced no code blocks\")
        
        # Log pattern results for successful extraction
        if materialized:
            self._log_pattern_results(phase, pattern_results, len(materialized))
        
        print(f\"[MANAGER] Materialized {len(materialized)} files from phase {phase.value}\")
        print(f\"[MANAGER] Pattern match results: {pattern_results}\")
        return materialized
    
    def _materialize_direct_operations(self, content: str, project_root: Path = None) -> List[str]:
        \"\"\"Extract and materialize files from direct file operations."""

content = content.replace(old_section, new_section)

# Write the file back
with open('mummy/workflow_manager.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Done!")
