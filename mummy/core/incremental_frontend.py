"""
Incremental Frontend Generator for MUMMY
Generates frontend files one-by-one with validation after each file.

This approach solves:
- Response truncation issues
- Incomplete files
- Syntax errors from large generations
- Missing imports
"""

import json
import re
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime


@dataclass
class FileGenerationResult:
    """Result of generating a single file"""
    path: str
    success: bool
    content: str = ""
    error: str = ""
    validation_errors: List[str] = field(default_factory=list)


@dataclass
class IncrementalGenerationState:
    """State tracking for incremental generation"""
    template_name: str
    project_root: Path
    generated_files: List[str] = field(default_factory=list)
    pending_files: List[str] = field(default_factory=list)
    failed_files: List[str] = field(default_factory=list)
    current_file: Optional[str] = None
    started_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "template_name": self.template_name,
            "project_root": str(self.project_root),
            "generated_files": self.generated_files,
            "pending_files": self.pending_files,
            "failed_files": self.failed_files,
            "current_file": self.current_file,
            "started_at": self.started_at
        }


class IncrementalFrontendGenerator:
    """
    Generates frontend files one at a time with validation.
    
    Benefits:
    - Each file is complete before moving to next
    - Validation catches errors immediately
    - Easy to retry failed files
    - No truncation issues
    - Clear progress tracking
    """
    
    # Default file generation order for React TypeScript projects
    DEFAULT_GENERATION_ORDER = [
        "src/types/index.ts",
        "src/components/ui/Button.tsx",
        "src/components/ui/Input.tsx",
        "src/components/ui/Card.tsx",
        "src/components/ui/Modal.tsx",
        "src/components/ui/index.ts",
        "src/components/layout/Header.tsx",
        "src/components/layout/Footer.tsx",
        "src/components/layout/Sidebar.tsx",
        "src/components/layout/Layout.tsx",
        "src/pages/Home.tsx",
        "src/pages/Login.tsx",
        "src/pages/Register.tsx",
        "src/pages/Dashboard.tsx",
        "src/pages/NotFound.tsx",
        "src/pages/index.ts",
        "src/App.tsx",
        "src/index.css"
    ]
    
    def __init__(
        self,
        project_root: Path,
        ai_interface,
        artifact_manager,
        config: Dict[str, Any],
        skills_manager=None
    ):
        self.project_root = project_root
        self.ai_interface = ai_interface
        self.artifact_manager = artifact_manager
        self.config = config
        self.skills_manager = skills_manager
        self.state: Optional[IncrementalGenerationState] = None
        
        # Load incremental prompt
        prompt_path = Path(__file__).parent.parent / "agents" / "frontend_incremental_prompt.txt"
        if prompt_path.exists():
            self.base_prompt = prompt_path.read_text(encoding='utf-8')
        else:
            self.base_prompt = self._get_default_prompt()
    
    def _get_default_prompt(self) -> str:
        """Default prompt if file not found"""
        return """You are a FRONTEND CODING AGENT generating ONE FILE AT A TIME.

RULES:
1. Generate ONLY the requested file
2. Complete, working code - no placeholders
3. Only import from existing files or node_modules
4. Use TypeScript with proper types

RESPONSE FORMAT:
```typescript
// File: {exact_file_path}
{complete file content}
```
"""
    
    def initialize(
        self,
        template_name: str = "react-minimal-starter",
        generation_order: Optional[List[str]] = None
    ) -> IncrementalGenerationState:
        """
        Initialize incremental generation state.
        
        Args:
            template_name: Name of the template being used
            generation_order: Custom file generation order (optional)
        """
        order = generation_order or self.DEFAULT_GENERATION_ORDER
        
        self.state = IncrementalGenerationState(
            template_name=template_name,
            project_root=self.project_root,
            pending_files=order.copy(),
            generated_files=[],
            failed_files=[]
        )
        
        # Save initial state
        self._save_state()
        
        print(f"[INCREMENTAL] Initialized with {len(order)} files to generate")
        return self.state
    
    def generate_next_file(
        self,
        context: Dict[str, Any]
    ) -> Optional[FileGenerationResult]:
        """
        Generate the next pending file.
        
        Args:
            context: Project context (design, requirements, etc.)
            
        Returns:
            FileGenerationResult or None if no more files
        """
        if not self.state or not self.state.pending_files:
            return None
        
        file_path = self.state.pending_files[0]
        self.state.current_file = file_path
        
        print(f"[INCREMENTAL] Generating: {file_path}")
        
        # Build prompt for this specific file
        system_prompt = self._build_system_prompt(context)
        user_message = self._build_file_request(file_path, context)
        
        # Get agent config
        agent_config = self.config.get('agents', {}).get('frontend_incremental', {})
        if not agent_config:
            agent_config = self.config.get('agents', {}).get('frontend_coding', {})
        
        try:
            # Call AI to generate the file
            response = self.ai_interface.call_model(
                system_prompt=system_prompt,
                user_message=user_message,
                model=agent_config.get('model', 'claude-sonnet-4-20250514'),
                provider=agent_config.get('provider', 'anthropic'),
                max_tokens=4000,  # Single file should be small
                temperature=0.2,
                agent_name="frontend_incremental"
            )
            
            content = response.get('content', '')
            
            # Extract file content from response
            file_content = self._extract_file_content(content, file_path)
            
            if not file_content:
                return FileGenerationResult(
                    path=file_path,
                    success=False,
                    error="Failed to extract file content from response"
                )
            
            # Validate the generated content
            validation_errors = self._validate_file(file_path, file_content)
            
            if validation_errors:
                # Try to fix common issues
                file_content = self._auto_fix_content(file_content, validation_errors)
                validation_errors = self._validate_file(file_path, file_content)
            
            # Write the file
            full_path = self.project_root / file_path
            full_path.parent.mkdir(parents=True, exist_ok=True)
            full_path.write_text(file_content, encoding='utf-8')
            
            # Update state
            self.state.pending_files.remove(file_path)
            self.state.generated_files.append(file_path)
            self.state.current_file = None
            self._save_state()
            
            result = FileGenerationResult(
                path=file_path,
                success=True,
                content=file_content,
                validation_errors=validation_errors
            )
            
            print(f"[INCREMENTAL] ✓ Generated: {file_path} ({len(file_content)} chars)")
            
            return result
            
        except Exception as e:
            # Mark as failed
            self.state.pending_files.remove(file_path)
            self.state.failed_files.append(file_path)
            self.state.current_file = None
            self._save_state()
            
            return FileGenerationResult(
                path=file_path,
                success=False,
                error=str(e)
            )
    
    def generate_all(
        self,
        context: Dict[str, Any],
        max_retries: int = 2
    ) -> Dict[str, Any]:
        """
        Generate all pending files.
        
        Args:
            context: Project context
            max_retries: Max retries for failed files
            
        Returns:
            Summary of generation results
        """
        if not self.state:
            self.initialize()
        
        results = []
        retry_count = 0
        
        while self.state.pending_files:
            result = self.generate_next_file(context)
            if result:
                results.append(result)
                
                if not result.success:
                    print(f"[INCREMENTAL] ✗ Failed: {result.path} - {result.error}")
        
        # Retry failed files
        while self.state.failed_files and retry_count < max_retries:
            retry_count += 1
            print(f"\n[INCREMENTAL] Retry attempt {retry_count} for {len(self.state.failed_files)} failed files")
            
            # Move failed files back to pending
            self.state.pending_files = self.state.failed_files.copy()
            self.state.failed_files = []
            
            while self.state.pending_files:
                result = self.generate_next_file(context)
                if result:
                    results.append(result)
        
        # Generate summary
        summary = {
            "total_files": len(self.DEFAULT_GENERATION_ORDER),
            "generated": len(self.state.generated_files),
            "failed": len(self.state.failed_files),
            "success_rate": len(self.state.generated_files) / len(self.DEFAULT_GENERATION_ORDER) * 100,
            "generated_files": self.state.generated_files,
            "failed_files": self.state.failed_files
        }
        
        print(f"\n[INCREMENTAL] Generation complete: {summary['generated']}/{summary['total_files']} files")
        
        return summary
    
    def _build_system_prompt(self, context: Dict[str, Any]) -> str:
        """Build system prompt with context and skills learning"""
        tech_stack = context.get('tech_stack', {})
        
        prompt = self.base_prompt + f"""

=== CURRENT PROJECT CONTEXT ===
Framework: {tech_stack.get('frontend_framework', 'react')}
TypeScript: {tech_stack.get('use_typescript', True)}
CSS Framework: {tech_stack.get('css_framework', 'custom')}

=== EXISTING FILES ===
{chr(10).join(self.state.generated_files) if self.state else 'None yet'}
"""
        
        # Load and append skills for incremental frontend generation
        if self.skills_manager:
            context_text = f"{tech_stack.get('frontend_framework', 'react')} {tech_stack.get('css_framework', 'custom')} frontend typescript incremental"
            
            # Get skills config from config file
            skills_config = self.config.get('skills', {})
            max_skills = skills_config.get('max_skills_per_agent', 10)
            min_score = skills_config.get('min_score_threshold', 1.0)
            max_content_chars = skills_config.get('max_content_chars', 2000)
            
            skills_content = self.skills_manager.get_agent_skills(
                "frontend_incremental", context_text,
                max_skills=max_skills,
                min_score=min_score,
                max_content_chars=max_content_chars
            )
            if skills_content:
                prompt += f"\n\n{skills_content}"
        
        return prompt
    
    def _build_file_request(self, file_path: str, context: Dict[str, Any]) -> str:
        """Build request for a specific file"""
        
        # Get file-specific instructions
        file_instructions = self._get_file_instructions(file_path, context)
        
        return f"""Generate the following file:

FILE: {file_path}

{file_instructions}

Remember:
- Generate ONLY this file
- Complete, working code
- Proper TypeScript types
- Only import from existing files listed above or node_modules
"""
    
    def _get_file_instructions(self, file_path: str, context: Dict[str, Any]) -> str:
        """Get specific instructions for each file type"""
        
        design = context.get('design', '')[:1000]  # Truncate for context
        
        if 'types/index.ts' in file_path:
            return """Create TypeScript type definitions for:
- User interface
- AuthState interface
- Common API response types
- Component prop types"""
        
        elif 'Button.tsx' in file_path:
            return f"""Create a Button component with:
- Variants: primary, secondary, outline, ghost, danger
- Sizes: sm, md, lg
- Loading state with spinner
- Disabled state
- Use cn() utility for class names

Design reference:
{design}"""
        
        elif 'Input.tsx' in file_path:
            return """Create an Input component with:
- Label support
- Error message display
- Helper text
- Icon support (left/right)
- Disabled state"""
        
        elif 'Card.tsx' in file_path:
            return """Create a Card component with:
- Header, Body, Footer sub-components
- Hover effects
- Shadow variants"""
        
        elif 'Modal.tsx' in file_path:
            return """Create a Modal component with:
- Overlay backdrop
- Close button
- Title support
- Size variants (sm, md, lg)
- Close on overlay click option"""
        
        elif 'Header.tsx' in file_path:
            return """Create a Header component with:
- Logo/brand area
- Navigation links
- Mobile menu toggle
- User menu dropdown area"""
        
        elif 'Footer.tsx' in file_path:
            return """Create a Footer component with:
- Copyright text
- Navigation links
- Social media links area"""
        
        elif 'Sidebar.tsx' in file_path:
            return """Create a Sidebar component with:
- Navigation items with icons
- Collapsible state
- Active item highlighting"""
        
        elif 'Layout.tsx' in file_path:
            return """Create a Layout wrapper component that:
- Combines Header, Sidebar (optional), Footer
- Has main content area
- Supports sidebar toggle"""
        
        elif 'Home.tsx' in file_path:
            return f"""Create a Home page with:
- Hero section with headline and CTA
- Features grid
- Testimonials section
- Call-to-action section

Design reference:
{design}"""
        
        elif 'Login.tsx' in file_path:
            return """Create a Login page with:
- Email/password form
- Remember me checkbox
- Forgot password link
- Social login buttons
- Link to register"""
        
        elif 'Register.tsx' in file_path:
            return """Create a Register page with:
- Name, email, password fields
- Password confirmation
- Terms acceptance checkbox
- Link to login"""
        
        elif 'Dashboard.tsx' in file_path:
            return """Create a Dashboard page with:
- Stats cards grid
- Recent activity list
- Quick actions section
- Uses Layout with sidebar"""
        
        elif 'NotFound.tsx' in file_path:
            return """Create a 404 Not Found page with:
- Large 404 text
- Helpful message
- Link back to home"""
        
        elif 'pages/index.ts' in file_path:
            return """Create barrel export file that exports all page components:
- Home
- Login
- Register
- Dashboard
- NotFound"""
        
        elif 'components/ui/index.ts' in file_path:
            return """Create barrel export file that exports all UI components:
- Button
- Input
- Card
- Modal"""
        
        elif 'App.tsx' in file_path:
            return """Create the main App component with:
- React Router setup
- Routes for all pages
- Protected route wrapper for Dashboard
- 404 catch-all route"""
        
        elif 'index.css' in file_path:
            return f"""Create global CSS with:
- CSS variables for colors, spacing, typography
- Base reset styles
- Button styles for all variants
- Input styles
- Card styles
- Layout styles
- Responsive breakpoints
- Animations (fadeIn, slideUp)

Design reference:
{design}"""
        
        return "Generate this file following best practices."
    
    def _extract_file_content(self, response: str, expected_path: str) -> Optional[str]:
        """Extract file content from AI response"""
        
        # Try to find code block with file marker
        patterns = [
            rf'```(?:typescript|tsx|ts|javascript|jsx|js|css)?\n(?://|/\*|<!--)?\s*File:\s*{re.escape(expected_path)}\s*(?:\*/|-->)?\n([\s\S]*?)```',
            r'```(?:typescript|tsx|ts|javascript|jsx|js|css)?\n([\s\S]*?)```',
        ]
        
        for pattern in patterns:
            match = re.search(pattern, response, re.IGNORECASE)
            if match:
                content = match.group(1).strip()
                # Remove file comment if present at start
                content = re.sub(r'^(?://|/\*|<!--)\s*File:.*?(?:\*/|-->)?\n', '', content)
                return content
        
        return None
    
    def _validate_file(self, file_path: str, content: str) -> List[str]:
        """Validate generated file content"""
        errors = []
        
        # Check for empty content
        if not content or len(content) < 10:
            errors.append("File content is empty or too short")
            return errors
        
        # Check for placeholder comments
        placeholders = ['// TODO', '// ...', '/* ... */', '// rest o', '// add more']
        for placeholder in placeholders:
            if placeholder.lower() in content.lower():
                errors.append(f"Contains placeholder: {placeholder}")
        
        # TypeScript/JavaScript specific checks
        if file_path.endswith(('.ts', '.tsx', '.js', '.jsx')):
            # Check for balanced braces
            if content.count('{') != content.count('}'):
                errors.append("Unbalanced curly braces")
            if content.count('(') != content.count(')'):
                errors.append("Unbalanced parentheses")
            
            # Check for incomplete exports
            if 'export' in content and content.rstrip().endswith('{'):
                errors.append("Incomplete export statement")
        
        # CSS specific checks
        if file_path.endswith('.css'):
            if content.count('{') != content.count('}'):
                errors.append("Unbalanced CSS braces")
        
        return errors
    
    def _auto_fix_content(self, content: str, errors: List[str]) -> str:
        """Attempt to auto-fix common issues"""
        fixed = content
        
        # Fix unbalanced braces by adding missing closing braces
        while fixed.count('{') > fixed.count('}'):
            fixed += '\n}'
        
        while fixed.count('(') > fixed.count(')'):
            fixed += ')'
        
        return fixed
    
    def _save_state(self):
        """Save current state to artifact"""
        if self.state:
            state_path = "coding/INCREMENTAL_STATE.json"
            self.artifact_manager.write_artifact(
                state_path,
                json.dumps(self.state.to_dict(), indent=2)
            )
    
    def load_state(self) -> Optional[IncrementalGenerationState]:
        """Load state from artifact (for resuming)"""
        try:
            state_json = self.artifact_manager.read_artifact("coding/INCREMENTAL_STATE.json")
            data = json.loads(state_json)
            self.state = IncrementalGenerationState(
                template_name=data['template_name'],
                project_root=Path(data['project_root']),
                generated_files=data['generated_files'],
                pending_files=data['pending_files'],
                failed_files=data['failed_files'],
                current_file=data.get('current_file'),
                started_at=data['started_at']
            )
            return self.state
        except Exception:
            return None
