"""
MUMMY CLI Interface
Command-line interface for the Multi-Agent Autonomous Software Factory

Features vibe-coding-style live file generation display,
showing each file being created one-by-one like modern AI coding platforms.
"""

import click
from pathlib import Path
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.panel import Panel
from rich.markdown import Markdown
import json
import sys
import io
import re
from datetime import datetime
from typing import List, Dict, Any

# Set UTF-8 encoding for Windows compatibility
if sys.platform == 'win32':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Use the deprecated WorkflowManager for now as the new WorkflowOrchestrator
# requires explicit phase registration which is not yet implemented in the CLI
# TODO: Enable new orchestrator once phase registration is properly implemented
_USE_NEW_ORCHESTRATOR = False

if _USE_NEW_ORCHESTRATOR:
    try:
        from mummy.core.workflow_orchestrator import WorkflowOrchestrator, WorkflowConfig, PhaseConfig, PhaseContext, PhasePriority
        from mummy.core.types import WorkflowState
    except ImportError:
        _USE_NEW_ORCHESTRATOR = False
        # Fallback to deprecated WorkflowManager (for backward compatibility)
        try:
            from mummy.workflow_manager import WorkflowManager
        except ImportError:
            from workflow_manager import WorkflowManager
else:
    # Use deprecated WorkflowManager
    try:
        from mummy.workflow_manager import WorkflowManager
    except ImportError:
        from workflow_manager import WorkflowManager

# Initialize file generation tracker for live output
try:
    from mummy.core.file_generation_tracker import get_tracker, reset_tracker
except ImportError:
    try:
        from core.file_generation_tracker import get_tracker, reset_tracker
    except ImportError:
        get_tracker = None
        reset_tracker = None

console = Console(force_terminal=True, legacy_windows=False)

# Command history (EC-CLI-002)
_command_history: List[Dict[str, Any]] = []
_history_file = Path.home() / ".mummy_history"


def _load_command_history():
    """Load command history from file"""
    global _command_history
    if _history_file.exists():
        try:
            with open(_history_file, 'r') as f:
                _command_history = json.load(f)
        except (json.JSONDecodeError, IOError):
            _command_history = []


def _save_command_history():
    """Save command history to file"""
    try:
        with open(_history_file, 'w') as f:
            json.dump(_command_history[-100:], f, indent=2)  # Keep last 100 commands
    except IOError:
        pass


def _add_to_history(command: str, args: Dict[str, Any], result: str):
    """Add command to history"""
    _command_history.append({
        "timestamp": datetime.now().isoformat(),
        "command": command,
        "args": args,
        "result": result
    })
    _save_command_history()


def validate_project_name(name: str) -> bool:
    """Validate project name (EC-CLI-001)"""
    if not name:
        return False
    # Check for valid characters (alphanumeric, hyphens, underscores)
    if not re.match(r'^[a-zA-Z0-9_-]+$', name):
        return False
    # Check length
    if len(name) < 2 or len(name) > 50:
        return False
    # Check for reserved names
    reserved = ['con', 'prn', 'aux', 'nul', 'com1', 'com2', 'com3', 'com4', 
                'com5', 'com6', 'com7', 'com8', 'com9', 'lpt1', 'lpt2', 
                'lpt3', 'lpt4', 'lpt5', 'lpt6', 'lpt7', 'lpt8', 'lpt9']
    if name.lower() in reserved:
        return False
    return True


def validate_prompt(prompt: str) -> bool:
    """Validate user prompt (EC-CLI-001)"""
    if not prompt or not prompt.strip():
        return False
    # Check minimum length
    if len(prompt.strip()) < 10:
        return False
    # Check maximum length
    if len(prompt) > 10000:
        return False
    return True


def _list_templates():
    """List all available templates"""
    try:
        from .core.template_manager import TemplateManager
        template_manager = TemplateManager()
        templates = template_manager.list_templates()
        
        if not templates:
            console.print("[yellow]No templates found.[/yellow]")
            return
        
        console.print(Panel.fit(
            "[bold cyan]Available Starter Templates[/bold cyan]",
            title="MUMMY Templates",
            border_style="cyan"
        ))
        
        for template in templates:
            tech_stack = template.get('tech_stack', {})
            features = template.get('features', [])
            
            console.print(f"\n[bold green]{template['name']}[/bold green]")
            console.print(f"  [dim]{template.get('description', 'No description')}[/dim]")
            console.print(f"  [cyan]Type:[/cyan] {template.get('template_type', 'unknown')}")
            console.print(f"  [cyan]Framework:[/cyan] {tech_stack.get('frontend_framework', 'N/A')}")
            console.print(f"  [cyan]TypeScript:[/cyan] {'Yes' if tech_stack.get('use_typescript') else 'No'}")
            if features:
                console.print(f"  [cyan]Features:[/cyan] {', '.join(features[:5])}")
        
        console.print("\n[dim]Use with: mummy create my-app -p \"description\" -t template-name[/dim]")
        
    except Exception as e:
        console.print(f"[red]Failed to list templates: {e}[/red]")


# Load history on module import
_load_command_history()


@click.group()
@click.version_option(version="0.1.0")
def cli():
    """MUMMY - Multi-Agent Autonomous Software Factory
    
    Transform natural language prompts into complete, tested software projects.
    """
    pass


@cli.command()
@click.argument('project_name')
@click.option('--prompt', '-p', required=True, help='Natural language project description')
@click.option('--output', '-o', default='.', help='Output directory')
@click.option('--template', '-t', default=None, help='Pre-approved starter template to use')
@click.option('--frontend-template', '-ft', default=None, help='Frontend starter template for fullstack projects')
@click.option('--backend-template', '-bt', default=None, help='Backend starter template for fullstack projects')
@click.option('--list-templates', is_flag=True, help='List available templates and exit')
@click.option('--force', '-', is_flag=True, help='Overwrite existing project without prompting')
def create(project_name, prompt, output, template, frontend_template, backend_template, list_templates, force):
    """Create a new software project from a natural language prompt
    
    Examples:
        mummy create my-app -p "Build a React dashboard"
        mummy create my-app -p "Build a React dashboard" -t react-typescript-starter
        mummy create --list-templates
    """
    
    # Handle --list-templates flag
    if list_templates:
        _list_templates()
        return
    
    # Validate project name (EC-CLI-001)
    if not validate_project_name(project_name):
        console.print("[red]Invalid project name. Use only alphanumeric characters, hyphens, and underscores (2-50 characters).[/red]")
        console.print("[yellow]Reserved names (Windows): con, prn, aux, nul, com1-9, lpt1-9[/yellow]")
        _add_to_history("create", {"project_name": project_name, "prompt": prompt[:50]}, "FAILED: Invalid project name")
        return
    
    # Validate prompt (EC-CLI-001)
    if not validate_prompt(prompt):
        console.print("[red]Invalid prompt. Please provide a more detailed description (10-10000 characters).[/red]")
        _add_to_history("create", {"project_name": project_name, "prompt": prompt[:50]}, "FAILED: Invalid prompt")
        return
    
    console.print(Panel.fit(
        f"[bold cyan]Creating project:[/bold cyan] {project_name}\n"
        f"[bold]Prompt:[/bold] {prompt}" +
        (f"\n[bold]Template:[/bold] {template}" if template else "") +
        (f"\n[bold]Frontend Template:[/bold] {frontend_template}" if frontend_template else "") +
        (f"\n[bold]Backend Template:[/bold] {backend_template}" if backend_template else ""),
        title="MUMMY",
        border_style="cyan"
    ))
    
    # Create project directory
    project_path = Path(output) / project_name
    
    if project_path.exists():
        if not force and not click.confirm(f"Project {project_name} already exists. Overwrite?"):
            console.print("[yellow]Aborted.[/yellow]")
            _add_to_history("create", {"project_name": project_name, "prompt": prompt[:50]}, "CANCELLED: Project exists")
            return
    
    project_path.mkdir(parents=True, exist_ok=True)
    
    # Apply template if specified
    from .core.template_manager import TemplateManager
    template_manager = TemplateManager()
    
    try:
        variables = {
            "PROJECT_NAME": project_name,
            "PROJECT_DESCRIPTION": prompt[:100],
            "YEAR": str(datetime.now().year)
        }
        
        if frontend_template and backend_template:
            # Check if both templates exist
            if not template_manager.get_template(frontend_template):
                console.print(f"[red]Frontend template not found: {frontend_template}[/red]")
                return
            if not template_manager.get_template(backend_template):
                console.print(f"[red]Backend template not found: {backend_template}[/red]")
                return
                
            console.print(f"[cyan]Applying fullstack templates '{frontend_template}' and '{backend_template}'...[/cyan]")
            template_result = template_manager.apply_fullstack_templates(
                frontend_template, backend_template, project_path, variables
            )
            console.print("[green]Fullstack templates applied successfully[/green]")
            
        elif template:
            # Check if template exists
            template_metadata = template_manager.get_template(template)
            if not template_metadata:
                console.print(f"[red]Template not found: {template}[/red]")
                console.print("[yellow]Use 'mummy create --list-templates' to see available templates[/yellow]")
                _add_to_history("create", {"project_name": project_name, "prompt": prompt[:50], "template": template}, "FAILED: Template not found")
                return
            
            # Apply template
            console.print(f"[cyan]Applying template '{template}'...[/cyan]")
            template_result = template_manager.apply_template(template, project_path, variables)
            console.print(f"[green]Template applied: {len(template_result['files_created'])} files created[/green]")
            
    except Exception as e:
        console.print(f"[red]Failed to apply template: {e}[/red]")
        _add_to_history("create", {"project_name": project_name, "prompt": prompt[:50], "template": template or f"{frontend_template}+{backend_template}"}, f"FAILED: {str(e)}")
        return
    
    # Initialize orchestrator
    try:
        if _USE_NEW_ORCHESTRATOR:
            # Use the new optimized WorkflowOrchestrator
            config = WorkflowConfig(
                max_parallel_phases=4,
                enable_parallel_execution=True,
                enable_checkpointing=True,
                enable_progress_tracking=True
            )
            orchestrator = WorkflowOrchestrator(config)
        else:
            # Fallback to deprecated WorkflowManager
            orchestrator = WorkflowManager(project_root=str(project_path))
    except Exception as e:
        console.print(f"[red]Failed to initialize workflow orchestrator: {e}[/red]")
        _add_to_history("create", {"project_name": project_name, "prompt": prompt[:50]}, f"FAILED: {str(e)}")
        return
    
    # Initialize file generation tracker for vibe-coding-style live output
    tracker = None
    if reset_tracker and get_tracker:
        try:
            reset_tracker()  # Fresh tracker for each project
            tracker = get_tracker(
                use_rich=True,
                show_preview=True,
                preview_lines=3
            )
        except Exception:
            pass
    
    # Start live generation display (no Progress spinner - it swallows tracker output)
    if tracker:
        try:
            tracker.start_generation(project_name)
        except Exception:
            pass
    else:
        console.print(f"[cyan]Building project [bold]{project_name}[/bold]...[/cyan]")
    
    try:
        if _USE_NEW_ORCHESTRATOR:
            # Use the new optimized workflow orchestrator
            # Create phase context
            context = PhaseContext(
                workflow_id=project_name,
                project_root=project_path,
                artifacts_path=project_path / ".artifacts",
                config={"prompt": prompt, "template": template, 
                       "frontend_template": frontend_template, "backend_template": backend_template},
                inputs={"prompt": prompt}
            )
            # Execute workflow with all phases
            result = orchestrator.execute_workflow(
                workflow_id=project_name,
                states=[
                    WorkflowState.PLANNING,
                    WorkflowState.ARCHITECTURE,
                    WorkflowState.DESIGN_RESEARCH,
                    WorkflowState.BACKEND_CODING,
                    WorkflowState.FRONTEND_CODING,
                    WorkflowState.CODE_VALIDATION,
                    WorkflowState.TESTING,
                    WorkflowState.VERIFICATION
                ],
                context=context
            )
            # Convert result format to match expected output
            # Extract actual error message from phase_results
            actual_error = "Unknown error"
            if result.get('phase_results'):
                for phase in result.get('phase_results', []):
                    if not phase.get('success') and phase.get('error'):
                        actual_error = phase.get('error', 'Unknown error')
                        break
            result = {
                'status': 'SUCCESS' if result.get('success', False) else 'FAILED',
                'fix_iterations': result.get('phases_failed', 0),
                'state_history': result.get('phase_results', []),
                'error': actual_error
            }
        else:
            # Use deprecated WorkflowManager
            result = orchestrator.orchestrate(
                prompt, 
                template_name=template,
                frontend_template=frontend_template,
                backend_template=backend_template
            )
    except Exception as e:
        console.print(f"[red]Error during orchestration: {e}[/red]")
        _add_to_history("create", {"project_name": project_name, "prompt": prompt[:50]}, f"FAILED: {str(e)}")
        return
    
    # Display results
    if result['status'] == 'SUCCESS':
        # Show generation summary from tracker
        if tracker:
            try:
                tracker.end_generation()
                stats = tracker.get_stats()
                files_generated = stats.get('total_files', 0)
                gen_time = stats.get('generation_time', 0)
            except Exception:
                files_generated = 0
                gen_time = 0
        else:
            files_generated = 0
            gen_time = 0
        
        success_text = (
            "[green][OK] Project created successfully![/green]\n\n"
            f"[bold]Location:[/bold] {project_path}\n"
            f"[bold]Fix Iterations:[/bold] {result.get('fix_iterations', 0)}\n"
            f"[bold]State History:[/bold] {len(result.get('state_history', []))} transitions"
        )
        if files_generated > 0:
            success_text += f"\n[bold]Files Generated:[/bold] {files_generated}"
        if gen_time > 0:
            success_text += f"\n[bold]Generation Time:[/bold] {gen_time:.1f}s"
        
        console.print(Panel(
            success_text,
            title="Success",
            border_style="green"
        ))
        
        console.print("\n[cyan]Next steps:[/cyan]")
        console.print(f"  cd {project_name}")
        if template and 'react' in template.lower():
            console.print("  npm install")
            console.print("  npm run dev")
        console.print(f"  mummy report {project_name} --format markdown")
        
        _add_to_history("create", {"project_name": project_name, "prompt": prompt[:50], "template": template}, "SUCCESS")
    else:
        console.print(Panel(
            "[red][X] Project creation failed[/red]\n\n"
            f"[bold]Error:[/bold] {result.get('error', 'Unknown')}\n"
            f"[bold]Final State:[/bold] {result.get('state', 'Unknown')}",
            title="Failed",
            border_style="red"
        ))
        
        _add_to_history("create", {"project_name": project_name, "prompt": prompt[:50]}, f"FAILED: {result.get('error', 'Unknown')}")


@cli.command()
@click.argument('project_path')
def resume(project_path):
    """Resume a paused or failed project"""
    
    project_path = Path(project_path)
    
    if not project_path.exists():
        console.print(f"[red]Project not found: {project_path}[/red]")
        return
    
    console.print(Panel.fit(
        f"[bold cyan]Resuming project:[/bold cyan] {project_path.name}",
        title="MUMMY Resume",
        border_style="cyan"
    ))
    
    # Initialize orchestrator
    try:
        if _USE_NEW_ORCHESTRATOR:
            config = WorkflowConfig(
                max_parallel_phases=4,
                enable_parallel_execution=True,
                enable_checkpointing=True,
                enable_progress_tracking=True
            )
            orchestrator = WorkflowOrchestrator(config)
        else:
            orchestrator = WorkflowManager(project_root=str(project_path))
    except Exception as e:
        console.print(f"[red]Failed to initialize workflow orchestrator: {e}[/red]")
        return
    
    # Check if checkpoint exists
    if _USE_NEW_ORCHESTRATOR:
        # New orchestrator stores checkpoints differently
        checkpoint_path = project_path / ".mummy" / "checkpoints" / f"{project_path.name}.json"
        checkpoint = None
        if checkpoint_path.exists():
            import json
            try:
                with open(checkpoint_path, 'r') as f:
                    checkpoint = json.load(f)
            except:
                pass
    else:
        checkpoint = orchestrator.load_checkpoint()
    if checkpoint is None:
        console.print("[yellow]No checkpoint found. Starting new workflow...[/yellow]")
        console.print("[red]Resume requires a checkpoint. Use 'create' command for new projects.[/red]")
        return
    
    # Display checkpoint info
    console.print("\n[cyan]Checkpoint found:[/cyan]")
    console.print(f"  [bold]State:[/bold] {checkpoint.get('state', 'Unknown')}")
    console.print(f"  [bold]Timestamp:[/bold] {checkpoint.get('timestamp', 'Unknown')}")
    console.print(f"  [bold]Fix Iterations:[/bold] {checkpoint.get('current_fix_iteration', 0)}")
    
    # Confirm resume
    if not click.confirm("\nResume from this checkpoint?"):
        console.print("[yellow]Resume cancelled.[/yellow]")
        return
    
    # Run resume with progress indicator
    phases = [
        "Resuming", "Executing Remaining Phases", "Verification"
    ]
    
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        task = progress.add_task("[cyan]Resuming workflow...", total=len(phases))
        
        try:
            if _USE_NEW_ORCHESTRATOR:
                # New orchestrator: resume from checkpoint by executing remaining phases
                completed_states = checkpoint.get('completed_states', [])
                remaining_states = [s for s in [
                    WorkflowState.PLANNING,
                    WorkflowState.ARCHITECTURE,
                    WorkflowState.DESIGN_RESEARCH,
                    WorkflowState.BACKEND_CODING,
                    WorkflowState.FRONTEND_CODING,
                    WorkflowState.CODE_VALIDATION,
                    WorkflowState.TESTING,
                    WorkflowState.VERIFICATION
                ] if s.value not in completed_states]
                
                if remaining_states:
                    context = PhaseContext(
                        workflow_id=project_path.name,
                        project_root=project_path,
                        artifacts_path=project_path / ".artifacts",
                        config={"resume": True, "checkpoint": checkpoint},
                        inputs={}
                    )
                    result = orchestrator.execute_workflow(
                        workflow_id=project_path.name,
                        states=remaining_states,
                        context=context
                    )
                    result = {
                        'status': 'SUCCESS' if result.get('success', False) else 'FAILED',
                        'fix_iterations': result.get('phases_failed', 0),
                        'state_history': result.get('phase_results', []),
                        'error': result.get('failed_states', [])
                    }
                else:
                    result = {'status': 'SUCCESS', 'fix_iterations': 0, 'state_history': []}
            else:
                # Deprecated WorkflowManager
                result = orchestrator.resume_from_checkpoint()
            progress.update(task, completed=len(phases))
        except Exception as e:
            console.print(f"[red]Error during resume: {e}[/red]")
            return
    
    # Display results
    if result['status'] == 'SUCCESS':
        console.print(Panel(
            "[green][OK] Project resumed successfully![/green]\n\n"
            f"[bold]Location:[/bold] {project_path}\n"
            f"[bold]Fix Iterations:[/bold] {result.get('fix_iterations', 0)}\n"
            f"[bold]State History:[/bold] {len(result.get('state_history', []))} transitions",
            title="Success",
            border_style="green"
        ))
    else:
        console.print(Panel(
            "[red][X] Project resume failed[/red]\n\n"
            f"[bold]Error:[/bold] {result.get('error', 'Unknown')}\n"
            f"[bold]Final State:[/bold] {result.get('state', 'Unknown')}",
            title="Failed",
            border_style="red"
        ))


@cli.command()
@click.argument('project_path')
def verify(project_path):
    """Verify an existing project"""
    
    project_path = Path(project_path)
    
    if not project_path.exists():
        console.print(f"[red]Project not found: {project_path}[/red]")
        return
    
    console.print(f"[cyan]Verifying project:[/cyan] {project_path}\n")
    
    from artifact_manager import ArtifactManager
    
    manager = ArtifactManager(project_path)
    
    # Run verification checks
    checks = [
        ("Architecture frozen", lambda: manager.artifact_exists("architecture/FROZEN.lock")),
        ("Architecture valid", lambda: manager.verify_architecture_freeze()),
        ("Code manifest exists", lambda: manager.artifact_exists("coding/FILE_MANIFEST.json")),
        ("All files exist", lambda: manager.validate_file_manifest()),
        ("Tests completed", lambda: manager.artifact_exists("testing/TEST_REPORT.md")),
        ("Verification complete", lambda: manager.artifact_exists("verification/VERIFICATION_REPORT.md"))
    ]
    
    passed = 0
    for check_name, check_func in checks:
        try:
            result = check_func()
            status = '[OK]' if result else '[X]'
            color = 'green' if result else 'red'
            console.print(f"  {status} [{color}]{check_name}[/{color}]")
            if result:
                passed += 1
        except Exception as e:
            console.print(f"  [X] [red]{check_name}[/red] (error: {e})")
    
    console.print(f"\n[cyan]Results:[/cyan] {passed}/{len(checks)} checks passed")


@cli.command()
@click.argument('project_path')
@click.option('--format', default='json', type=click.Choice(['json', 'markdown']), help='Output format')
def report(project_path, format):
    """Generate project report"""
    
    project_path = Path(project_path)
    
    if not project_path.exists():
        console.print(f"[red]Project not found: {project_path}[/red]")
        _add_to_history("report", {"project_path": str(project_path)}, "FAILED: Project not found")
        return
    
    console.print(f"[cyan]Generating {format} report for:[/cyan] {project_path}\n")
    
    from artifact_manager import ArtifactManager
    
    manager = ArtifactManager(project_path)
    
    # Collect report data
    report_data = {
        "project_path": str(project_path),
        "artifacts": {}
    }
    
    # Read key artifacts
    artifacts_to_read = [
        "planning/PROJECT_PLAN.md",
        "architecture/ARCHITECTURE.md",
        "testing/TEST_REPORT.md",
        "verification/VERIFICATION_REPORT.md"
    ]
    
    for artifact in artifacts_to_read:
        try:
            content = manager.read_artifact(artifact)
            artifact_key = artifact.replace("/", "_").replace(".md", "")
            report_data["artifacts"][artifact_key] = content
        except Exception:
            pass
    
    # Output report
    if format == 'json':
        console.print(json.dumps(report_data, indent=2))
    else:
        # Markdown format
        md = f"# Project Report: {project_path.name}\n\n"
        md += f"**Location:** {project_path}\n\n"
        
        for key, content in report_data["artifacts"].items():
            md += f"## {key.replace('_', ' ').title()}\n\n"
            md += f"{content}\n\n---\n\n"
        
        console.print(Markdown(md))
    
    _add_to_history("report", {"project_path": str(project_path), "format": format}, "SUCCESS")


@cli.command()
@click.option('--limit', '-l', default=10, help='Number of recent commands to show')
def history(limit):
    """Show command history (EC-CLI-002)"""
    
    if not _command_history:
        console.print("[yellow]No command history found.[/yellow]")
        return
    
    console.print(f"[cyan]Command History (last {min(limit, len(_command_history))} commands):[/cyan]\n")
    
    for entry in reversed(_command_history[-limit:]):
        timestamp = entry.get('timestamp', 'Unknown')
        command = entry.get('command', 'Unknown')
        args = entry.get('args', {})
        result = entry.get('result', 'Unknown')
        
        console.print(f"[dim]{timestamp}[/dim]")
        console.print(f"  [bold]Command:[/bold] {command}")
        if args:
            console.print(f"  [bold]Args:[/bold] {args}")
        console.print(f"  [bold]Result:[/bold] {result}")
        console.print()
    
    _add_to_history("history", {"limit": limit}, "SUCCESS")


@cli.group()
def template():
    """Manage starter templates"""
    pass


@template.command('list')
def template_list():
    """List all available templates"""
    _list_templates()


@template.command('info')
@click.argument('template_name')
def template_info(template_name):
    """Show detailed information about a template"""
    try:
        from .core.template_manager import TemplateManager
        template_manager = TemplateManager()
        metadata = template_manager.get_template(template_name)
        
        if not metadata:
            console.print(f"[red]Template not found: {template_name}[/red]")
            return
        
        console.print(Panel.fit(
            f"[bold cyan]{metadata.name}[/bold cyan]\n"
            f"[dim]{metadata.description}[/dim]",
            title="Template Info",
            border_style="cyan"
        ))
        
        console.print(f"\n[bold]Type:[/bold] {metadata.template_type.value}")
        console.print(f"[bold]Version:[/bold] {metadata.version}")
        console.print(f"[bold]Author:[/bold] {metadata.author}")
        console.print(f"[bold]Created:[/bold] {metadata.created_at}")
        
        console.print("\n[bold]Tech Stack:[/bold]")
        console.print(f"  Framework: {metadata.frontend_framework}")
        console.print(f"  CSS: {metadata.css_framework}")
        console.print(f"  TypeScript: {'Yes' if metadata.use_typescript else 'No'}")
        console.print(f"  Backend: {'Yes' if metadata.has_backend else 'No'}")
        console.print(f"  Database: {'Yes' if metadata.has_database else 'No'}")
        
        if metadata.features:
            console.print("\n[bold]Features:[/bold]")
            for feature in metadata.features:
                console.print(f"  • {feature}")
        
        if metadata.tags:
            console.print(f"\n[bold]Tags:[/bold] {', '.join(metadata.tags)}")
        
        console.print(f"\n[bold]Files:[/bold] {metadata.file_count} files, {metadata.directory_count} directories")
        
    except Exception as e:
        console.print(f"[red]Failed to get template info: {e}[/red]")


@template.command('create')
@click.argument('project_path')
@click.argument('template_name')
@click.option('--description', '-d', default='', help='Template description')
def template_create(project_path, template_name, description):
    """Create a new template from an existing project"""
    try:
        from .core.template_manager import TemplateManager, TemplateType
        template_manager = TemplateManager()
        
        project_dir = Path(project_path)
        if not project_dir.exists():
            console.print(f"[red]Project directory not found: {project_path}[/red]")
            return
        
        # Detect template type from project
        tech_stack = template_manager._detect_tech_stack_from_project(project_dir)
        framework = tech_stack.get('frontend_framework', 'vanilla')
        
        # Map framework to template type
        type_map = {
            'react': TemplateType.REACT_TYPESCRIPT if tech_stack.get('use_typescript') else TemplateType.REACT_JAVASCRIPT,
            'nextjs': TemplateType.NEXTJS_TYPESCRIPT if tech_stack.get('use_typescript') else TemplateType.NEXTJS_JAVASCRIPT,
            'vue': TemplateType.VUE_TYPESCRIPT if tech_stack.get('use_typescript') else TemplateType.VUE_JAVASCRIPT,
            'angular': TemplateType.ANGULAR,
            'vanilla': TemplateType.VANILLA,
        }
        template_type = type_map.get(framework, TemplateType.CUSTOM)
        
        console.print(f"[cyan]Creating template '{template_name}' from {project_path}...[/cyan]")
        
        metadata = template_manager.create_template_from_project(
            project_dir,
            template_name,
            template_type,
            description or f"Template created from {project_dir.name}",
            "User"
        )
        
        console.print(Panel(
            "[green]Template created successfully![/green]\n\n"
            f"[bold]Name:[/bold] {metadata.name}\n"
            f"[bold]Type:[/bold] {metadata.template_type.value}\n"
            f"[bold]Files:[/bold] {metadata.file_count}\n"
            f"[bold]Location:[/bold] {template_manager.USER_TEMPLATES_DIR / template_name}",
            title="Template Created",
            border_style="green"
        ))
        
    except Exception as e:
        console.print(f"[red]Failed to create template: {e}[/red]")


@template.command('delete')
@click.argument('template_name')
@click.option('--force', '-', is_flag=True, help='Force deletion without confirmation')
def template_delete(template_name, force):
    """Delete a user template"""
    try:
        from .core.template_manager import TemplateManager
        template_manager = TemplateManager()
        
        # Check if template exists
        metadata = template_manager.get_template(template_name)
        if not metadata:
            console.print(f"[red]Template not found: {template_name}[/red]")
            return
        
        # Check if it's a user template
        template_path = template_manager.USER_TEMPLATES_DIR / template_name
        if not template_path.exists():
            console.print(f"[red]Cannot delete built-in template: {template_name}[/red]")
            return
        
        if not force:
            if not click.confirm(f"Are you sure you want to delete template '{template_name}'?"):
                console.print("[yellow]Cancelled.[/yellow]")
                return
        
        if template_manager.delete_template(template_name):
            console.print(f"[green]Template '{template_name}' deleted successfully.[/green]")
        else:
            console.print(f"[red]Failed to delete template: {template_name}[/red]")
        
    except Exception as e:
        console.print(f"[red]Failed to delete template: {e}[/red]")


@cli.command()
@click.option('--config', '-c', default=None, help='Path to config file (default: mummy/config.yaml)')
def validate(config):
    """Validate configuration and environment variables (EC-CE-001, EC-CE-002)"""
    
    console.print("[cyan]Validating MUMMY configuration...[/cyan]\n")
    
    # Validate configuration file
    if config is None:
        config = Path(__file__).parent / "config.yaml"
    else:
        config = Path(config)
    
    try:
        from config_validator import validate_config_file, validate_environment
        
        is_valid, errors, warnings = validate_config_file(str(config))
        
        if is_valid:
            console.print("[green]✓ Configuration file is valid[/green]")
        else:
            console.print("[red]✗ Configuration file has errors:[/red]")
            for error in errors:
                console.print(f"  [red]- {error}[/red]")
        
        if warnings:
            console.print("\n[yellow]Warnings:[/yellow]")
            for warning in warnings:
                console.print(f"  [yellow]- {warning}[/yellow]")
        
        # Validate environment variables
        console.print("\n[cyan]Validating environment variables...[/cyan]\n")
        
        env_valid, env_errors, env_warnings = validate_environment()
        
        if env_valid:
            console.print("[green]✓ Environment variables are valid[/green]")
        else:
            console.print("[red]✗ Environment variables have errors:[/red]")
            for error in env_errors:
                console.print(f"  [red]- {error}[/red]")
        
        if env_warnings:
            console.print("\n[yellow]Environment warnings:[/yellow]")
            for warning in env_warnings:
                console.print(f"  [yellow]- {warning}[/yellow]")
        
        # Overall result
        overall_valid = is_valid and env_valid
        if overall_valid:
            console.print("\n[green]All validations passed![/green]")
            _add_to_history("validate", {"config": str(config)}, "SUCCESS")
        else:
            console.print("\n[red]Validation failed. Please fix the errors above.[/red]")
            _add_to_history("validate", {"config": str(config)}, "FAILED")
    
    except ImportError:
        console.print("[red]Configuration validator module not found.[/red]")
        _add_to_history("validate", {"config": str(config)}, "FAILED: Module not found")


if __name__ == '__main__':
    cli()
