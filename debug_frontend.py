import sys
sys.path.insert(0, 'mummy')
from mummy.workflow_manager import WorkflowManager
from string import Template
import re

# Check the prompt template for missing placeholders
prompt_path = 'mummy/agents/frontend_coding_prompt.txt'
with open(prompt_path, 'r', encoding='utf-8') as f:
    template = f.read()

# Find all placeholders
placeholders = set(re.findall(r'\{(\w+)\}', template))
print('=== Placeholders in frontend_coding_prompt ===')
print(placeholders)

# Check what inputs would be passed for this project
wm = WorkflowManager('coffee-shop')
wm.load_checkpoint()
print('=== Project Scope ===')
print('needs_backend:', wm.project_scope['needs_backend'])
print('needs_frontend:', wm.project_scope['needs_frontend'])

# Check what inputs would be built
architecture = wm.artifact_manager.read_artifact('architecture/ARCHITECTURE.md')
design = wm.artifact_manager.read_artifact('design/DESIGN_SPEC.md')
inputs = {'architecture': architecture, 'design': design}
if wm.project_scope['needs_backend']:
    try:
        api_contract =_manager.read_artifact('coding/API_CON wm.artifactTRACT.json')
        frontend_api_integration = wm.artifact_manager.read_artifact('coding/FRONTEND_API_INTEGRATION.json')
        inputs['api_contract'] = api_contract
        inputs['frontend_api_integration'] = frontend_api_integration
    except Exception as e:
        print('Error loading backend artifacts:', e)

print('=== Inputs keys ===')
print(list(inputs.keys()))
print('=== Missing placeholders ===')
print(placeholders - set(inputs.keys()))
