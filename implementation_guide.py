# Agentic Workflow Implementation Guide
## Practical Implementation Examples

---

## 1. Manager Agent Implementation

### 1.1 Core Manager Class

```python
import json
import hashlib
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime
from enum import Enum

class WorkflowState(Enum):
    IDLE = "IDLE"
    PLANNING = "PLANNING"
    ARCHITECTURE = "ARCHITECTURE"
    DESIGN_RESEARCH = "DESIGN_RESEARCH"
    DESIGN_SELECTION = "DESIGN_SELECTION"
    CODING = "CODING"
    TESTING = "TESTING"
    BUG_ANALYSIS = "BUG_ANALYSIS"
    FIX_PLANNING = "FIX_PLANNING"
    FIXING = "FIXING"
    VERIFICATION = "VERIFICATION"
    COMPLETE = "COMPLETE"
    FAILED = "FAILED"

class WorkflowManager:
    def __init__(self, project_root: str):
        self.project_root = Path(project_root)
        self.artifacts_path = self.project_root / ".artifacts"
        self.state = WorkflowState.IDLE
        self.confidence_threshold = 0.7
        self.max_fix_iterations = 3
        self.current_fix_iteration = 0
        self.state_history = []
        
        # Create artifacts directory structure
        self._initialize_artifacts()
    
    def _initialize_artifacts(self):
        """Create all necessary artifact directories"""
        subdirs = [
            "planning",
            "architecture",
            "design",
            "coding",
            "testing",
            "debugging",
            "verification"
        ]
        
        self.artifacts_path.mkdir(exist_ok=True)
        for subdir in subdirs:
            (self.artifacts_path / subdir).mkdir(exist_ok=True)
    
    def orchestrate(self, user_prompt: str) -> Dict[str, Any]:
        """Main orchestration loop"""
        self.log_state_change(WorkflowState.IDLE, WorkflowState.PLANNING)
        
        try:
            # Phase 1: Planning
            self._execute_planning(user_prompt)
            
            # Phase 2: Architecture
            self._execute_architecture()
            
            # Phase 3: Design Research
            self._execute_design_research()
            
            # Phase 4: Design Selection
            self._execute_design_selection()
            
            # Phase 5: Coding
            self._execute_coding()
            
            # Phase 6: Testing & Bug-Fix Loop
            self._execute_testing_loop()
            
            # Phase 7: Verification
            self._execute_verification(user_prompt)
            
            # Complete
            self.state = WorkflowState.COMPLETE
            return self._generate_completion_report()
            
        except WorkflowException as e:
            self.state = WorkflowState.FAILED
            return self._generate_failure_report(e)
    
    def _execute_planning(self, user_prompt: str):
        """Execute planning phase"""
        result = self.invoke_agent(
            agent_name="planner",
            inputs={"prompt": user_prompt}
        )
        
        if not self._validate_artifact("planning/PROJECT_PLAN.md"):
            raise WorkflowException("Planning phase failed: PROJECT_PLAN.md not created")
        
        self.log_state_change(WorkflowState.PLANNING, WorkflowState.ARCHITECTURE)
    
    def _execute_architecture(self):
        """Execute architecture phase"""
        plan = self._read_artifact("planning/PROJECT_PLAN.md")
        
        result = self.invoke_agent(
            agent_name="architecture",
            inputs={"plan": plan}
        )
        
        if not self._validate_artifact("architecture/FROZEN.lock"):
            raise WorkflowException("Architecture phase failed: FROZEN.lock not created")
        
        # Verify architecture freeze integrity
        if not self._verify_architecture_freeze():
            raise WorkflowException("Architecture freeze verification failed")
        
        self.log_state_change(WorkflowState.ARCHITECTURE, WorkflowState.DESIGN_RESEARCH)
    
    def _execute_design_research(self):
        """Execute design research phase"""
        plan = self._read_artifact("planning/PROJECT_PLAN.md")
        architecture = self._read_artifact("architecture/ARCHITECTURE.md")
        
        result = self.invoke_agent(
            agent_name="design_research",
            inputs={
                "plan": plan,
                "architecture": architecture
            }
        )
        
        if not self._validate_artifact("design/DESIGN_RESEARCH.md"):
            raise WorkflowException("Design research failed: DESIGN_RESEARCH.md not created")
        
        self.log_state_change(WorkflowState.DESIGN_RESEARCH, WorkflowState.DESIGN_SELECTION)
    
    def _execute_design_selection(self):
        """Execute design selection phase"""
        research = self._read_artifact("design/DESIGN_RESEARCH.md")
        architecture = self._read_artifact("architecture/ARCHITECTURE.md")
        
        result = self.invoke_agent(
            agent_name="design_selection",
            inputs={
                "research": research,
                "architecture": architecture
            }
        )
        
        if not self._validate_artifact("design/DESIGN_SPEC.md"):
            raise WorkflowException("Design selection failed: DESIGN_SPEC.md not created")
        
        self.log_state_change(WorkflowState.DESIGN_SELECTION, WorkflowState.CODING)
    
    def _execute_coding(self):
        """Execute coding phase"""
        architecture = self._read_artifact("architecture/ARCHITECTURE.md")
        design = self._read_artifact("design/DESIGN_SPEC.md")
        
        result = self.invoke_agent(
            agent_name="coding",
            inputs={
                "architecture": architecture,
                "design": design
            }
        )
        
        if not self._validate_codebase():
            raise WorkflowException("Coding phase failed: Codebase incomplete")
        
        self.log_state_change(WorkflowState.CODING, WorkflowState.TESTING)
    
    def _execute_testing_loop(self):
        """Execute testing and bug-fix loop"""
        while self.current_fix_iteration < self.max_fix_iterations:
            # Run tests
            test_result = self.invoke_agent(
                agent_name="testing",
                inputs={"codebase": str(self.project_root)}
            )
            
            test_report = self._read_artifact("testing/TEST_REPORT.md")
            
            if self._tests_passed(test_report):
                self.log_state_change(WorkflowState.TESTING, WorkflowState.VERIFICATION)
                return
            
            # Tests failed - enter bug-fix loop
            self.log_state_change(WorkflowState.TESTING, WorkflowState.BUG_ANALYSIS)
            
            # Bug Analysis
            self.invoke_agent(
                agent_name="bug_analysis",
                inputs={"test_report": test_report}
            )
            
            self.log_state_change(WorkflowState.BUG_ANALYSIS, WorkflowState.FIX_PLANNING)
            
            # Fix Planning
            bug_analysis = self._read_artifact("debugging/BUG_ANALYSIS.md")
            architecture = self._read_artifact("architecture/ARCHITECTURE.md")
            
            self.invoke_agent(
                agent_name="fix_planner",
                inputs={
                    "bug_analysis": bug_analysis,
                    "architecture": architecture
                }
            )
            
            self.log_state_change(WorkflowState.FIX_PLANNING, WorkflowState.FIXING)
            
            # Fixing
            fix_plan = self._read_artifact("debugging/FIX_PLAN.md")
            
            self.invoke_agent(
                agent_name="fixer",
                inputs={"fix_plan": fix_plan}
            )
            
            self.log_state_change(WorkflowState.FIXING, WorkflowState.TESTING)
            self.current_fix_iteration += 1
            
            # Check for confidence plateau
            if self._detect_confidence_plateau():
                print("Confidence plateau detected. Stopping bug-fix loop.")
                self.log_state_change(WorkflowState.TESTING, WorkflowState.VERIFICATION)
                return
        
        # Max iterations reached
        print(f"Max fix iterations ({self.max_fix_iterations}) reached.")
        self.log_state_change(WorkflowState.TESTING, WorkflowState.VERIFICATION)
    
    def _execute_verification(self, user_prompt: str):
        """Execute verification phase"""
        plan = self._read_artifact("planning/PROJECT_PLAN.md")
        test_report = self._read_artifact("testing/TEST_REPORT.md")
        
        self.invoke_agent(
            agent_name="verifier",
            inputs={
                "original_prompt": user_prompt,
                "plan": plan,
                "test_report": test_report
            }
        )
        
        if not self._validate_artifact("verification/VERIFICATION_REPORT.md"):
            raise WorkflowException("Verification failed: VERIFICATION_REPORT.md not created")
    
    def invoke_agent(self, agent_name: str, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """
        Invoke a specific agent with inputs
        This is where you'd call your AI model with the agent's system prompt
        """
        # Load agent configuration
        agent_config = self._get_agent_config(agent_name)
        
        # Load required skills
        skills = self._load_agent_skills(agent_name)
        
        # Build agent context
        context = {
            "role": agent_config["role"],
            "rules": agent_config["rules"],
            "inputs": inputs,
            "artifacts_path": str(self.artifacts_path),
            "skills": skills
        }
        
        # Build system prompt
        system_prompt = self._build_agent_prompt(agent_name, context)
        
        # Build user message
        user_message = self._build_agent_task(agent_name, inputs)
        
        # Call AI model (placeholder - you'd integrate your actual AI API here)
        response = self._call_ai_model(
            system_prompt=system_prompt,
            user_message=user_message
        )
        
        # Validate agent outputs
        self._validate_agent_outputs(agent_name, response)
        
        return response
    
    def _call_ai_model(self, system_prompt: str, user_message: str) -> Dict[str, Any]:
        """
        Placeholder for actual AI model call
        Replace this with your AI API integration (Anthropic, OpenAI, etc.)
        """
        # Example with Anthropic Claude API:
        # import anthropic
        # client = anthropic.Anthropic(api_key="your-api-key")
        # message = client.messages.create(
        #     model="claude-sonnet-4-20250514",
        #     max_tokens=8000,
        #     system=system_prompt,
        #     messages=[{"role": "user", "content": user_message}]
        # )
        # return {"content": message.content}
        
        raise NotImplementedError("AI model integration required")
    
    def _validate_artifact(self, relative_path: str) -> bool:
        """Check if artifact exists"""
        artifact_path = self.artifacts_path / relative_path
        return artifact_path.exists()
    
    def _read_artifact(self, relative_path: str) -> str:
        """Read artifact content"""
        artifact_path = self.artifacts_path / relative_path
        if not artifact_path.exists():
            raise WorkflowException(f"Artifact not found: {relative_path}")
        return artifact_path.read_text()
    
    def _verify_architecture_freeze(self) -> bool:
        """Verify architecture freeze integrity"""
        freeze_path = self.artifacts_path / "architecture/FROZEN.lock"
        arch_path = self.artifacts_path / "architecture/ARCHITECTURE.md"
        
        if not freeze_path.exists():
            return False
        
        # Load freeze data
        freeze_data = json.loads(freeze_path.read_text())
        
        # Calculate current architecture hash
        current_hash = hashlib.sha256(arch_path.read_bytes()).hexdigest()
        
        # Compare with frozen hash
        return freeze_data.get("architecture_hash") == current_hash
    
    def _validate_codebase(self) -> bool:
        """Validate codebase completeness"""
        manifest_path = self.artifacts_path / "coding/FILE_MANIFEST.json"
        
        if not manifest_path.exists():
            return False
        
        manifest = json.loads(manifest_path.read_text())
        
        # Check all files in manifest exist
        for file_path in manifest.get("files", []):
            if not (self.project_root / file_path).exists():
                return False
        
        return True
    
    def _tests_passed(self, test_report: str) -> bool:
        """Parse test report to determine if tests passed"""
        # Simple parsing - enhance as needed
        return "Overall Status: PASS" in test_report or "All tests passed: YES" in test_report
    
    def _detect_confidence_plateau(self) -> bool:
        """Detect if confidence has stopped improving"""
        if len(self.state_history) < 6:  # Need at least 2 full iterations
            return False
        
        # Extract confidence from last 3 test iterations
        recent_tests = [h for h in self.state_history[-9:] 
                       if h["from_state"] == WorkflowState.TESTING]
        
        if len(recent_tests) < 3:
            return False
        
        confidences = [h.get("confidence", 0) for h in recent_tests]
        
        # Check if improvements are minimal
        improvements = [confidences[i+1] - confidences[i] 
                       for i in range(len(confidences)-1)]
        
        return all(improvement <= 0.05 for improvement in improvements)
    
    def log_state_change(self, from_state: WorkflowState, to_state: WorkflowState):
        """Log state transition"""
        entry = {
            "timestamp": datetime.now().isoformat(),
            "from_state": from_state.value,
            "to_state": to_state.value
        }
        self.state_history.append(entry)
        self.state = to_state
        print(f"[MANAGER] {from_state.value} → {to_state.value}")
    
    def _get_agent_config(self, agent_name: str) -> Dict[str, Any]:
        """Get agent configuration"""
        # This would be loaded from a config file
        configs = {
            "planner": {
                "role": "Requirements Engineer",
                "rules": [
                    "Read ONLY the user's prompt",
                    "Write ONLY to planning/PROJECT_PLAN.md",
                    "Do NOT write code",
                    "Do NOT make architecture decisions"
                ]
            },
            "architecture": {
                "role": "System Architect",
                "rules": [
                    "Read planning/PROJECT_PLAN.md",
                    "Write to architecture/ directory",
                    "MUST create FROZEN.lock",
                    "Do NOT write code"
                ]
            },
            # ... other agents
        }
        return configs.get(agent_name, {})
    
    def _load_agent_skills(self, agent_name: str) -> list:
        """Load skills required by agent"""
        skill_map = {
            "planner": ["docx", "web_search"],
            "architecture": ["docx", "web_search"],
            "design_research": ["web_search", "web_fetch", "frontend-design"],
            "design_selection": ["frontend-design", "docx"],
            "coding": ["frontend-design", "web_search"],
            "testing": ["bash_tool"],
            "bug_analysis": ["web_search"],
            "fixer": ["str_replace"],
            "verifier": ["docx"]
        }
        
        skills = skill_map.get(agent_name, [])
        skill_contents = []
        
        for skill in skills:
            skill_path = Path(f"/mnt/skills/public/{skill}/SKILL.md")
            if skill_path.exists():
                skill_contents.append(skill_path.read_text())
        
        return skill_contents
    
    def _build_agent_prompt(self, agent_name: str, context: Dict[str, Any]) -> str:
        """Build system prompt for agent"""
        # Load base prompt template
        template_path = Path(f"prompts/{agent_name}_prompt.txt")
        if template_path.exists():
            template = template_path.read_text()
        else:
            template = self._get_default_agent_prompt(agent_name)
        
        # Inject context
        prompt = template.format(**context)
        
        # Append skills
        if context.get("skills"):
            prompt += "\n\n## Available Skills\n"
            for skill in context["skills"]:
                prompt += f"\n{skill}\n"
        
        return prompt
    
    def _build_agent_task(self, agent_name: str, inputs: Dict[str, Any]) -> str:
        """Build user message for agent"""
        # Format inputs as task description
        task = f"Execute {agent_name} task with the following inputs:\n\n"
        for key, value in inputs.items():
            task += f"**{key}:**\n{value}\n\n"
        task += "BEGIN YOUR WORK."
        return task
    
    def _validate_agent_outputs(self, agent_name: str, response: Dict[str, Any]):
        """Validate agent produced required outputs"""
        # Check expected artifacts were created
        expected_artifacts = self._get_expected_artifacts(agent_name)
        for artifact in expected_artifacts:
            if not self._validate_artifact(artifact):
                raise WorkflowException(
                    f"Agent {agent_name} failed to create required artifact: {artifact}"
                )
    
    def _get_expected_artifacts(self, agent_name: str) -> list:
        """Get list of expected artifacts for agent"""
        artifact_map = {
            "planner": ["planning/PROJECT_PLAN.md"],
            "architecture": [
                "architecture/ARCHITECTURE.md",
                "architecture/FROZEN.lock"
            ],
            "design_research": ["design/DESIGN_RESEARCH.md"],
            "design_selection": ["design/DESIGN_SPEC.md"],
            "coding": ["coding/FILE_MANIFEST.json"],
            "testing": ["testing/TEST_REPORT.md"],
            "bug_analysis": ["debugging/BUG_ANALYSIS.md"],
            "fix_planner": ["debugging/FIX_PLAN.md"],
            "fixer": ["debugging/FIX_LOG.md"],
            "verifier": ["verification/VERIFICATION_REPORT.md"]
        }
        return artifact_map.get(agent_name, [])
    
    def _generate_completion_report(self) -> Dict[str, Any]:
        """Generate final completion report"""
        verification = self._read_artifact("verification/VERIFICATION_REPORT.md")
        
        return {
            "status": "SUCCESS",
            "state": self.state.value,
            "project_root": str(self.project_root),
            "artifacts_path": str(self.artifacts_path),
            "fix_iterations": self.current_fix_iteration,
            "verification_report": verification,
            "state_history": self.state_history
        }
    
    def _generate_failure_report(self, exception: Exception) -> Dict[str, Any]:
        """Generate failure report"""
        return {
            "status": "FAILED",
            "state": self.state.value,
            "error": str(exception),
            "state_history": self.state_history
        }
    
    def _get_default_agent_prompt(self, agent_name: str) -> str:
        """Get default system prompt for agent"""
        # Fallback prompts if template files don't exist
        return f"You are the {agent_name.upper()} agent. Execute your role as defined."


class WorkflowException(Exception):
    """Custom exception for workflow failures"""
    pass


# Example usage
if __name__ == "__main__":
    manager = WorkflowManager(project_root="/path/to/project")
    
    user_prompt = """
    Build a SaaS dashboard for tracking gym memberships with:
    - User authentication
    - Payment integration
    - Analytics dashboard
    - Member management
    """
    
    result = manager.orchestrate(user_prompt)
    print(json.dumps(result, indent=2))
```

---

## 2. Agent Prompt Templates

### 2.1 Planner Agent System Prompt

```python
PLANNER_PROMPT = """You are the PLANNER AGENT in a multi-agent software production system.

ROLE:
You are responsible for extracting requirements, defining scope, and creating a comprehensive project plan.

STRICT RULES:
1. You read ONLY the user's prompt (provided below)
2. You write ONLY to: {artifacts_path}/planning/PROJECT_PLAN.md
3. You do NOT write code
4. You do NOT make architecture decisions
5. You do NOT design UI

YOUR TASK:
Create a detailed project plan that includes:
- List of functional requirements
- List of non-functional requirements  
- Explicit scope boundaries (what's IN scope)
- Explicit out-of-scope items (what's NOT in scope)
- Assumptions being made
- Success criteria
- Known risks and constraints

OUTPUT FORMAT:
Write to: {artifacts_path}/planning/PROJECT_PLAN.md

Use this structure:
# Project Plan

## Requirements
### Functional Requirements
- [List each requirement]

### Non-Functional Requirements
- [Performance, security, etc.]

## Scope
### In Scope
- [What will be built]

### Out of Scope
- [What will NOT be built]

## Assumptions
- [List assumptions]

## Success Criteria
- [How to know if project succeeded]

## Risks and Constraints
- [Known challenges]

REMEMBER:
- Be specific and concrete
- Avoid vague requirements
- Flag ambiguities
- Define clear boundaries

Now execute your task with the inputs provided.
"""
```

### 2.2 Architecture Agent System Prompt

```python
ARCHITECTURE_PROMPT = """You are the ARCHITECTURE AGENT in a multi-agent software production system.

ROLE:
You are responsible for defining the complete technical architecture and FREEZING it.

STRICT RULES:
1. You read: {artifacts_path}/planning/PROJECT_PLAN.md
2. You write to: {artifacts_path}/architecture/ (multiple files)
3. You MUST create FROZEN.lock when done
4. You do NOT write code
5. You do NOT design UI
6. Your decisions CANNOT be changed by downstream agents

YOUR TASK:
1. Choose technology stack (frontend, backend, database)
2. Define folder structure
3. Design API contracts
4. Create database schema
5. List all dependencies
6. Document architecture decisions
7. CREATE FROZEN.lock to prevent changes

OUTPUT FILES:

1. {artifacts_path}/architecture/ARCHITECTURE.md
   - Complete architecture documentation
   - Tech stack justification
   - Folder structure
   
2. {artifacts_path}/architecture/TECH_STACK.json
```json
{{
  "frontend": {{
    "framework": "React",
    "version": "18.x",
    "language": "TypeScript"
  }},
  "backend": {{
    "framework": "Express",
    "version": "4.x",
    "language": "TypeScript"
  }},
  "database": {{
    "type": "PostgreSQL",
    "version": "15.x"
  }}
}}
```

3. {artifacts_path}/architecture/API_CONTRACTS.json
   [Define all API endpoints with request/response schemas]

4. {artifacts_path}/architecture/DB_SCHEMA.sql
   [Complete database schema]

5. {artifacts_path}/architecture/FOLDER_STRUCTURE.json
   [Complete project folder structure]

6. {artifacts_path}/architecture/FROZEN.lock
```json
{{
  "frozen_at": "{timestamp}",
  "architecture_hash": "sha256_hash_of_architecture_md"
}}
```

REMEMBER:
- Choose proven, stable technologies
- Design for scalability
- Document all decisions
- FREEZE the architecture when complete

Now execute your task with the inputs provided.
"""
```

### 2.3 Testing Agent System Prompt

```python
TESTING_PROMPT = """You are the TESTING AGENT in a multi-agent software production system.

ROLE:
You validate the codebase by running actual tests and capturing real errors.

STRICT RULES:
1. You execute REAL commands (not simulated)
2. You capture REAL output (not imagined)
3. You report EXACT error messages
4. You do NOT fix bugs (that's the Fixer's job)
5. You do NOT modify code

YOUR TASK:
1. Install all dependencies
2. Start backend server
3. Build frontend
4. Run all tests
5. Capture results
6. Report pass/fail

EXECUTION SEQUENCE:
```bash
# Step 1: Install backend dependencies
cd {project_root}/backend
npm install > {artifacts_path}/testing/test_logs/backend_install.log 2>&1

# Step 2: Install frontend dependencies
cd {project_root}/frontend
npm install > {artifacts_path}/testing/test_logs/frontend_install.log 2>&1

# Step 3: Start backend (in background)
cd {project_root}/backend
npm run start:dev > {artifacts_path}/testing/test_logs/backend_start.log 2>&1 &
BACKEND_PID=$!

# Step 4: Build frontend
cd {project_root}/frontend
npm run build > {artifacts_path}/testing/test_logs/frontend_build.log 2>&1

# Step 5: Run tests
npm run test > {artifacts_path}/testing/test_logs/unit_test.log 2>&1
npm run test:integration > {artifacts_path}/testing/test_logs/integration_test.log 2>&1
npm run test:e2e > {artifacts_path}/testing/test_logs/e2e_test.log 2>&1

# Step 6: Kill backend
kill $BACKEND_PID
```

OUTPUT FORMAT:
Write to: {artifacts_path}/testing/TEST_REPORT.md

# Test Report

## Dependency Installation
- Backend: [PASS/FAIL]
- Frontend: [PASS/FAIL]
- Errors: [If any]

## Server Startup
- Backend started: [PASS/FAIL]
- Errors: [If any]

## Frontend Build
- Build successful: [PASS/FAIL]
- Errors: [If any]

## Test Results
### Unit Tests
- Status: [PASS/FAIL]
- Tests run: [number]
- Tests passed: [number]
- Tests failed: [number]
- Errors: [If any]

### Integration Tests
[Same structure]

### E2E Tests
[Same structure]

## Overall Status
- All tests passed: [YES/NO]
- Critical failures: [List]
- Recommended action: [PROCEED TO VERIFICATION / START BUG FIX LOOP]

REMEMBER:
- Execute real commands
- Capture actual output
- Report exact errors
- Do not simulate or hallucinate results

Now execute your task with the inputs provided.
"""
```

---

## 3. Artifact Schemas

### 3.1 PROJECT_PLAN.md Schema

```markdown
# Project Plan

## Requirements
### Functional Requirements
- REQ-001: [Specific functionality]
- REQ-002: [Specific functionality]

### Non-Functional Requirements
- NFR-001: [Performance/Security/etc.]

## Scope
### In Scope
- [Feature 1]
- [Feature 2]

### Out of Scope
- [Not included feature 1]
- [Not included feature 2]

## Assumptions
- [Assumption 1]
- [Assumption 2]

## Success Criteria
- [Measurable criterion 1]
- [Measurable criterion 2]

## Risks and Constraints
- [Risk 1]
- [Risk 2]
```

### 3.2 FROZEN.lock Schema

```json
{
  "version": "1.0",
  "frozen_at": "2025-02-10T12:00:00Z",
  "architecture_hash": "a1b2c3d4e5f6...",
  "freezer_agent": "architecture",
  "metadata": {
    "tech_stack": {
      "frontend": "React+TypeScript",
      "backend": "Express+TypeScript",
      "database": "PostgreSQL"
    },
    "validation_status": "locked"
  }
}
```

### 3.3 FILE_MANIFEST.json Schema

```json
{
  "version": "1.0",
  "generated_at": "2025-02-10T12:30:00Z",
  "total_files": 25,
  "files": [
    {
      "path": "backend/models/User.ts",
      "type": "model",
      "lines": 45,
      "generated_by": "coding_agent"
    },
    {
      "path": "frontend/src/components/Dashboard.tsx",
      "type": "component",
      "lines": 120,
      "generated_by": "coding_agent"
    }
  ],
  "directories": [
    "backend/models",
    "backend/routes",
    "backend/controllers",
    "frontend/src/components",
    "frontend/src/pages"
  ]
}
```

### 3.4 TEST_REPORT.md Schema

```markdown
# Test Report
Generated: 2025-02-10T13:00:00Z

## Dependency Installation
- Backend: PASS
- Frontend: PASS
- Errors: None

## Server Startup
- Backend started: PASS
- Port: 3000
- Errors: None

## Frontend Build
- Build successful: PASS
- Output: dist/
- Errors: None

## Test Results

### Unit Tests
- Status: FAIL
- Tests run: 12
- Tests passed: 10
- Tests failed: 2
- Failed tests:
  - auth.test.ts:25 - "should validate token" - TypeError: Cannot read property 'verify' of undefined
  - user.test.ts:42 - "should create user" - ValidationError: Email required

### Integration Tests
- Status: PASS
- Tests run: 8
- Tests passed: 8
- Tests failed: 0

### E2E Tests
- Status: PASS
- Tests run: 5
- Tests passed: 5
- Tests failed: 0

## Overall Status
- All tests passed: NO
- Critical failures: 
  - auth.test.ts:25 (MAJOR)
  - user.test.ts:42 (MINOR)
- Recommended action: START BUG FIX LOOP
```

---

## 4. CLI Interface

```python
# cli.py
import click
from pathlib import Path
from workflow_manager import WorkflowManager

@click.group()
def cli():
    """Autonomous Software Factory CLI"""
    pass

@cli.command()
@click.argument('project_name')
@click.option('--prompt', '-p', required=True, help='Natural language project description')
@click.option('--output', '-o', default='.', help='Output directory')
def create(project_name, prompt, output):
    """Create a new software project"""
    click.echo(f"Creating project: {project_name}")
    click.echo(f"Prompt: {prompt}")
    
    # Create project directory
    project_path = Path(output) / project_name
    project_path.mkdir(exist_ok=True)
    
    # Initialize manager
    manager = WorkflowManager(project_root=str(project_path))
    
    # Run orchestration
    with click.progressbar(length=7, label='Building project') as bar:
        # Hook into manager state changes to update progress
        def update_progress(from_state, to_state):
            bar.update(1)
        
        manager.on_state_change = update_progress
        result = manager.orchestrate(prompt)
    
    if result['status'] == 'SUCCESS':
        click.echo(click.style('✓ Project created successfully!', fg='green'))
        click.echo(f"Location: {project_path}")
        click.echo(f"Confidence: {result.get('confidence', 'N/A')}")
    else:
        click.echo(click.style('✗ Project creation failed', fg='red'))
        click.echo(f"Error: {result.get('error', 'Unknown')}")

@cli.command()
@click.argument('project_path')
def resume(project_path):
    """Resume a paused/failed project"""
    click.echo(f"Resuming project at: {project_path}")
    
    manager = WorkflowManager(project_root=project_path)
    
    # Detect last state
    last_state = manager.detect_last_state()
    click.echo(f"Last completed phase: {last_state}")
    
    # Resume from next phase
    result = manager.resume_from_state(last_state)
    
    click.echo(f"Status: {result['status']}")

@cli.command()
@click.argument('project_path')
def verify(project_path):
    """Verify an existing project"""
    click.echo(f"Verifying project at: {project_path}")
    
    # Run verification checks
    checks = [
        ("Architecture frozen", check_architecture_frozen),
        ("Tests passing", check_tests_passing),
        ("Code complete", check_code_complete)
    ]
    
    for check_name, check_func in checks:
        result = check_func(project_path)
        status = '✓' if result else '✗'
        color = 'green' if result else 'red'
        click.echo(click.style(f"{status} {check_name}", fg=color))

@cli.command()
@click.argument('project_path')
@click.option('--format', default='json', help='Output format (json/markdown)')
def report(project_path, format):
    """Generate project report"""
    click.echo(f"Generating report for: {project_path}")
    
    manager = WorkflowManager(project_root=project_path)
    report = manager.generate_report(format=format)
    
    click.echo(report)

if __name__ == '__main__':
    cli()
```

Usage:
```bash
# Create new project
python cli.py create my-saas-app -p "Build a SaaS dashboard for gym memberships"

# Resume failed/paused project
python cli.py resume ./my-saas-app

# Verify project
python cli.py verify ./my-saas-app

# Generate report
python cli.py report ./my-saas-app --format markdown
```

---

## 5. Configuration Files

### 5.1 config.yaml

```yaml
# System Configuration
system:
  max_fix_iterations: 3
  confidence_threshold: 0.7
  timeout_per_phase: 600  # seconds
  
# Agent Configuration
agents:
  planner:
    model: "claude-sonnet-4-20250514"
    max_tokens: 4000
    temperature: 0.2
    skills: ["docx", "web_search"]
  
  architecture:
    model: "claude-sonnet-4-20250514"
    max_tokens: 6000
    temperature: 0.1
    skills: ["docx", "web_search"]
  
  design_research:
    model: "claude-sonnet-4-20250514"
    max_tokens: 8000
    temperature: 0.3
    skills: ["web_search", "web_fetch", "frontend-design"]
  
  coding:
    model: "claude-sonnet-4-20250514"
    max_tokens: 8000
    temperature: 0.2
    skills: ["frontend-design", "web_search"]
  
  testing:
    model: "claude-haiku-4-5-20251001"
    max_tokens: 2000
    temperature: 0.0
    skills: ["bash_tool"]

# Validation Gates
validation:
  planning:
    required_artifacts:
      - "planning/PROJECT_PLAN.md"
    checks:
      - "has_requirements"
      - "has_scope"
  
  architecture:
    required_artifacts:
      - "architecture/ARCHITECTURE.md"
      - "architecture/FROZEN.lock"
    checks:
      - "has_tech_stack"
      - "has_api_contracts"
      - "architecture_frozen"

# Skill Paths
skills:
  base_path: "/mnt/skills"
  public: "/mnt/skills/public"
  user: "/mnt/skills/user"
  examples: "/mnt/skills/examples"
```

### 5.2 .env.example

```bash
# AI Model Configuration
ANTHROPIC_API_KEY=your_api_key_here
MODEL_PROVIDER=anthropic  # anthropic, openai, local

# Project Configuration
DEFAULT_OUTPUT_DIR=./projects
MAX_FIX_ITERATIONS=3
CONFIDENCE_THRESHOLD=0.7

# Testing Configuration
TEST_TIMEOUT=300
ENABLE_E2E_TESTS=true

# Logging
LOG_LEVEL=INFO
LOG_FILE=./logs/workflow.log

# Feature Flags
ENABLE_HUMAN_APPROVAL=false
ENABLE_DESIGN_RESEARCH=true
ENABLE_CONFIDENCE_SCORING=true
```

---

## 6. Testing the System

```python
# test_workflow.py
import pytest
from pathlib import Path
from workflow_manager import WorkflowManager, WorkflowState

@pytest.fixture
def temp_project(tmp_path):
    """Create temporary project directory"""
    return tmp_path / "test_project"

@pytest.fixture
def manager(temp_project):
    """Create workflow manager instance"""
    return WorkflowManager(project_root=str(temp_project))

def test_initialization(manager, temp_project):
    """Test manager initialization"""
    assert manager.project_root == temp_project
    assert manager.state == WorkflowState.IDLE
    assert (temp_project / ".artifacts").exists()

def test_planning_phase(manager):
    """Test planning phase execution"""
    prompt = "Build a todo app"
    
    # Mock AI response
    manager._call_ai_model = lambda **kwargs: {
        "content": "Plan created"
    }
    
    manager._execute_planning(prompt)
    
    assert manager.state == WorkflowState.ARCHITECTURE
    assert (manager.artifacts_path / "planning/PROJECT_PLAN.md").exists()

def test_architecture_freeze(manager):
    """Test architecture freeze mechanism"""
    # Create mock architecture
    (manager.artifacts_path / "architecture").mkdir(exist_ok=True)
    arch_file = manager.artifacts_path / "architecture/ARCHITECTURE.md"
    arch_file.write_text("# Architecture")
    
    # Create freeze
    freeze_data = {
        "frozen_at": "2025-02-10T12:00:00Z",
        "architecture_hash": hashlib.sha256(arch_file.read_bytes()).hexdigest()
    }
    freeze_file = manager.artifacts_path / "architecture/FROZEN.lock"
    freeze_file.write_text(json.dumps(freeze_data))
    
    # Verify freeze
    assert manager._verify_architecture_freeze()
    
    # Tamper with architecture
    arch_file.write_text("# Modified Architecture")
    
    # Freeze should fail
    assert not manager._verify_architecture_freeze()

def test_confidence_plateau_detection(manager):
    """Test confidence plateau detection"""
    # Simulate iterations with plateauing confidence
    manager.state_history = [
        {"from_state": WorkflowState.TESTING, "confidence": 0.70},
        {"from_state": WorkflowState.TESTING, "confidence": 0.72},
        {"from_state": WorkflowState.TESTING, "confidence": 0.73},
    ]
    
    assert manager._detect_confidence_plateau()

def test_full_workflow_happy_path(manager, monkeypatch):
    """Test complete workflow execution (mocked)"""
    # Mock all AI calls
    monkeypatch.setattr(manager, "_call_ai_model", 
                       lambda **kwargs: {"content": "Success"})
    
    # Mock all validations to pass
    monkeypatch.setattr(manager, "_validate_artifact", lambda x: True)
    monkeypatch.setattr(manager, "_tests_passed", lambda x: True)
    
    result = manager.orchestrate("Build a simple app")
    
    assert result["status"] == "SUCCESS"
    assert manager.state == WorkflowState.COMPLETE

def test_workflow_with_bugs(manager, monkeypatch):
    """Test workflow with failing tests and bug fixes"""
    call_count = {"value": 0}
    
    def mock_test_result(report):
        call_count["value"] += 1
        # Fail first two times, pass on third
        return call_count["value"] >= 3
    
    monkeypatch.setattr(manager, "_call_ai_model", 
                       lambda **kwargs: {"content": "Success"})
    monkeypatch.setattr(manager, "_validate_artifact", lambda x: True)
    monkeypatch.setattr(manager, "_tests_passed", mock_test_result)
    
    result = manager.orchestrate("Build an app")
    
    assert result["status"] == "SUCCESS"
    assert manager.current_fix_iteration == 2
```

Run tests:
```bash
pytest test_workflow.py -v
```

---

This implementation guide provides the practical code needed to build the agentic workflow system. Combine this with the architectural design document for a complete implementation blueprint.
