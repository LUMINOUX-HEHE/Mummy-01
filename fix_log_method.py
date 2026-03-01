#!/usr/bin/env python3
"""Script to fix the _log_extraction_failure method in workflow_manager.py"""

# Read the file
with open('mummy/workflow_manager.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find the _log_extraction_failure method that's called with pattern_results
# and the _validate_frontend_phase that follows it

# We need to find a unique pattern - let's look for the method definition 
# followed by a call to validate_frontend_phase within about 30 lines

# First find the line with the 3-argument call
call_with_3_args = None
for i, line in enumerate(lines):
    if 'pattern_results)' in line and '_log_extraction_failure' in line:
        call_with_3_args = i
        print(f"Found call with pattern_results at line {i+1}")
        break

if call_with_3_args is None:
    print("ERROR: Could not find the call with pattern_results!")
    exit(1)

# Now find the _log_extraction_failure definition that is closest to this call
# but before it
def_line = None
for i in range(call_with_3_args - 1, -1, -1):
    if 'def _log_extraction_failure(self, phase, content: str):' in lines[i]:
        def_line = i
        print(f"Found definition at line {i+1}")
        break

if def_line is None:
    print("ERROR: Could not find the definition!")
    exit(1)

# Now find the next def after this _log_extraction_failure
next_def_line = None
for i in range(def_line + 1, len(lines)):
    if lines[i].strip().startswith('def '):
        next_def_line = i
        print(f"Next def at line {i+1}: {lines[i].strip()}")
        break

if next_def_line is None:
    print("ERROR: Could not find the next def!")
    exit(1)

# Now replace lines from def_line to next_def_line - 1
# We need to add the new method signature and the _log_pattern_results method

new_content = '''    def _log_extraction_failure(self, phase, content: str, pattern_results: dict = None):
        """Log file extraction failure for debugging"""
        import hashlib
        import json
        
        # Create a hash of the content for tracking
        content_hash = hashlib.md5(content.encode()).hexdigest()[:8]
        
        # Log to artifacts
        log_path = self.project_root / ".artifacts" / "errors" / f"extraction_failure_{phase.value}_{content_hash}.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        log_content = f"""FILE EXTRACTION FAILURE LOG
Phase: {phase.value}
Timestamp: {datetime.now().isoformat()}
Content Length: {len(content)} characters

Pattern Match Results:
{json.dumps(pattern_results, indent=2) if pattern_results else 'N/A'}

First 2000 characters of content:
{content[:2000]}

Last 1000 characters of content:
{content[-1000:]}
"""
        log_path.write_text(log_content, encoding='utf-8')
        print(f"[MANAGER] Extraction failure logged to: {log_path}")
    
    def _log_pattern_results(self, phase, pattern_results: dict, file_count: int):
        """Log which patterns matched vs failed per phase"""
        import json
        
        # Log to artifacts
        log_path = self.project_root / ".artifacts" / "logs" / f"pattern_results_{phase.value}.log"
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        matched_patterns = [k for k, v in pattern_results.items() if v]
        failed_patterns = [k for k, v in pattern_results.items() if not v]
        
        log_content = f"""PATTERN MATCH RESULTS
Phase: {phase.value}
Timestamp: {datetime.now().isoformat()}
Files Extracted: {file_count}

Matched Patterns: {matched_patterns}
Failed Patterns: {failed_patterns}

Full Results:
{json.dumps(pattern_results, indent=2)}
"""
        log_path.write_text(log_content, encoding='utf-8')
        print(f"[MANAGER] Pattern results logged to: {log_path}")
'''

# Replace lines from def_line to next_def_line - 1
new_lines = lines[:def_line] + [new_content + '\n'] + lines[next_def_line:]

# Write the file back
with open('mummy/workflow_manager.py', 'w', encoding='utf-8') as f:
    f.writelines(new_lines)

print("Done!")
