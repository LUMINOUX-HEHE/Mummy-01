#!/usr/bin/env python3
"""Script to fix all _log_extraction_failure methods in workflow_manager.py"""

# Read the file
with open('mummy/workflow_manager.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace all old signatures with new signature
old_sig = 'def _log_extraction_failure(self, phase, content: str):'
new_sig = 'def _log_extraction_failure(self, phase, content: str, pattern_results: dict = None):'

# Count replacements
count = content.count(old_sig)
print(f"Found {count} old signatures to replace")

# Replace all occurrences
content = content.replace(old_sig, new_sig)

# Also need to add import json and the pattern_results section
old_body = '''        log_content = f"""FILE EXTRACTION FAILURE LOG
Phase: {phase.value}
Timestamp: {datetime.now().isoformat()}
Content Length: {len(content)} characters

First 2000 characters of content:'''

new_body = '''        import json
        log_content = f"""FILE EXTRACTION FAILURE LOG
Phase: {phase.value}
Timestamp: {datetime.now().isoformat()}
Content Length: {len(content)} characters

Pattern Match Results:
{json.dumps(pattern_results, indent=2) if pattern_results else 'N/A'}

First 2000 characters of content:'''

count2 = content.count(old_body)
print(f"Found {count2} old bodies to replace")
content = content.replace(old_body, new_body)

# Write the file back
with open('mummy/workflow_manager.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Done!")
