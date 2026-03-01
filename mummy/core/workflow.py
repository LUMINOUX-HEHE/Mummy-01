"""
Workflow Engine for MUMMY
Production-grade workflow orchestration with parallel execution, async support, and comprehensive error handling
"""

from __future__ import annotations

import asyncio
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, TypeVar, Generic
import threading

from .types import (
    WorkflowState, Result, PhaseResult, WorkflowMetrics,
    WorkflowResult, ProgressUpdate, ProgressCallback,
    WorkflowException
)

# Re-export WorkflowException for backward compatibility
__all__ = ['WorkflowException']
from .logging import get_logger, LogCategory
from .cache import get_cache


T = TypeVar('T')


class PhasePriority(Enum):
    """Priority levels for workflow phases"""
    CRITICAL = 0
    HIGH = 1
    MEDIUM = 2
    LOW = 3


@dataclass
class PhaseConfig:
    """Configuration for a workflow phase"""
    name: str
    state: WorkflowState
    priority: PhasePriority
    timeout_seconds: int
    max_retries: int
    retry_delay_seconds: float
    required_artifacts: List[str] = field(default_factory=list)
    can_parallelize: bool = False
    parallel_dependencies: List[str] = field(default_factory=list)


@dataclass
class PhaseContext:
    """Context passed to phase execution"""
    workflow_id: str
    project_root: Path
    artifacts_path: Path
    config: Dict[str, Any]
    inputs: Dict[str, Any]
    metadata: Dict[str, Any] = field(default_factory=dict)


class PhaseExecutor(ABC, Generic[T]):
    """Abstract base class for phase executors"""
    
    def __init__(self, config: PhaseConfig):
        self.config = config
        self._logger = get_logger()
        self._cache = get_cache()
    
    @abstractmethod
    async def execute(self, context: PhaseContext) -> Result[T]:
        """Execute the phase with given context"""
        pass
    
    @abstractmethod
    def validate_output(self, output: T, context: PhaseContext) -> Result[bool]:
        """Validate the phase output"""
        pass
    
    async def _execute_with_retry(
        self,
        func: Callable[[], Any],
        context: PhaseContext
    ) -> Result[Any]:
        """Execute function with retry logic"""
        last_exception = None
        
        for attempt in range(self.config.max_retries):
            try:
                start_time = time.perf_counter()
                result = await func() if asyncio.iscoroutinefunction(func) else func()
                duration = time.perf_counter() - start_time
                
                self._logger.debug(
                    LogCategory.WORKFLOW,
                    f"Phase {self.config.name} completed in {duration:.3f}s (attempt {attempt + 1})",
                    phase=self.config.name,
                    attempt=attempt + 1,
                    duration=duration
                )
                
                return Result.success(result)
                
            except Exception as e:
                last_exception = e
                if attempt < self.config.max_retries - 1:
                    self._logger.warning(
                        LogCategory.WORKFLOW,
                        f"Phase {self.config.name} failed (attempt {attempt + 1}/{self.config.max_retries}): {e}",
                        phase=self.config.name,
                        attempt=attempt + 1,
                        error=str(e)
                    )
                    await asyncio.sleep(self.config.retry_delay_seconds)
                else:
                    self._logger.error(
                        LogCategory.WORKFLOW,
                        f"Phase {self.config.name} failed after {self.config.max_retries} attempts",
                        phase=self.config.name,
                        error=str(e)
                    )
        
        return Result.failure(f"Phase {self.config.name} failed: {str(last_exception)}")


class WorkflowEngine:
    """
    Production-grade workflow engine with parallel execution, async support,
    comprehensive error handling, and progress tracking
    """
    
    # Phase configurations
    PHASES: Dict[WorkflowState, PhaseConfig] = {
        WorkflowState.PLANNING: PhaseConfig(
            name="planning",
            state=WorkflowState.PLANNING,
            priority=PhasePriority.CRITICAL,
            timeout_seconds=300,
            max_retries=2,
            retry_delay_seconds=5.0,
            required_artifacts=["planning/PROJECT_PLAN.md"],
            can_parallelize=False
        ),
        WorkflowState.ARCHITECTURE: PhaseConfig(
            name="architecture",
            state=WorkflowState.ARCHITECTURE,
            priority=PhasePriority.CRITICAL,
            timeout_seconds=600,
            max_retries=2,
            retry_delay_seconds=5.0,
            required_artifacts=["architecture/ARCHITECTURE.md", "architecture/FROZEN.lock"],
            can_parallelize=False
        ),
        WorkflowState.DESIGN_RESEARCH: PhaseConfig(
            name="design_research",
            state=WorkflowState.DESIGN_RESEARCH,
            priority=PhasePriority.HIGH,
            timeout_seconds=600,
            max_retries=2,
            retry_delay_seconds=5.0,
            required_artifacts=["design/DESIGN_RESEARCH.md"],
            can_parallelize=False
        ),
        WorkflowState.BACKEND_CODING: PhaseConfig(
            name="backend_coding",
            state=WorkflowState.BACKEND_CODING,
            priority=PhasePriority.HIGH,
            timeout_seconds=1200,
            max_retries=2,
            retry_delay_seconds=5.0,
            required_artifacts=["coding/BACKEND_MANIFEST.json"],
            can_parallelize=True,
            parallel_dependencies=["architecture"]
        ),
        WorkflowState.FRONTEND_CODING: PhaseConfig(
            name="frontend_coding",
            state=WorkflowState.FRONTEND_CODING,
            priority=PhasePriority.HIGH,
            timeout_seconds=1200,
            max_retries=2,
            retry_delay_seconds=5.0,
            required_artifacts=["coding/FRONTEND_MANIFEST.json"],
            can_parallelize=True,
            parallel_dependencies=["design_research"]
        ),
        WorkflowState.CODE_VALIDATION: PhaseConfig(
            name="code_validation",
            state=WorkflowState.CODE_VALIDATION,
            priority=PhasePriority.HIGH,
            timeout_seconds=300,
            max_retries=2,
            retry_delay_seconds=5.0,
            required_artifacts=["validation/CODE_VALIDATION_REPORT.md"],
            can_parallelize=False
        ),
        WorkflowState.TESTING: PhaseConfig(
            name="testing",
            state=WorkflowState.TESTING,
            priority=PhasePriority.HIGH,
            timeout_seconds=600,
            max_retries=2,
            retry_delay_seconds=5.0,
            required_artifacts=["testing/TEST_REPORT.md"],
            can_parallelize=False
        ),
        WorkflowState.VERIFICATION: PhaseConfig(
            name="verification",
            state=WorkflowState.VERIFICATION,
            priority=PhasePriority.MEDIUM,
            timeout_seconds=300,
            max_retries=1,
            retry_delay_seconds=5.0,
            required_artifacts=["verification/VERIFICATION.md"],
            can_parallelize=False
        ),
    }
    
    def __init__(
        self,
        workflow_id: str,
        project_root: Path,
        config: Dict[str, Any],
        progress_callback: Optional[ProgressCallback] = None,
        enable_parallel: bool = True
    ):
        """
        Initialize workflow engine
        
        Args:
            workflow_id: Unique workflow identifier
            project_root: Root directory for the project
            config: Configuration dictionary
            progress_callback: Optional callback for progress updates
            enable_parallel: Whether to enable parallel phase execution
        """
        self.workflow_id = workflow_id
        self.project_root = Path(project_root)
        self.artifacts_path = self.project_root / ".artifacts"
        self.config = config
        self.progress_callback = progress_callback
        self.enable_parallel = enable_parallel
        
        self._logger = get_logger()
        self._cache = get_cache()
        
        # Thread-safe state management
        self._state_lock = threading.RLock()
        self._current_state = WorkflowState.IDLE
        self._state_history: List[Dict[str, Any]] = []
        
        # Phase executors registry
        self._executors: Dict[WorkflowState, PhaseExecutor] = {}
        
        # Metrics collection
        self._metrics = WorkflowMetrics()
        self._metrics.start_time = datetime.now()
        
        # Cancellation support
        self._cancelled = False
        self._cancellation_lock = threading.Lock()
        
        # Project scope detection
        self._project_scope: Dict[str, bool] = {
            'needs_backend': True,
            'needs_frontend': True,
            'needs_database': True
        }
        
        self._logger.info(
            LogCategory.WORKFLOW,
            f"Workflow engine initialized: {workflow_id}",
            workflow_id=workflow_id,
            project_root=str(project_root)
        )
    
    def register_executor(self, state: WorkflowState, executor: PhaseExecutor) -> None:
        """Register a phase executor for a workflow state"""
        with self._state_lock:
            self._executors[state] = executor
            self._logger.debug(
                LogCategory.WORKFLOW,
                f"Registered executor for state: {state.value}",
                state=state.value
            )
    
    def set_project_scope(self, scope: Dict[str, bool]) -> None:
        """Set the project scope (frontend-only, backend-only, full-stack)"""
        with self._state_lock:
            self._project_scope = scope.copy()
            self._logger.info(
                LogCategory.WORKFLOW,
                f"Project scope set: {scope}",
                scope=scope
            )
    
    def get_current_state(self) -> WorkflowState:
        """Get current workflow state"""
        with self._state_lock:
            return self._current_state
    
    def _transition_state(self, new_state: WorkflowState) -> None:
        """Transition to a new workflow state"""
        with self._state_lock:
            old_state = self._current_state
            self._current_state = new_state
            
            # Record state transition
            transition = {
                'from': old_state.value,
                'to': new_state.value,
                'timestamp': datetime.now().isoformat()
            }
            self._state_history.append(transition)
            
            self._logger.info(
                LogCategory.WORKFLOW,
                f"State transition: {old_state.value} -> {new_state.value}",
                from_state=old_state.value,
                to_state=new_state.value
            )
            
            # Send progress update
            if self.progress_callback:
                self._send_progress_update(new_state)
    
    def _send_progress_update(self, current_state: WorkflowState) -> None:
        """Send progress update via callback"""
        if not self.progress_callback:
            return
        
        # Calculate overall progress
        all_states = list(WorkflowState)
        current_index = all_states.index(current_state)
        overall_progress = current_index / len(all_states)
        
        update = ProgressUpdate(
            workflow_id=self.workflow_id,
            current_phase=current_state,
            phase_progress=0.0,
            overall_progress=overall_progress,
            message=f"Executing phase: {current_state.value}",
            timestamp=datetime.now()
        )
        
        try:
            self.progress_callback(update)
        except Exception as e:
            self._logger.warning(
                LogCategory.WORKFLOW,
                f"Progress callback failed: {e}",
                error=str(e)
            )
    
    def _get_execution_order(self) -> List[PhaseConfig]:
        """
        Get the optimal execution order for phases
        
        Returns:
            List of phase configs in execution order
        """
        # Filter phases based on project scope
        phases_to_execute = []
        
        for state, phase_config in self.PHASES.items():
            # Skip backend phases if not needed
            if state in [WorkflowState.BACKEND_CODING] and not self._project_scope['needs_backend']:
                continue
            
            # Skip frontend phases if not needed
            if state in [WorkflowState.DESIGN_RESEARCH, 
                       WorkflowState.FRONTEND_CODING] and not self._project_scope['needs_frontend']:
                continue
            
            phases_to_execute.append(phase_config)
        
        # Sort by priority
        phases_to_execute.sort(key=lambda p: p.priority.value)
        
        return phases_to_execute
    
    def _can_execute_parallel(self, phases: List[PhaseConfig]) -> List[List[PhaseConfig]]:
        """
        Group phases that can be executed in parallel
        
        Args:
            phases: List of phases to execute
            
        Returns:
            List of phase groups (each group can be executed in parallel)
            
        Raises:
            WorkflowException: If circular dependencies or invalid state names are detected
        """
        if not self.enable_parallel:
            return [[p] for p in phases]
        
        # EDGE CASE FIX: Detect circular dependencies before execution
        self._validate_dependencies(phases)
        
        groups = []
        current_group = []
        completed_states: Set[WorkflowState] = set()
        
        for phase in phases:
            # Check if dependencies are met - EDGE CASE FIX: Handle invalid state names
            try:
                dep_states = [
                    self._state_from_name(dep) 
                    for dep in phase.parallel_dependencies
                ]
            except ValueError as e:
                self._logger.error(
                    LogCategory.WORKFLOW,
                    f"Invalid dependency in phase '{phase.name}': {e}",
                    phase=phase.name,
                    dependencies=phase.parallel_dependencies
                )
                raise WorkflowException(
                    f"Invalid dependency reference in phase '{phase.name}': {e}. "
                    f"Dependencies: {phase.parallel_dependencies}"
                ) from e
            
            deps_met = all(
                dep_state in completed_states
                for dep_state in dep_states
            )
            
            if deps_met and phase.can_parallelize:
                current_group.append(phase)
            else:
                # Start new group
                if current_group:
                    groups.append(current_group)
                    current_group = []
                groups.append([phase])
                completed_states.add(phase.state)
        
        if current_group:
            groups.append(current_group)
        
        return groups
    
    def _validate_dependencies(self, phases: List[PhaseConfig]) -> None:
        """
        Validate phase dependencies for circular references and invalid state names.
        
        EDGE CASE FIX: Detect circular dependencies that could cause deadlock.
        
        Args:
            phases: List of phases to validate
            
        Raises:
            WorkflowException: If circular dependencies are detected
        """
        # Build dependency graph
        phase_by_name: Dict[str, PhaseConfig] = {}
        for phase in phases:
            phase_by_name[phase.name] = phase
        
        # Check for circular dependencies using DFS
        visited: Set[str] = set()
        rec_stack: Set[str] = set()
        
        def has_cycle(phase_name: str) -> bool:
            """Check if there's a cycle starting from phase_name"""
            visited.add(phase_name)
            rec_stack.add(phase_name)
            
            phase = phase_by_name.get(phase_name)
            if phase:
                for dep in phase.parallel_dependencies:
                    # Validate state name exists
                    try:
                        self._state_from_name(dep)
                    except ValueError:
                        raise WorkflowException(
                            f"Invalid dependency state '{dep}' in phase '{phase_name}'. "
                            f"Valid states: {[s.value for s in WorkflowState]}"
                        )
                    
                    if dep not in visited:
                        if has_cycle(dep):
                            return True
                    elif dep in rec_stack:
                        # Found a cycle!
                        self._logger.error(
                            LogCategory.WORKFLOW,
                            f"Circular dependency detected: {phase_name} -> {dep}",
                            phase=phase_name,
                            circular_dep=dep
                        )
                        return True
            
            rec_stack.remove(phase_name)
            return False
        
        for phase in phases:
            if phase.name not in visited:
                if has_cycle(phase.name):
                    raise WorkflowException(
                        f"Circular dependency detected in workflow phases. "
                        f"This would cause a deadlock during parallel execution. "
                        f"Phase: {phase.name}"
                    )
    
    def _state_from_name(self, name: str) -> WorkflowState:
        """Get WorkflowState from string name"""
        for state in WorkflowState:
            if state.value == name:
                return state
        raise ValueError(f"Unknown workflow state: {name}")
    
    async def execute_phase(
        self,
        phase_config: PhaseConfig,
        context: PhaseContext
    ) -> Result[PhaseResult]:
        """
        Execute a single phase
        
        Args:
            phase_config: Configuration for the phase
            context: Execution context
            
        Returns:
            Result containing phase result or error
        """
        # Check if cancelled
        if self._is_cancelled():
            return Result.failure("Workflow cancelled")
        
        # Transition to phase state
        self._transition_state(phase_config.state)
        
        # Get executor
        executor = self._executors.get(phase_config.state)
        if not executor:
            return Result.failure(f"No executor registered for phase: {phase_config.name}")
        
        # Execute with timeout
        try:
            start_time = time.perf_counter()
            
            # Execute phase
            result = await asyncio.wait_for(
                executor.execute(context),
                timeout=phase_config.timeout_seconds
            )
            
            duration = time.perf_counter() - start_time
            
            if result.is_failure:
                return Result.failure(result.error)
            
            # Validate output
            validation_result = await executor.validate_output(result.value, context)
            if validation_result.is_failure:
                return Result.failure(f"Phase validation failed: {validation_result.error}")
            
            # Create phase result
            phase_result = PhaseResult(
                phase_name=phase_config.name,
                success=True,
                duration_seconds=duration,
                artifacts_created=phase_config.required_artifacts,
                retry_count=0
            )
            
            # Update metrics
            self._update_metrics(phase_config.name, duration, True)
            
            self._logger.info(
                LogCategory.WORKFLOW,
                f"Phase {phase_config.name} completed successfully in {duration:.3f}s",
                phase=phase_config.name,
                duration=duration
            )
            
            return Result.success(phase_result)
            
        except asyncio.TimeoutError:
            duration = time.perf_counter() - start_time
            self._update_metrics(phase_config.name, duration, False)
            
            return Result.failure(f"Phase {phase_config.name} timed out after {duration:.3f}s")
            
        except Exception as e:
            duration = time.perf_counter() - start_time
            self._update_metrics(phase_config.name, duration, False)
            
            self._logger.error(
                LogCategory.WORKFLOW,
                f"Phase {phase_config.name} failed with exception: {e}",
                phase=phase_config.name,
                error=str(e)
            )
            
            return Result.failure(f"Phase {phase_config.name} failed: {str(e)}")
    
    async def execute_parallel_group(
        self,
        phases: List[PhaseConfig],
        context: PhaseContext
    ) -> List[Result[PhaseResult]]:
        """
        Execute a group of phases in parallel
        
        Args:
            phases: List of phases to execute in parallel
            context: Execution context
            
        Returns:
            List of results for each phase
        """
        if len(phases) == 1:
            result = await self.execute_phase(phases[0], context)
            return [result]
        
        self._logger.info(
            LogCategory.WORKFLOW,
            f"Executing {len(phases)} phases in parallel: {[p.name for p in phases]}",
            phases=[p.name for p in phases]
        )
        
        # Execute phases in parallel
        tasks = [
            self.execute_phase(phase, context)
            for phase in phases
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Handle exceptions
        processed_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                processed_results.append(Result.failure(str(result)))
            else:
                processed_results.append(result)
        
        return processed_results
    
    async def run(self, initial_context: Optional[PhaseContext] = None) -> WorkflowResult:
        """
        Run the complete workflow
        
        Args:
            initial_context: Optional initial context for the workflow
            
        Returns:
            WorkflowResult with final status and metrics
        """
        if initial_context is None:
            initial_context = PhaseContext(
                workflow_id=self.workflow_id,
                project_root=self.project_root,
                artifacts_path=self.artifacts_path,
                config=self.config,
                inputs={}
            )
        
        try:
            # Get execution order
            phases = self._get_execution_order()
            
            # Group for parallel execution
            phase_groups = self._can_execute_parallel(phases)
            
            self._logger.info(
                LogCategory.WORKFLOW,
                f"Starting workflow with {len(phases)} phases in {len(phase_groups)} groups",
                total_phases=len(phases),
                total_groups=len(phase_groups)
            )
            
            # Execute each group
            for group_index, group in enumerate(phase_groups):
                if self._is_cancelled():
                    break
                
                self._logger.info(
                    LogCategory.WORKFLOW,
                    f"Executing group {group_index + 1}/{len(phase_groups)}",
                    group=group_index + 1,
                    total_groups=len(phase_groups)
                )
                
                # Execute group (parallel or sequential)
                results = await self.execute_parallel_group(group, initial_context)
                
                # Check for failures
                for result in results:
                    if result.is_failure:
                        self._logger.error(
                            LogCategory.WORKFLOW,
                            f"Phase failed: {result.error}",
                            error=result.error
                        )
                        return self._generate_failure_result(result.error)
            
            # Workflow completed successfully
            self._metrics.end_time = datetime.now()
            self._transition_state(WorkflowState.COMPLETE)
            
            return self._generate_success_result()
            
        except Exception as e:
            self._metrics.end_time = datetime.now()
            self._transition_state(WorkflowState.FAILED)
            
            self._logger.critical(
                LogCategory.WORKFLOW,
                f"Workflow failed with exception: {e}",
                error=str(e)
            )
            
            return self._generate_failure_result(str(e))
    
    def cancel(self) -> None:
        """Cancel the workflow"""
        with self._cancellation_lock:
            self._cancelled = True
            self._logger.warning(
                LogCategory.WORKFLOW,
                "Workflow cancellation requested",
                workflow_id=self.workflow_id
            )
    
    def _is_cancelled(self) -> bool:
        """Check if workflow is cancelled"""
        with self._cancellation_lock:
            return self._cancelled
    
    def _update_metrics(self, phase_name: str, duration: float, success: bool) -> None:
        """Update workflow metrics"""
        with self._state_lock:
            if phase_name not in self._metrics.phase_durations:
                self._metrics.phase_durations[phase_name] = []
            self._metrics.phase_durations[phase_name].append(duration)
            
            if phase_name not in self._metrics.error_counts:
                self._metrics.error_counts[phase_name] = 0
            
            if not success:
                self._metrics.error_counts[phase_name] += 1
    
    def _generate_success_result(self) -> WorkflowResult:
        """Generate success workflow result"""
        return WorkflowResult(
            status=WorkflowState.COMPLETE,
            project_root=self.project_root,
            fix_iterations=0,
            state_history=self._state_history,
            metrics=self._metrics,
            error=None
        )
    
    def _generate_failure_result(self, error: str) -> WorkflowResult:
        """Generate failure workflow result"""
        return WorkflowResult(
            status=WorkflowState.FAILED,
            project_root=self.project_root,
            fix_iterations=0,
            state_history=self._state_history,
            metrics=self._metrics,
            error=error
        )
    
    def get_metrics(self) -> WorkflowMetrics:
        """Get current workflow metrics"""
        return self._metrics
    
    def get_state_history(self) -> List[Dict[str, Any]]:
        """Get state transition history"""
        with self._state_lock:
            return self._state_history.copy()


__all__ = [
    'WorkflowEngine',
    'PhaseExecutor',
    'PhaseConfig',
    'PhaseContext',
    'PhasePriority',
]
