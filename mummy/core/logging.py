"""
Logging Infrastructure for MUMMY
Provides structured, configurable logging with performance tracking and sensitive data sanitization
"""

from __future__ import annotations

import logging
import re
import sys
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Pattern

from .types import WorkflowState, AgentName, ProviderName


# Sensitive data patterns to sanitize in logs
SENSITIVE_PATTERNS: List[tuple[str, str]] = [
    # API Keys and tokens
    (r'(api[_-]?key["\s:=]+)["\']?[\w\-]{20,}["\']?', r'\1[REDACTED]'),
    (r'(token["\s:=]+)["\']?[\w\-\.]{20,}["\']?', r'\1[REDACTED]'),
    (r'(bearer\s+)[\w\-\.]{20,}', r'\1[REDACTED]'),
    (r'(authorization["\s:=]+)["\']?bearer\s+[\w\-\.]+["\']?', r'\1[REDACTED]'),
    (r'(secret[_-]?key["\s:=]+)["\']?[\w\-]{16,}["\']?', r'\1[REDACTED]'),
    (r'(access[_-]?token["\s:=]+)["\']?[\w\-\.]{20,}["\']?', r'\1[REDACTED]'),
    (r'(refresh[_-]?token["\s:=]+)["\']?[\w\-\.]{20,}["\']?', r'\1[REDACTED]'),
    # Passwords
    (r'(password["\s:=]+)["\']?[^\s"\']{4,}["\']?', r'\1[REDACTED]'),
    (r'(passwd["\s:=]+)["\']?[^\s"\']{4,}["\']?', r'\1[REDACTED]'),
    (r'(pwd["\s:=]+)["\']?[^\s"\']{4,}["\']?', r'\1[REDACTED]'),
    # Database connection strings
    (r'(mongodb(\+srv)?://[^:]+:)[^@]+(@)', r'\1[REDACTED]\3'),
    (r'(postgres(ql)?://[^:]+:)[^@]+(@)', r'\1[REDACTED]\2'),
    (r'(mysql://[^:]+:)[^@]+(@)', r'\1[REDACTED]'),
    (r'(redis://[^:]*:)[^@]+(@)', r'\1[REDACTED]'),
    # Private keys
    (r'-----BEGIN\s+(?:RSA\s+)?PRIVATE\s+KEY-----[\s\S]*?-----END\s+(?:RSA\s+)?PRIVATE\s+KEY-----', '[PRIVATE KEY REDACTED]'),
    # AWS credentials
    (r'(aws[_-]?access[_-]?key[_-]?id["\s:=]+)["\']?[A-Z0-9]{20}["\']?', r'\1[REDACTED]'),
    (r'(aws[_-]?secret[_-]?access[_-]?key["\s:=]+)["\']?[A-Za-z0-9/+=]{40}["\']?', r'\1[REDACTED]'),
    # Credit card numbers (basic pattern)
    (r'\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b', '[CARD REDACTED]'),
    # Email addresses in sensitive contexts
    (r'(email["\s:=]+)["\']?[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}["\']?', r'\1[REDACTED]'),
    # IP addresses in sensitive contexts
    (r'(ip[_-]?address["\s:=]+)["\']?\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}["\']?', r'\1[REDACTED]'),
]

# Compile patterns for performance
_COMPILED_PATTERNS: List[tuple[Pattern, str]] = [
    (re.compile(pattern, re.IGNORECASE), replacement)
    for pattern, replacement in SENSITIVE_PATTERNS
]


def sanitize_for_logging(message: str, max_length: int = 500) -> str:
    """
    Sanitize a message for safe logging by redacting sensitive data.
    
    Args:
        message: The message to sanitize
        max_length: Maximum length of the returned message (0 for no limit)
        
    Returns:
        Sanitized message with sensitive data redacted
    """
    if not message:
        return message
    
    sanitized = message
    
    # Apply all sensitive patterns
    for pattern, replacement in _COMPILED_PATTERNS:
        sanitized = pattern.sub(replacement, sanitized)
    
    # Truncate if needed
    if max_length > 0 and len(sanitized) > max_length:
        sanitized = sanitized[:max_length] + '...[TRUNCATED]'
    
    return sanitized


def sanitize_dict_for_logging(data: Dict[str, Any], max_value_length: int = 200) -> Dict[str, Any]:
    """
    Sanitize a dictionary for safe logging.
    
    Args:
        data: Dictionary to sanitize
        max_value_length: Maximum length for string values
        
    Returns:
        Sanitized dictionary with sensitive data redacted
    """
    if not data:
        return data
    
    sensitive_keys = {
        'password', 'passwd', 'pwd', 'secret', 'token', 'api_key', 'apikey',
        'access_token', 'refresh_token', 'private_key', 'secret_key',
        'authorization', 'auth', 'credential', 'api_secret'
    }
    
    result = {}
    for key, value in data.items():
        key_lower = key.lower()
        
        # Check if key is sensitive
        if any(sensitive in key_lower for sensitive in sensitive_keys):
            result[key] = '[REDACTED]'
        elif isinstance(value, str):
            result[key] = sanitize_for_logging(value, max_value_length)
        elif isinstance(value, dict):
            result[key] = sanitize_dict_for_logging(value, max_value_length)
        elif isinstance(value, list):
            result[key] = [
                sanitize_dict_for_logging(item, max_value_length) if isinstance(item, dict)
                else sanitize_for_logging(str(item), max_value_length) if isinstance(item, str)
                else item
                for item in value[:10]  # Limit list items
            ]
            if len(value) > 10:
                result[key].append(f'...[{len(value) - 10} more items]')
        else:
            result[key] = value
    
    return result


class LogLevel(str, Enum):
    """Log levels with type safety"""
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"
    
    def to_int(self) -> int:
        """Convert to Python logging integer level"""
        return getattr(logging, self.value)


class LogCategory(str, Enum):
    """Log categories for filtering"""
    WORKFLOW = "WORKFLOW"
    AGENT = "AGENT"
    AI = "AI"
    ARTIFACT = "ARTIFACT"
    SKILLS = "SKILLS"
    CONFIG = "CONFIG"
    PERFORMANCE = "PERFORMANCE"
    CACHE = "CACHE"
    ERROR = "ERROR"


@dataclass
class LogEntry:
    """Structured log entry"""
    timestamp: datetime
    level: LogLevel
    category: LogCategory
    message: str
    workflow_id: Optional[str] = None
    phase: Optional[WorkflowState] = None
    agent: Optional[AgentName] = None
    provider: Optional[ProviderName] = None
    extra: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert log entry to dictionary"""
        return {
            "timestamp": self.timestamp.isoformat(),
            "level": self.level.value,
            "category": self.category.value,
            "message": self.message,
            "workflow_id": self.workflow_id,
            "phase": self.phase.value if self.phase else None,
            "agent": self.agent.value if self.agent else None,
            "provider": self.provider.value if self.provider else None,
            "extra": self.extra
        }


class ColoredFormatter(logging.Formatter):
    """Custom formatter with color support for console output"""
    
    # ANSI color codes
    COLORS = {
        'DEBUG': '\033[36m',      # Cyan
        'INFO': '\033[32m',       # Green
        'WARNING': '\033[33m',    # Yellow
        'ERROR': '\033[31m',      # Red
        'CRITICAL': '\033[35m',   # Magenta
        'RESET': '\033[0m'
    }
    
    def __init__(self, fmt: str = None, datefmt: str = None, use_colors: bool = True):
        super().__init__(fmt, datefmt)
        self.use_colors = use_colors and sys.stdout.isatty()
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record with colors"""
        levelname = record.levelname
        
        if self.use_colors and levelname in self.COLORS:
            record.levelname = f"{self.COLORS[levelname]}{levelname}{self.COLORS['RESET']}"
        
        return super().format(record)


class StructuredFormatter(logging.Formatter):
    """Formatter for structured JSON-like output"""
    
    def format(self, record: logging.LogRecord) -> str:
        """Format log record as structured string"""
        log_entry = LogEntry(
            timestamp=datetime.fromtimestamp(record.created),
            level=LogLevel(record.levelname),
            category=LogCategory(getattr(record, 'category', 'INFO')),
            message=record.getMessage(),
            workflow_id=getattr(record, 'workflow_id', None),
            phase=getattr(record, 'phase', None),
            agent=getattr(record, 'agent', None),
            provider=getattr(record, 'provider', None),
            extra=getattr(record, 'extra', {})
        )
        return str(log_entry.to_dict())


class MummyLogger:
    """
    Centralized logger for MUMMY with structured logging support.
    Provides category-based filtering and performance tracking.
    """
    
    _instance: Optional[MummyLogger] = None
    _initialized: bool = False
    
    def __new__(cls) -> MummyLogger:
        """Singleton pattern for logger"""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Initialize logger (only once)"""
        if MummyLogger._initialized:
            return
        
        self._loggers: Dict[str, logging.Logger] = {}
        self._handlers: Dict[str, logging.Handler] = {}
        self._log_entries: List[LogEntry] = []
        self._performance_metrics: Dict[str, List[float]] = {}
        self._workflow_id: Optional[str] = None
        self._max_memory_entries: int = 1000  # Default value
        
        # Configure root logger
        self.root_logger = logging.getLogger("mummy")
        self.root_logger.setLevel(logging.DEBUG)
        self.root_logger.handlers.clear()
        
        MummyLogger._initialized = True
    
    def configure(
        self,
        level: LogLevel = LogLevel.INFO,
        log_file: Optional[Path] = None,
        console_output: bool = True,
        structured_output: bool = False,
        max_memory_entries: int = 1000
    ) -> None:
        """
        Configure the logger
        
        Args:
            level: Minimum log level
            log_file: Optional file to write logs to
            console_output: Whether to output to console
            structured_output: Whether to use structured format
            max_memory_entries: Maximum log entries to keep in memory
        """
        self._max_memory_entries = max_memory_entries
        
        # Handle both LogLevel enum and integer values
        if isinstance(level, LogLevel):
            level_int = level.to_int()
        elif isinstance(level, int):
            level_int = level
        else:
            level_int = getattr(logging, str(level), logging.INFO)
        
        # Console handler
        if console_output:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(level_int)
            
            if structured_output:
                console_handler.setFormatter(StructuredFormatter())
            else:
                console_handler.setFormatter(
                    ColoredFormatter(
                        fmt='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
                        datefmt='%Y-%m-%d %H:%M:%S'
                    )
                )
            
            self.root_logger.addHandler(console_handler)
            self._handlers['console'] = console_handler
        
        # File handler
        if log_file:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(logging.DEBUG)
            file_handler.setFormatter(
                logging.Formatter(
                    fmt='%(asctime)s [%(levelname)s] %(name)s: %(message)s',
                    datefmt='%Y-%m-%d %H:%M:%S'
                )
            )
            self.root_logger.addHandler(file_handler)
            self._handlers['file'] = file_handler
    
    def get_logger(self, name: str) -> logging.Logger:
        """
        Get or create a logger for a specific component
        
        Args:
            name: Logger name (e.g., 'workflow', 'ai', 'skills')
            
        Returns:
            Logger instance
        """
        if name not in self._loggers:
            logger = self.root_logger.getChild(name)
            self._loggers[name] = logger
        return self._loggers[name]
    
    def set_workflow_id(self, workflow_id: str) -> None:
        """Set the current workflow ID for log correlation"""
        self._workflow_id = workflow_id
    
    def log(
        self,
        level: LogLevel,
        category: LogCategory,
        message: str,
        *,
        workflow_id: Optional[str] = None,
        phase: Optional[WorkflowState] = None,
        agent: Optional[AgentName] = None,
        provider: Optional[ProviderName] = None,
        sanitize: bool = True,
        **extra: Any
    ) -> None:
        """
        Log a message with structured metadata
        
        Args:
            level: Log level
            category: Log category
            message: Log message
            workflow_id: Workflow ID for correlation
            phase: Current workflow phase
            agent: Agent that generated the log
            provider: AI provider (if applicable)
            sanitize: Whether to sanitize sensitive data (default: True)
            **extra: Additional metadata
        """
        logger = self.get_logger(category.value.lower())
        
        # Sanitize message and extra data to prevent sensitive data exposure
        if sanitize:
            message = sanitize_for_logging(message)
            extra = sanitize_dict_for_logging(extra)
        
        # Add context to log record
        extra_data = {
            'category': category.value,
            'workflow_id': workflow_id or self._workflow_id,
            'phase': phase,
            'agent': agent,
            'provider': provider,
            'extra': extra
        }
        
        # Create log entry
        log_entry = LogEntry(
            timestamp=datetime.now(),
            level=level,
            category=category,
            message=message,
            workflow_id=workflow_id or self._workflow_id,
            phase=phase,
            agent=agent,
            provider=provider,
            extra=extra
        )
        
        # Store in memory (with limit)
        self._log_entries.append(log_entry)
        if len(self._log_entries) > self._max_memory_entries:
            self._log_entries.pop(0)
        
        # Log to Python logger
        logger.log(level.to_int(), message, extra=extra_data)
    
    def debug(self, category: LogCategory, message: str, **kwargs: Any) -> None:
        """Log debug message"""
        self.log(LogLevel.DEBUG, category, message, **kwargs)
    
    def info(self, category: LogCategory, message: str, **kwargs: Any) -> None:
        """Log info message"""
        self.log(LogLevel.INFO, category, message, **kwargs)
    
    def warning(self, category: LogCategory, message: str, **kwargs: Any) -> None:
        """Log warning message"""
        self.log(LogLevel.WARNING, category, message, **kwargs)
    
    def error(self, category: LogCategory, message: str, **kwargs: Any) -> None:
        """Log error message"""
        self.log(LogLevel.ERROR, category, message, **kwargs)
    
    def critical(self, category: LogCategory, message: str, **kwargs: Any) -> None:
        """Log critical message"""
        self.log(LogLevel.CRITICAL, category, message, **kwargs)
    
    def get_log_entries(
        self,
        category: Optional[LogCategory] = None,
        level: Optional[LogLevel] = None,
        workflow_id: Optional[str] = None,
        limit: Optional[int] = None
    ) -> List[LogEntry]:
        """
        Get filtered log entries
        
        Args:
            category: Filter by category
            level: Filter by level
            workflow_id: Filter by workflow ID
            limit: Maximum number of entries to return
            
        Returns:
            Filtered log entries
        """
        entries = self._log_entries
        
        if category:
            entries = [e for e in entries if e.category == category]
        if level:
            entries = [e for e in entries if e.level == level]
        if workflow_id:
            entries = [e for e in entries if e.workflow_id == workflow_id]
        if limit:
            entries = entries[-limit:]
        
        return entries
    
    def clear_logs(self) -> None:
        """Clear all in-memory log entries"""
        self._log_entries.clear()
    
    def export_logs(self, output_path: Path) -> None:
        """
        Export logs to a file
        
        Args:
            output_path: Path to export logs to
        """
        import json
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump([entry.to_dict() for entry in self._log_entries], f, indent=2)
    
    @contextmanager
    def performance_context(self, operation_name: str):
        """
        Context manager for measuring operation performance
        
        Args:
            operation_name: Name of the operation being measured
            
        Yields:
            None
            
        Example:
            with logger.performance_context("agent_invocation"):
                result = invoke_agent(...)
        """
        start_time = time.perf_counter()
        try:
            yield
        finally:
            duration = time.perf_counter() - start_time
            
            if operation_name not in self._performance_metrics:
                self._performance_metrics[operation_name] = []
            
            self._performance_metrics[operation_name].append(duration)
            
            self.debug(
                LogCategory.PERFORMANCE,
                f"Operation '{operation_name}' completed in {duration:.3f}s",
                operation=operation_name,
                duration=duration
            )
    
    def get_performance_metrics(self) -> Dict[str, Dict[str, float]]:
        """
        Get performance metrics for all tracked operations
        
        Returns:
            Dictionary with operation names and their statistics
        """
        metrics = {}
        
        for operation, durations in self._performance_metrics.items():
            if durations:
                metrics[operation] = {
                    'count': len(durations),
                    'total': sum(durations),
                    'min': min(durations),
                    'max': max(durations),
                    'avg': sum(durations) / len(durations)
                }
        
        return metrics
    
    def clear_performance_metrics(self) -> None:
        """Clear all performance metrics"""
        self._performance_metrics.clear()


# Global logger instance
_logger: Optional[MummyLogger] = None


def get_logger() -> MummyLogger:
    """
    Get the global logger instance
    
    Returns:
        MummyLogger instance
    """
    global _logger
    if _logger is None:
        _logger = MummyLogger()
    return _logger


def configure_logger(
    level: LogLevel = LogLevel.INFO,
    log_file: Optional[Path] = None,
    console_output: bool = True,
    structured_output: bool = False,
    max_memory_entries: int = 1000
) -> MummyLogger:
    """
    Configure the global logger
    
    Args:
        level: Minimum log level
        log_file: Optional file to write logs to
        console_output: Whether to output to console
        structured_output: Whether to use structured format
        max_memory_entries: Maximum log entries to keep in memory
        
    Returns:
        Configured logger instance
    """
    logger = get_logger()
    logger.configure(level, log_file, console_output, structured_output, max_memory_entries)
    return logger
