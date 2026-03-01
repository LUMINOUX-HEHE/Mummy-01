"""
AI Interface V2 for MUMMY
Production-grade AI abstraction with streaming, connection pooling, rate limiting, and advanced caching
"""

from __future__ import annotations

import asyncio
import hashlib
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import (
    Any, AsyncGenerator, Dict, Generic, List, Optional,
    TypeVar, Union
)
from collections import defaultdict
import threading

from .types import (
    ProviderName, TokenUsage, AIResponse, AIRequest,
    Result, MummyException, AIException
)
from .logging import get_logger, LogCategory
from .cache import get_cache


T = TypeVar('T')


class RateLimitExceededException(MummyException):
    """Raised when rate limit is exceeded"""
    pass


@dataclass
class RateLimitConfig:
    """Configuration for rate limiting"""
    requests_per_minute: int = 60
    requests_per_hour: int = 1000
    tokens_per_minute: int = 100000
    tokens_per_hour: int = 1000000
    retry_after_seconds: int = 60
    enabled: bool = True


class RateLimiter:
    """
    Token bucket rate limiter for AI API calls.
    Supports both request and token-based rate limiting.
    """
    
    def __init__(self, config: RateLimitConfig):
        self.config = config
        self._lock = threading.Lock()
        
        # Request counters with timestamps
        self._request_times: List[float] = []
        self._token_counts: List[tuple[float, int]] = []
        
        # Cleanup interval (remove entries older than 1 hour)
        self._cleanup_interval = 3600
        self._last_cleanup = time.time()
    
    def _cleanup_old_entries(self) -> None:
        """Remove entries older than 1 hour"""
        current_time = time.time()
        if current_time - self._last_cleanup < self._cleanup_interval:
            return
        
        cutoff = current_time - 3600
        self._request_times = [t for t in self._request_times if t > cutoff]
        self._token_counts = [(t, c) for t, c in self._token_counts if t > cutoff]
        self._last_cleanup = current_time
    
    def check_rate_limit(self, estimated_tokens: int = 0) -> Result[bool]:
        """
        Check if a request can be made without exceeding rate limits.
        
        Args:
            estimated_tokens: Estimated tokens for the request
            
        Returns:
            Result indicating if request is allowed or time to wait
        """
        if not self.config.enabled:
            return Result.ok(True)
        
        with self._lock:
            self._cleanup_old_entries()
            current_time = time.time()
            
            # Check requests per minute
            minute_ago = current_time - 60
            requests_last_minute = sum(1 for t in self._request_times if t > minute_ago)
            if requests_last_minute >= self.config.requests_per_minute:
                wait_time = 60 - (current_time - min(t for t in self._request_times if t > minute_ago))
                return Result.error(
                    f"Rate limit exceeded: {requests_last_minute} requests in last minute. "
                    f"Wait {wait_time:.1f}s",
                    RateLimitExceededException
                )
            
            # Check requests per hour
            hour_ago = current_time - 3600
            requests_last_hour = sum(1 for t in self._request_times if t > hour_ago)
            if requests_last_hour >= self.config.requests_per_hour:
                wait_time = 3600 - (current_time - min(t for t in self._request_times if t > hour_ago))
                return Result.error(
                    f"Rate limit exceeded: {requests_last_hour} requests in last hour. "
                    f"Wait {wait_time:.1f}s",
                    RateLimitExceededException
                )
            
            # Check tokens per minute
            if estimated_tokens > 0:
                tokens_last_minute = sum(c for t, c in self._token_counts if t > minute_ago)
                if tokens_last_minute + estimated_tokens > self.config.tokens_per_minute:
                    wait_time = 60 - (current_time - min(t for t, _ in self._token_counts if t > minute_ago))
                    return Result.error(
                        f"Token rate limit exceeded: {tokens_last_minute} tokens in last minute. "
                        f"Wait {wait_time:.1f}s",
                        RateLimitExceededException
                    )
                
                # Check tokens per hour
                tokens_last_hour = sum(c for t, c in self._token_counts if t > hour_ago)
                if tokens_last_hour + estimated_tokens > self.config.tokens_per_hour:
                    wait_time = 3600 - (current_time - min(t for t, _ in self._token_counts if t > hour_ago))
                    return Result.error(
                        f"Token rate limit exceeded: {tokens_last_hour} tokens in last hour. "
                        f"Wait {wait_time:.1f}s",
                        RateLimitExceededException
                    )
            
            return Result.ok(True)
    
    def record_request(self, tokens_used: int = 0) -> None:
        """
        Record a request for rate limiting purposes.
        
        Args:
            tokens_used: Number of tokens used in the request
        """
        if not self.config.enabled:
            return
        
        with self._lock:
            current_time = time.time()
            self._request_times.append(current_time)
            if tokens_used > 0:
                self._token_counts.append((current_time, tokens_used))
    
    def get_status(self) -> Dict[str, Any]:
        """Get current rate limit status"""
        with self._lock:
            self._cleanup_old_entries()
            current_time = time.time()
            
            minute_ago = current_time - 60
            hour_ago = current_time - 3600
            
            return {
                "requests_last_minute": sum(1 for t in self._request_times if t > minute_ago),
                "requests_last_hour": sum(1 for t in self._request_times if t > hour_ago),
                "tokens_last_minute": sum(c for t, c in self._token_counts if t > minute_ago),
                "tokens_last_hour": sum(c for t, c in self._token_counts if t > hour_ago),
                "limits": {
                    "requests_per_minute": self.config.requests_per_minute,
                    "requests_per_hour": self.config.requests_per_hour,
                    "tokens_per_minute": self.config.tokens_per_minute,
                    "tokens_per_hour": self.config.tokens_per_hour,
                }
            }


class ModelCapability(Enum):
    """Model capabilities"""
    STREAMING = "streaming"
    FUNCTION_CALLING = "function_calling"
    VISION = "vision"
    CODE_GENERATION = "code_generation"
    REASONING = "reasoning"


@dataclass
class ModelConfig:
    """Configuration for an AI model"""
    provider: ProviderName
    model: str
    max_tokens: int
    temperature: float
    timeout: int = 300
    capabilities: List[ModelCapability] = field(default_factory=list)
    context_window: int = 128000
    cost_per_1k_input: float = 0.001
    cost_per_1k_output: float = 0.002


@dataclass
class ConnectionPoolConfig:
    """Configuration for connection pooling"""
    max_connections: int = 10
    max_idle_connections: int = 5
    idle_timeout_seconds: int = 300
    connection_timeout_seconds: int = 30
    wait_for_connection_timeout: int = 60  # Max time to wait for available connection


class ConnectionPoolExhaustedException(MummyException):
    """Raised when connection pool is exhausted and wait timeout is reached"""
    pass


class AIProvider(ABC, Generic[T]):
    """Abstract base class for AI providers"""
    
    def __init__(
        self,
        config: ModelConfig,
        pool_config: ConnectionPoolConfig,
        rate_limit_config: Optional[RateLimitConfig] = None
    ):
        self.config = config
        self.pool_config = pool_config
        self.rate_limit_config = rate_limit_config or RateLimitConfig()
        self._rate_limiter = RateLimiter(self.rate_limit_config)
        self._logger = get_logger()
        self._cache = get_cache()
        self._client: Optional[T] = None
        self._connection_pool: List[T] = []
        self._pool_lock = threading.Lock()
        self._connection_available = asyncio.Event()
        self._connection_available.set()  # Initially available
        self._active_connections: int = 0
    
    @abstractmethod
    async def initialize(self) -> Result[None]:
        """Initialize the provider and create client"""
        pass
    
    @abstractmethod
    async def generate(
        self,
        request: AIRequest,
        stream: bool = False
    ) -> Union[AIResponse, AsyncGenerator[str, None]]:
        """Generate response from AI"""
        pass
    
    @abstractmethod
    async def generate_stream(
        self,
        request: AIRequest
    ) -> AsyncGenerator[str, None]:
        """Generate streaming response from AI"""
        pass
    
    @abstractmethod
    def count_tokens(self, text: str) -> int:
        """Count tokens in text"""
        pass
    
    @abstractmethod
    async def health_check(self) -> Result[bool]:
        """Check if provider is healthy"""
        pass
    
    async def get_connection(self, wait: bool = True) -> Optional[T]:
        """
        Get a connection from the pool.
        
        Args:
            wait: If True, wait for a connection to become available when pool is full.
                  If False, return None immediately when pool is full.
        
        Returns:
            A connection from the pool, or None if pool is full and wait=False.
        
        Raises:
            ConnectionPoolExhaustedException: If pool is full and wait timeout is reached.
        """
        # First, try to get an existing idle connection or create a new one
        with self._pool_lock:
            # Return existing idle connection
            for conn in self._connection_pool:
                if self._is_connection_idle(conn):
                    self._active_connections += 1
                    return conn
            
            # Create new connection if under limit
            if len(self._connection_pool) < self.pool_config.max_connections:
                conn = await self._create_connection()
                if conn:
                    self._connection_pool.append(conn)
                    self._active_connections += 1
                    return conn
            
            # Pool is full - if not waiting, return None
            if not wait:
                return None
            
            # Reset the event since we need to wait
            self._connection_available.clear()
        
        # Wait for a connection to become available (outside the lock)
        if wait:
            try:
                await asyncio.wait_for(
                    self._connection_available.wait(),
                    timeout=self.pool_config.wait_for_connection_timeout
                )
                # Recursively try to get a connection after waiting
                return await self.get_connection(wait=False)
            except asyncio.TimeoutError:
                raise ConnectionPoolExhaustedException(
                    f"Connection pool exhausted after waiting "
                    f"{self.pool_config.wait_for_connection_timeout}s. "
                    f"Max connections: {self.pool_config.max_connections}, "
                    f"Active: {self._active_connections}"
                )
    
    async def _create_connection(self) -> Optional[T]:
        """Create a new connection (to be implemented by subclasses)"""
        return None
    
    def _is_connection_idle(self, conn: T) -> bool:
        """Check if connection is idle (to be implemented by subclasses)"""
        return True
    
    def release_connection(self, conn: T) -> None:
        """Release a connection back to the pool"""
        with self._pool_lock:
            if conn in self._connection_pool:
                # Mark as idle and signal waiting tasks
                self._active_connections = max(0, self._active_connections - 1)
                self._connection_available.set()
    
    async def cleanup(self) -> None:
        """Cleanup resources"""
        with self._pool_lock:
            self._connection_pool.clear()
        self._client = None
    
    def check_rate_limit(self, estimated_tokens: int = 0) -> Result[bool]:
        """
        Check if a request can be made without exceeding rate limits.
        
        Args:
            estimated_tokens: Estimated tokens for the request
            
        Returns:
            Result indicating if request is allowed
        """
        return self._rate_limiter.check_rate_limit(estimated_tokens)
    
    def record_request(self, tokens_used: int = 0) -> None:
        """
        Record a request for rate limiting purposes.
        
        Args:
            tokens_used: Number of tokens used in the request
        """
        self._rate_limiter.record_request(tokens_used)
    
    def get_rate_limit_status(self) -> Dict[str, Any]:
        """Get current rate limit status"""
        return self._rate_limiter.get_status()
    
    async def generate_with_rate_limit(
        self,
        request: AIRequest,
        stream: bool = False
    ) -> Union[AIResponse, AsyncGenerator[str, None]]:
        """
        Generate response with rate limit checking.
        
        Args:
            request: The AI request
            stream: Whether to stream the response
            
        Returns:
            AI response or stream
            
        Raises:
            RateLimitExceededException: If rate limit is exceeded
        """
        # Estimate tokens (rough estimate: 4 chars per token)
        estimated_tokens = (
            len(request.system_prompt or "") + len(request.user_message or "")
        ) // 4 + request.max_tokens // 2
        
        # Check rate limit
        rate_check = self.check_rate_limit(estimated_tokens)
        if rate_check.is_error:
            self._logger.warning(
                LogCategory.AI,
                f"Rate limit check failed: {rate_check.error}",
                provider=self.config.provider.value
            )
            raise RateLimitExceededException(rate_check.error)
        
        # Make the request
        response = await self.generate(request, stream)
        
        # Record the request with actual token usage
        if isinstance(response, AIResponse) and response.usage:
            self.record_request(response.usage.total_tokens)
        else:
            self.record_request(estimated_tokens)
        
        return response


class AnthropicProvider(AIProvider):
    """Anthropic Claude provider implementation"""
    
    def __init__(self, api_key: str, config: ModelConfig, pool_config: ConnectionPoolConfig):
        super().__init__(config, pool_config)
        self.api_key = api_key
        self._anthropic = None
    
    async def initialize(self) -> Result[None]:
        """Initialize Anthropic client"""
        try:
            import anthropic
            self._anthropic = anthropic.AsyncAnthropic(api_key=self.api_key)
            self._client = self._anthropic
            self._logger.info(
                LogCategory.AI,
                "Anthropic provider initialized",
                provider="anthropic",
                model=self.config.model
            )
            return Result.success(None)
        except ImportError:
            return Result.failure("anthropic package not installed")
        except Exception as e:
            return Result.failure(f"Failed to initialize Anthropic: {e}")
    
    async def generate(
        self,
        request: AIRequest,
        stream: bool = False
    ) -> Union[AIResponse, AsyncGenerator[str, None]]:
        """Generate response from Anthropic"""
        if stream:
            return await self.generate_stream(request)
        
        try:
            message = await self._anthropic.messages.create(
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                temperature=self.config.temperature,
                system=request.system_prompt,
                messages=[{"role": "user", "content": request.user_message}],
                timeout=self.config.timeout
            )
            
            # Extract text content
            content = ""
            for block in message.content:
                if hasattr(block, 'text'):
                    content += block.text
            
            usage = TokenUsage(
                input_tokens=message.usage.input_tokens,
                output_tokens=message.usage.output_tokens,
                total_tokens=message.usage.input_tokens + message.usage.output_tokens
            )
            
            return AIResponse(
                content=content,
                model=message.model,
                provider=ProviderName.ANTHROPIC,
                usage=usage,
                cached=False,
                latency_ms=None
            )
            
        except Exception as e:
            raise AIException(f"Anthropic API call failed: {e}", ProviderName.ANTHROPIC)
    
    async def generate_stream(
        self,
        request: AIRequest
    ) -> AsyncGenerator[str, None]:
        """Generate streaming response from Anthropic"""
        try:
            stream = await self._anthropic.messages.create(
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                temperature=self.config.temperature,
                system=request.system_prompt,
                messages=[{"role": "user", "content": request.user_message}],
                timeout=self.config.timeout,
                stream=True
            )
            
            async for event in stream:
                if event.type == "content_block_delta":
                    if hasattr(event.delta, 'text'):
                        yield event.delta.text
                        
        except Exception as e:
            raise AIException(f"Anthropic streaming failed: {e}", ProviderName.ANTHROPIC)
    
    def count_tokens(self, text: str) -> int:
        """Count tokens using Anthropic's tokenizer"""
        try:
            import anthropic
            return anthropic.count_tokens(text)
        except Exception:
            # Fallback to rough estimate
            return len(text) // 4
    
    async def health_check(self) -> Result[bool]:
        """Check Anthropic health"""
        try:
            await self._anthropic.messages.create(
                model=self.config.model,
                max_tokens=1,
                messages=[{"role": "user", "content": "test"}],
                timeout=10
            )
            return Result.success(True)
        except Exception:
            return Result.success(False)


class OpenAIProvider(AIProvider):
    """OpenAI provider implementation"""
    
    def __init__(self, api_key: str, config: ModelConfig, pool_config: ConnectionPoolConfig):
        super().__init__(config, pool_config)
        self.api_key = api_key
        self._openai = None
    
    async def initialize(self) -> Result[None]:
        """Initialize OpenAI client"""
        try:
            import openai
            self._openai = openai.AsyncOpenAI(
                api_key=self.api_key,
                timeout=self.config.timeout
            )
            self._client = self._openai
            self._logger.info(
                LogCategory.AI,
                "OpenAI provider initialized",
                provider="openai",
                model=self.config.model
            )
            return Result.success(None)
        except ImportError:
            return Result.failure("openai package not installed")
        except Exception as e:
            return Result.failure(f"Failed to initialize OpenAI: {e}")
    
    async def generate(
        self,
        request: AIRequest,
        stream: bool = False
    ) -> Union[AIResponse, AsyncGenerator[str, None]]:
        """Generate response from OpenAI"""
        if stream:
            return await self.generate_stream(request)
        
        try:
            response = await self._openai.chat.completions.create(
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                temperature=self.config.temperature,
                messages=[
                    {"role": "system", "content": request.system_prompt},
                    {"role": "user", "content": request.user_message}
                ],
                timeout=self.config.timeout
            )
            
            content = response.choices[0].message.content
            usage = TokenUsage(
                input_tokens=response.usage.prompt_tokens,
                output_tokens=response.usage.completion_tokens,
                total_tokens=response.usage.total_tokens
            )
            
            return AIResponse(
                content=content,
                model=response.model,
                provider=ProviderName.OPENAI,
                usage=usage,
                cached=False,
                latency_ms=None
            )
            
        except Exception as e:
            raise AIException(f"OpenAI API call failed: {e}", ProviderName.OPENAI)
    
    async def generate_stream(
        self,
        request: AIRequest
    ) -> AsyncGenerator[str, None]:
        """Generate streaming response from OpenAI"""
        try:
            stream = await self._openai.chat.completions.create(
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                temperature=self.config.temperature,
                messages=[
                    {"role": "system", "content": request.system_prompt},
                    {"role": "user", "content": request.user_message}
                ],
                timeout=self.config.timeout,
                stream=True
            )
            
            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
                    
        except Exception as e:
            raise AIException(f"OpenAI streaming failed: {e}", ProviderName.OPENAI)
    
    def count_tokens(self, text: str) -> int:
        """Count tokens using tiktoken"""
        try:
            import tiktoken
            encoding = tiktoken.encoding_for_model(self.config.model)
            return len(encoding.encode(text))
        except Exception:
            return len(text) // 4
    
    async def health_check(self) -> Result[bool]:
        """Check OpenAI health"""
        try:
            await self._openai.chat.completions.create(
                model=self.config.model,
                max_tokens=1,
                messages=[{"role": "user", "content": "test"}],
                timeout=10
            )
            return Result.success(True)
        except Exception:
            return Result.success(False)


class OpenRouterProvider(AIProvider):
    """OpenRouter provider implementation"""
    
    def __init__(self, api_key: str, config: ModelConfig, pool_config: ConnectionPoolConfig):
        super().__init__(config, pool_config)
        self.api_key = api_key
        self._openai = None
    
    async def initialize(self) -> Result[None]:
        """Initialize OpenRouter client"""
        try:
            import openai
            self._openai = openai.AsyncOpenAI(
                api_key=self.api_key,
                base_url="https://openrouter.ai/api/v1",
                timeout=self.config.timeout
            )
            self._client = self._openai
            self._logger.info(
                LogCategory.AI,
                "OpenRouter provider initialized",
                provider="openrouter",
                model=self.config.model
            )
            return Result.success(None)
        except ImportError:
            return Result.failure("openai package not installed")
        except Exception as e:
            return Result.failure(f"Failed to initialize OpenRouter: {e}")
    
    async def generate(
        self,
        request: AIRequest,
        stream: bool = False
    ) -> Union[AIResponse, AsyncGenerator[str, None]]:
        """Generate response from OpenRouter"""
        if stream:
            return await self.generate_stream(request)
        
        try:
            response = await self._openai.chat.completions.create(
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                temperature=self.config.temperature,
                messages=[
                    {"role": "system", "content": request.system_prompt},
                    {"role": "user", "content": request.user_message}
                ],
                timeout=self.config.timeout,
                extra_headers={
                    "HTTP-Referer": "https://mummy.ai",
                    "X-Title": "MUMMY"
                }
            )
            
            content = response.choices[0].message.content
            usage = TokenUsage(
                input_tokens=response.usage.prompt_tokens,
                output_tokens=response.usage.completion_tokens,
                total_tokens=response.usage.total_tokens
            )
            
            return AIResponse(
                content=content,
                model=response.model,
                provider=ProviderName.OPENROUTER,
                usage=usage,
                cached=False,
                latency_ms=None
            )
            
        except Exception as e:
            raise AIException(f"OpenRouter API call failed: {e}", ProviderName.OPENROUTER)
    
    async def generate_stream(
        self,
        request: AIRequest
    ) -> AsyncGenerator[str, None]:
        """Generate streaming response from OpenRouter"""
        try:
            stream = await self._openai.chat.completions.create(
                model=self.config.model,
                max_tokens=self.config.max_tokens,
                temperature=self.config.temperature,
                messages=[
                    {"role": "system", "content": request.system_prompt},
                    {"role": "user", "content": request.user_message}
                ],
                timeout=self.config.timeout,
                stream=True,
                extra_headers={
                    "HTTP-Referer": "https://mummy.ai",
                    "X-Title": "MUMMY"
                }
            )
            
            async for chunk in stream:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
                    
        except Exception as e:
            raise AIException(f"OpenRouter streaming failed: {e}", ProviderName.OPENROUTER)
    
    def count_tokens(self, text: str) -> int:
        """Count tokens (estimate for OpenRouter)"""
        return len(text) // 4
    
    async def health_check(self) -> Result[bool]:
        """Check OpenRouter health"""
        try:
            await self._openai.chat.completions.create(
                model=self.config.model,
                max_tokens=1,
                messages=[{"role": "user", "content": "test"}],
                timeout=10
            )
            return Result.success(True)
        except Exception:
            return Result.success(False)


class AIInterfaceV2:
    """
    Production-grade AI interface with:
    - Streaming support
    - Connection pooling
    - Advanced caching
    - Rate limiting
    - Circuit breaker pattern
    - Token counting
    """
    
    def __init__(
        self,
        enable_streaming: bool = True,
        enable_caching: bool = True,
        cache_ttl_seconds: int = 3600
    ):
        """
        Initialize AI interface
        
        Args:
            enable_streaming: Enable streaming responses
            enable_caching: Enable response caching
            cache_ttl_seconds: Time-to-live for cache entries
        """
        self.enable_streaming = enable_streaming
        self.enable_caching = enable_caching
        self.cache_ttl = cache_ttl_seconds
        
        self._logger = get_logger()
        self._cache = get_cache()
        
        # Provider registry
        self._providers: Dict[ProviderName, AIProvider] = {}
        self._provider_configs: Dict[ProviderName, ModelConfig] = {}
        
        # Connection pool config
        self._pool_config = ConnectionPoolConfig()
        
        # Rate limiting
        self._rate_limit_lock = threading.Lock()
        self._request_timestamps: Dict[ProviderName, List[float]] = defaultdict(list)
        self._rate_limits: Dict[ProviderName, Dict[str, int]] = {
            ProviderName.ANTHROPIC: {"requests_per_minute": 60, "requests_per_hour": 1000},
            ProviderName.OPENAI: {"requests_per_minute": 60, "requests_per_hour": 1000},
            ProviderName.OPENROUTER: {"requests_per_minute": 60, "requests_per_hour": 1000},
            ProviderName.NVIDIA: {"requests_per_minute": 60, "requests_per_hour": 1000},
        }
        
        # Circuit breaker
        self._circuit_breaker: Dict[ProviderName, Dict[str, Any]] = {}
        self._circuit_lock = threading.Lock()
        
        # Token usage tracking
        self._token_usage_lock = threading.Lock()
        self._token_usage: Dict[str, TokenUsage] = defaultdict(lambda: TokenUsage(0, 0, 0))
        
        # Load providers from environment
        self._load_providers_from_env()
    
    def _load_providers_from_env(self) -> None:
        """Load and initialize providers from environment variables"""
        import os
        from dotenv import load_dotenv
        load_dotenv()
        
        # Anthropic
        anthropic_key = os.getenv("ANTHROPIC_API_KEY")
        if anthropic_key:
            config = ModelConfig(
                provider=ProviderName.ANTHROPIC,
                model="claude-sonnet-4-20250514",
                max_tokens=8000,
                temperature=0.2,
                context_window=200000,
                capabilities=[ModelCapability.STREAMING, ModelCapability.REASONING]
            )
            provider = AnthropicProvider(anthropic_key, config, self._pool_config)
            self._register_provider(provider)
        
        # OpenAI
        openai_key = os.getenv("OPENAI_API_KEY")
        if openai_key:
            config = ModelConfig(
                provider=ProviderName.OPENAI,
                model="gpt-4-turbo-preview",
                max_tokens=8000,
                temperature=0.2,
                context_window=128000,
                capabilities=[ModelCapability.STREAMING, ModelCapability.FUNCTION_CALLING]
            )
            provider = OpenAIProvider(openai_key, config, self._pool_config)
            self._register_provider(provider)
        
        # OpenRouter
        openrouter_key = os.getenv("OPENROUTER_API_KEY")
        if openrouter_key:
            config = ModelConfig(
                provider=ProviderName.OPENROUTER,
                model="openrouter/pony-alpha",
                max_tokens=8000,
                temperature=0.2,
                context_window=128000,
                capabilities=[ModelCapability.STREAMING]
            )
            provider = OpenRouterProvider(openrouter_key, config, self._pool_config)
            self._register_provider(provider)
    
    async def _register_provider(self, provider: AIProvider) -> None:
        """Register and initialize a provider"""
        result = await provider.initialize()
        if result.is_success:
            self._providers[provider.config.provider] = provider
            self._provider_configs[provider.config.provider] = provider.config
            self._logger.info(
                LogCategory.AI,
                f"Provider registered: {provider.config.provider.value}",
                provider=provider.config.provider.value
            )
        else:
            self._logger.error(
                LogCategory.AI,
                f"Failed to register provider: {result.error}",
                error=result.error
            )
    
    async def generate(
        self,
        request: AIRequest,
        stream: Optional[bool] = None
    ) -> Union[AIResponse, AsyncGenerator[str, None]]:
        """
        Generate AI response
        
        Args:
            request: AI request with system prompt and user message
            stream: Whether to stream response (default: from config)
            
        Returns:
            AI response or async generator of chunks
        """
        # Use config default if not specified
        if stream is None:
            stream = self.enable_streaming
        
        # Check cache
        if self.enable_caching and not stream:
            cached = await self._get_cached_response(request)
            if cached:
                self._logger.debug(
                    LogCategory.AI,
                    f"Cache hit for model: {request.model}",
                    model=request.model
                )
                return cached
        
        # Get provider
        provider = self._providers.get(request.provider)
        if not provider:
            raise AIException(f"Provider not available: {request.provider.value}", request.provider)
        
        # Check circuit breaker
        if self._is_circuit_open(request.provider):
            raise AIException(
                f"Circuit breaker open for provider: {request.provider.value}",
                request.provider
            )
        
        # Apply rate limiting
        await self._apply_rate_limit(request.provider)
        
        # Generate response
        start_time = time.perf_counter()
        
        try:
            response = await provider.generate(request, stream=stream)
            
            latency_ms = (time.perf_counter() - start_time) * 1000
            
            # Cache response if not streaming
            if self.enable_caching and not stream:
                if isinstance(response, AIResponse):
                    await self._cache_response(request, response)
            
            # Track token usage
            if isinstance(response, AIResponse):
                self._track_token_usage(request.provider, request.model, response.usage)
            
            # Update circuit breaker on success
            self._record_success(request.provider)
            
            return response
            
        except Exception as e:
            # Update circuit breaker on failure
            self._record_failure(request.provider)
            raise
    
    async def generate_stream(
        self,
        request: AIRequest
    ) -> AsyncGenerator[str, None]:
        """
        Generate streaming AI response
        
        Args:
            request: AI request
            
        Yields:
            Response chunks as they arrive
        """
        provider = self._providers.get(request.provider)
        if not provider:
            raise AIException(f"Provider not available: {request.provider.value}", request.provider)
        
        # Check circuit breaker
        if self._is_circuit_open(request.provider):
            raise AIException(
                f"Circuit breaker open for provider: {request.provider.value}",
                request.provider
            )
        
        # Apply rate limiting
        await self._apply_rate_limit(request.provider)
        
        # Generate streaming response
        async for chunk in provider.generate_stream(request):
            yield chunk
        
        # Update circuit breaker on success
        self._record_success(request.provider)
    
    async def _get_cached_response(self, request: AIRequest) -> Optional[AIResponse]:
        """Get cached response if available"""
        cache_key = self._generate_cache_key(request)
        cached = self._cache.get(cache_key)
        
        if cached:
            return AIResponse(
                content=cached['content'],
                model=cached['model'],
                provider=cached['provider'],
                usage=cached['usage'],
                cached=True,
                latency_ms=0
            )
        
        return None
    
    async def _cache_response(self, request: AIRequest, response: AIResponse) -> None:
        """Cache a response"""
        cache_key = self._generate_cache_key(request)
        self._cache.set(
            cache_key,
            {
                'content': response.content,
                'model': response.model,
                'provider': response.provider,
                'usage': response.usage
            },
            ttl=self.cache_ttl
        )
    
    def _generate_cache_key(self, request: AIRequest) -> str:
        """Generate cache key for request"""
        content = f"{request.system_prompt}|{request.user_message}|{request.model}|{request.provider}|{request.temperature}"
        return hashlib.sha256(content.encode()).hexdigest()
    
    async def _apply_rate_limit(self, provider: ProviderName) -> None:
        """Apply rate limiting for provider"""
        limits = self._rate_limits.get(provider, {})
        if not limits:
            return
        
        with self._rate_limit_lock:
            now = time.time()
            timestamps = self._request_timestamps[provider]
            
            # Remove old timestamps (older than 1 minute)
            timestamps[:] = [t for t in timestamps if now - t < 60]
            
            # Check per-minute limit
            if len(timestamps) >= limits.get("requests_per_minute", 60):
                sleep_time = 60 - (now - timestamps[0])
                if sleep_time > 0:
                    self._logger.debug(
                        LogCategory.AI,
                        f"Rate limit reached for {provider.value}, sleeping {sleep_time:.2f}s",
                        provider=provider.value,
                        sleep_time=sleep_time
                    )
                    await asyncio.sleep(sleep_time)
                    timestamps[:] = [t for t in timestamps if now - t < 60]
            
            # Add current timestamp
            timestamps.append(now)
    
    def _is_circuit_open(self, provider: ProviderName) -> bool:
        """Check if circuit breaker is open for provider"""
        with self._circuit_lock:
            state = self._circuit_breaker.get(provider, {})
            return state.get('open', False)
    
    def _record_success(self, provider: ProviderName) -> None:
        """Record successful request for circuit breaker"""
        with self._circuit_lock:
            state = self._circuit_breaker.get(provider, {})
            state['open'] = False
            state['failures'] = 0
            state['last_success'] = time.time()
            self._circuit_breaker[provider] = state
    
    def _record_failure(self, provider: ProviderName) -> None:
        """Record failed request for circuit breaker"""
        with self._circuit_lock:
            state = self._circuit_breaker.get(provider, {})
            failures = state.get('failures', 0) + 1
            state['failures'] = failures
            
            # Open circuit after 5 consecutive failures
            if failures >= 5:
                state['open'] = True
                state['opened_at'] = time.time()
                self._logger.warning(
                    LogCategory.AI,
                    f"Circuit breaker opened for {provider.value} after {failures} failures",
                    provider=provider.value,
                    failures=failures
                )
            
            self._circuit_breaker[provider] = state
    
    def _track_token_usage(self, provider: ProviderName, model: str, usage: TokenUsage) -> None:
        """Track token usage for cost estimation"""
        with self._token_usage_lock:
            key = f"{provider.value}:{model}"
            current = self._token_usage[key]
            self._token_usage[key] = TokenUsage(
                input_tokens=current.input_tokens + usage.input_tokens,
                output_tokens=current.output_tokens + usage.output_tokens,
                total_tokens=current.total_tokens + usage.total_tokens
            )
    
    def get_token_usage(self) -> Dict[str, TokenUsage]:
        """Get aggregated token usage"""
        with self._token_usage_lock:
            return dict(self._token_usage)
    
    def reset_token_usage(self) -> None:
        """Reset token usage statistics"""
        with self._token_usage_lock:
            self._token_usage.clear()
    
    async def health_check(self, provider: Optional[ProviderName] = None) -> Dict[ProviderName, bool]:
        """
        Check health of providers
        
        Args:
            provider: Specific provider to check (None = all)
            
        Returns:
            Dict mapping provider to health status
        """
        results = {}
        
        providers_to_check = [provider] if provider else list(self._providers.keys())
        
        for prov in providers_to_check:
            prov_obj = self._providers.get(prov)
            if prov_obj:
                result = await prov_obj.health_check()
                results[prov] = result.is_success if result.is_success else False
        
        return results
    
    async def cleanup(self) -> None:
        """Cleanup all providers"""
        for provider in self._providers.values():
            await provider.cleanup()
        self._logger.info(LogCategory.AI, "AI interface cleaned up")


# Global instance
_ai_interface_v2: Optional[AIInterfaceV2] = None


def get_ai_interface_v2(
    enable_streaming: bool = True,
    enable_caching: bool = True,
    cache_ttl_seconds: int = 3600
) -> AIInterfaceV2:
    """Get or create global AI interface instance"""
    global _ai_interface_v2
    if _ai_interface_v2 is None:
        _ai_interface_v2 = AIInterfaceV2(
            enable_streaming=enable_streaming,
            enable_caching=enable_caching,
            cache_ttl_seconds=cache_ttl_seconds
        )
    return _ai_interface_v2


__all__ = [
    'AIInterfaceV2',
    'AIProvider',
    'AnthropicProvider',
    'OpenAIProvider',
    'OpenRouterProvider',
    'ModelConfig',
    'ConnectionPoolConfig',
    'ModelCapability',
    'get_ai_interface_v2',
]
