"""
AI Interface for MUMMY (Refactored)
Abstraction layer for AI model calls with enhanced performance and type safety
"""

from __future__ import annotations

import os
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from typing import Any, Dict, List, Optional, Protocol, runtime_checkable

from core.types import (
    AIRequest, AIResponse, TokenUsage, ProviderName, AgentName,
    Result, AIException, CacheProvider
)
from core.logging import get_logger, LogCategory
from core.cache import get_cache, generate_cache_key


class RetryStrategy(str, Enum):
    """Retry strategies for API calls"""
    EXPONENTIAL_BACKOFF = "exponential_backoff"
    LINEAR_BACKOFF = "linear_backoff"
    IMMEDIATE = "immediate"
    NONE = "none"


@dataclass
class RateLimitConfig:
    """Rate limiting configuration"""
    requests_per_minute: int = 60
    requests_per_hour: int = 1000
    burst_size: int = 10


@dataclass
class RetryConfig:
    """Retry configuration"""
    max_retries: int = 3
    strategy: RetryStrategy = RetryStrategy.EXPONENTIAL_BACKOFF
    base_delay: float = 1.0
    max_delay: float = 60.0
    jitter: bool = True


@dataclass
class ContextWindowConfig:
    """Context window configuration"""
    limits: Dict[ProviderName, int]
    safety_margin: float = 0.8  # Use 80% of limit as safety margin


class AIProvider(ABC):
    """Abstract base class for AI providers"""
    
    def __init__(
        self,
        api_key: str,
        rate_limit: Optional[RateLimitConfig] = None,
        retry_config: Optional[RetryConfig] = None
    ):
        """
        Initialize AI provider
        
        Args:
            api_key: API key for the provider
            rate_limit: Rate limiting configuration
            retry_config: Retry configuration
        """
        self.api_key = api_key
        self.rate_limit = rate_limit or RateLimitConfig()
        self.retry_config = retry_config or RetryConfig()
        self._logger = get_logger()
        self._request_timestamps: List[float] = []
        self._lock = __import__('threading').RLock()
    
    @abstractmethod
    def call(self, request: AIRequest) -> Result[AIResponse]:
        """
        Call the AI API
        
        Args:
            request: AI request
            
        Returns:
            Result with AI response or error
        """
        pass
    
    @abstractmethod
    def supports_streaming(self) -> bool:
        """Check if provider supports streaming"""
        pass
    
    @abstractmethod
    def get_context_limit(self, model: str) -> int:
        """Get context window limit for a model"""
        pass
    
    def _check_rate_limit(self) -> None:
        """Check and enforce rate limiting"""
        with self._lock:
            now = time.time()
            
            # Remove timestamps older than 1 minute
            self._request_timestamps = [
                t for t in self._request_timestamps
                if now - t < 60
            ]
            
            # Check per-minute limit
            if len(self._request_timestamps) >= self.rate_limit.requests_per_minute:
                sleep_time = 60 - (now - self._request_timestamps[0])
                if sleep_time > 0:
                    self._logger.warning(
                        LogCategory.AI,
                        f"Rate limit reached, sleeping for {sleep_time:.2f}s"
                    )
                    time.sleep(sleep_time)
                    self._request_timestamps.clear()
            
            # Add current timestamp
            self._request_timestamps.append(now)
    
    def _calculate_retry_delay(self, attempt: int) -> float:
        """Calculate delay for retry attempt"""
        if self.retry_config.strategy == RetryStrategy.EXPONENTIAL_BACKOFF:
            delay = self.retry_config.base_delay * (2 ** attempt)
        elif self.retry_config.strategy == RetryStrategy.LINEAR_BACKOFF:
            delay = self.retry_config.base_delay * (attempt + 1)
        else:
            delay = 0
        
        # Apply max delay limit
        delay = min(delay, self.retry_config.max_delay)
        
        # Apply jitter if enabled
        if self.retry_config.jitter:
            import random
            delay *= (0.5 + random.random() * 0.5)
        
        return delay


class AnthropicProvider(AIProvider):
    """Anthropic Claude API provider"""
    
    DEFAULT_MODELS = {
        "claude-sonnet-4-20250514": 200000,
        "claude-3-5-sonnet-20241022": 200000,
        "claude-3-opus-20240229": 200000,
        "claude-3-haiku-20240307": 200000,
    }
    
    def __init__(self, api_key: str, **kwargs):
        super().__init__(api_key, **kwargs)
        try:
            import anthropic
            self.client = anthropic.Anthropic(api_key=api_key)
        except ImportError:
            raise AIException("anthropic package not installed", ProviderName.ANTHROPIC)
    
    def call(self, request: AIRequest) -> Result[AIResponse]:
        """Call Anthropic API"""
        self._check_rate_limit()
        
        start_time = time.perf_counter()
        
        try:
            message = self.client.messages.create(
                model=request.model,
                max_tokens=request.max_tokens,
                temperature=request.temperature,
                system=request.system_prompt,
                messages=[{"role": "user", "content": request.user_message}]
            )
            
            # Extract text content
            content = ""
            for block in message.content:
                if hasattr(block, 'text'):
                    content += block.text
            
            latency_ms = int((time.perf_counter() - start_time) * 1000)
            
            return Result.success(AIResponse(
                content=content,
                model=message.model,
                provider=ProviderName.ANTHROPIC,
                usage=TokenUsage(
                    input_tokens=message.usage.input_tokens,
                    output_tokens=message.usage.output_tokens,
                    total_tokens=message.usage.input_tokens + message.usage.output_tokens
                ),
                cached=False,
                latency_ms=latency_ms
            ))
        
        except Exception as e:
            return Result.failure(f"Anthropic API call failed: {str(e)}")
    
    def supports_streaming(self) -> bool:
        """Anthropic supports streaming"""
        return True
    
    def get_context_limit(self, model: str) -> int:
        """Get context limit for model"""
        return self.DEFAULT_MODELS.get(model, 200000)


class OpenAIProvider(AIProvider):
    """OpenAI GPT API provider"""
    
    DEFAULT_MODELS = {
        "gpt-4-turbo-preview": 128000,
        "gpt-4-1106-preview": 128000,
        "gpt-4": 8192,
        "gpt-3.5-turbo": 16385,
    }
    
    def __init__(self, api_key: str, **kwargs):
        super().__init__(api_key, **kwargs)
        try:
            import openai
            self.client = openai.OpenAI(api_key=api_key)
        except ImportError:
            raise AIException("openai package not installed", ProviderName.OPENAI)
    
    def call(self, request: AIRequest) -> Result[AIResponse]:
        """Call OpenAI API"""
        self._check_rate_limit()
        
        start_time = time.perf_counter()
        
        try:
            response = self.client.chat.completions.create(
                model=request.model,
                max_tokens=request.max_tokens,
                temperature=request.temperature,
                messages=[
                    {"role": "system", "content": request.system_prompt},
                    {"role": "user", "content": request.user_message}
                ]
            )
            
            latency_ms = int((time.perf_counter() - start_time) * 1000)
            
            return Result.success(AIResponse(
                content=response.choices[0].message.content,
                model=response.model,
                provider=ProviderName.OPENAI,
                usage=TokenUsage(
                    input_tokens=response.usage.prompt_tokens,
                    output_tokens=response.usage.completion_tokens,
                    total_tokens=response.usage.total_tokens
                ),
                cached=False,
                latency_ms=latency_ms
            ))
        
        except Exception as e:
            return Result.failure(f"OpenAI API call failed: {str(e)}")
    
    def supports_streaming(self) -> bool:
        """OpenAI supports streaming"""
        return True
    
    def get_context_limit(self, model: str) -> int:
        """Get context limit for model"""
        return self.DEFAULT_MODELS.get(model, 128000)


class OpenRouterProvider(AIProvider):
    """OpenRouter API provider (multi-model gateway)"""
    
    DEFAULT_CONTEXT_LIMIT = 128000
    
    def __init__(self, api_key: str, **kwargs):
        super().__init__(api_key, **kwargs)
        try:
            import openai
            self.client = openai.OpenAI(
                api_key=api_key,
                base_url="https://openrouter.ai/api/v1"
            )
        except ImportError:
            raise AIException("openai package not installed", ProviderName.OPENROUTER)
    
    def call(self, request: AIRequest) -> Result[AIResponse]:
        """Call OpenRouter API"""
        self._check_rate_limit()
        
        start_time = time.perf_counter()
        
        try:
            response = self.client.chat.completions.create(
                model=request.model,
                max_tokens=request.max_tokens,
                temperature=request.temperature,
                messages=[
                    {"role": "system", "content": request.system_prompt},
                    {"role": "user", "content": request.user_message}
                ]
            )
            
            latency_ms = int((time.perf_counter() - start_time) * 1000)
            
            return Result.success(AIResponse(
                content=response.choices[0].message.content,
                model=response.model,
                provider=ProviderName.OPENROUTER,
                usage=TokenUsage(
                    input_tokens=response.usage.prompt_tokens,
                    output_tokens=response.usage.completion_tokens,
                    total_tokens=response.usage.total_tokens
                ),
                cached=False,
                latency_ms=latency_ms
            ))
        
        except Exception as e:
            return Result.failure(f"OpenRouter API call failed: {str(e)}")
    
    def supports_streaming(self) -> bool:
        """OpenRouter supports streaming"""
        return True
    
    def get_context_limit(self, model: str) -> int:
        """Get context limit for model"""
        return self.DEFAULT_CONTEXT_LIMIT


class AIInterfaceV2:
    """
    Enhanced AI interface with caching, rate limiting, and multi-provider support
    """
    
    def __init__(
        self,
        cache_ttl: int = 3600,
        enable_cache: bool = True,
        context_window_config: Optional[ContextWindowConfig] = None
    ):
        """
        Initialize AI interface
        
        Args:
            cache_ttl: Cache time-to-live in seconds
            enable_cache: Whether to enable caching
            context_window_config: Context window configuration
        """
        self._providers: Dict[ProviderName, AIProvider] = {}
        self._cache = get_cache() if enable_cache else None
        self._cache_ttl = cache_ttl
        self._context_window_config = context_window_config or ContextWindowConfig(
            limits={
                ProviderName.ANTHROPIC: 200000,
                ProviderName.OPENAI: 128000,
                ProviderName.OPENROUTER: 128000,
                ProviderName.NVIDIA: 128000
            }
        )
        self._logger = get_logger()
        self._token_usage: Dict[str, TokenUsage] = {}
        self._lock = __import__('threading').RLock()
        
        self._initialize_providers()
    
    def _initialize_providers(self) -> None:
        """Initialize available AI providers"""
        # Anthropic
        anthropic_key = os.getenv("ANTHROPIC_API_KEY")
        if anthropic_key:
            try:
                self._providers[ProviderName.ANTHROPIC] = AnthropicProvider(anthropic_key)
                self._logger.info(LogCategory.AI, "Anthropic provider initialized")
            except Exception as e:
                self._logger.error(LogCategory.AI, f"Failed to initialize Anthropic: {e}")
        
        # OpenAI
        openai_key = os.getenv("OPENAI_API_KEY")
        if openai_key:
            try:
                self._providers[ProviderName.OPENAI] = OpenAIProvider(openai_key)
                self._logger.info(LogCategory.AI, "OpenAI provider initialized")
            except Exception as e:
                self._logger.error(LogCategory.AI, f"Failed to initialize OpenAI: {e}")
        
        # OpenRouter
        openrouter_key = os.getenv("OPENROUTER_API_KEY")
        if openrouter_key:
            try:
                self._providers[ProviderName.OPENROUTER] = OpenRouterProvider(openrouter_key)
                self._logger.info(LogCategory.AI, "OpenRouter provider initialized")
            except Exception as e:
                self._logger.error(LogCategory.AI, f"Failed to initialize OpenRouter: {e}")
        
        if not self._providers:
            raise AIException("No AI providers configured. Please set API keys in .env file")
    
    def call_model(
        self,
        system_prompt: str,
        user_message: str,
        model: str,
        provider: ProviderName = ProviderName.OPENROUTER,
        max_tokens: int = 8000,
        temperature: float = 0.2,
        agent_name: Optional[AgentName] = None,
        timeout: Optional[int] = None,
        use_cache: bool = True
    ) -> Result[AIResponse]:
        """
        Call AI model with caching and retry logic
        
        Args:
            system_prompt: System prompt for the AI
            user_message: User message for the AI
            model: Model name to use
            provider: Provider to use
            max_tokens: Maximum tokens in response
            temperature: Temperature for generation
            agent_name: Name of the agent making the request
            timeout: Timeout in seconds
            use_cache: Whether to use cache
            
        Returns:
            Result with AI response or error
        """
        # Check context window
        if not self._check_context_window(provider, model, system_prompt, user_message):
            self._logger.warning(
                LogCategory.AI,
                "Request exceeds context window, truncating"
            )
            system_prompt, user_message = self._truncate_to_fit_context(
                provider, system_prompt, user_message
            )
        
        # Check cache
        if use_cache and self._cache:
            cache_key = generate_cache_key(
                system_prompt, user_message, model, provider, temperature
            )
            cached = self._cache.get(cache_key)
            if cached:
                self._logger.debug(
                    LogCategory.AI,
                    f"Using cached response for {model}",
                    model=model
                )
                return Result.success(cached)
        
        # Get provider
        ai_provider = self._providers.get(provider)
        if not ai_provider:
            # Fallback to first available
            available = list(self._providers.keys())
            if not available:
                return Result.failure("No AI providers available")
            provider = available[0]
            ai_provider = self._providers[provider]
            self._logger.warning(
                LogCategory.AI,
                f"Provider {provider} not available, using {provider}"
            )
        
        # Create request
        request = AIRequest(
            system_prompt=system_prompt,
            user_message=user_message,
            model=model,
            provider=provider,
            max_tokens=max_tokens,
            temperature=temperature,
            agent_name=agent_name,
            timeout=timeout
        )
        
        # Call with retry
        response = self._call_with_retry(ai_provider, request)
        
        if response.is_success:
            # Cache response
            if use_cache and self._cache:
                self._cache.set(cache_key, response.value, ttl=self._cache_ttl)
            
            # Track token usage
            self._track_token_usage(provider, model, response.value.usage)
        
        return response
    
    def _call_with_retry(
        self,
        provider: AIProvider,
        request: AIRequest
    ) -> Result[AIResponse]:
        """Call provider with retry logic"""
        last_error = None
        
        for attempt in range(provider.retry_config.max_retries):
            result = provider.call(request)
            
            if result.is_success:
                if attempt > 0:
                    self._logger.info(
                        LogCategory.AI,
                        f"Request succeeded on attempt {attempt + 1}"
                    )
                return result
            
            last_error = result.error
            
            if attempt < provider.retry_config.max_retries - 1:
                delay = provider._calculate_retry_delay(attempt)
                self._logger.warning(
                    LogCategory.AI,
                    f"Request failed (attempt {attempt + 1}), retrying in {delay:.2f}s: {last_error}"
                )
                time.sleep(delay)
        
        return Result.failure(
            f"API call failed after {provider.retry_config.max_retries} retries: {last_error}"
        )
    
    def _check_context_window(
        self,
        provider: ProviderName,
        model: str,
        system_prompt: str,
        user_message: str
    ) -> bool:
        """Check if request fits within context window"""
        total_chars = len(system_prompt) + len(user_message)
        estimated_tokens = total_chars // 4  # Rough approximation
        
        limit = self._context_window_config.limits.get(provider, 128000)
        safe_limit = int(limit * self._context_window_config.safety_margin)
        
        return estimated_tokens <= safe_limit
    
    def _truncate_to_fit_context(
        self,
        provider: ProviderName,
        system_prompt: str,
        user_message: str
    ) -> tuple[str, str]:
        """Truncate messages to fit context window"""
        limit = self._context_window_config.limits.get(provider, 128000)
        target_tokens = int(limit * self._context_window_config.safety_margin * 0.9)
        target_chars = target_tokens * 4
        
        # Prioritize system prompt
        if len(system_prompt) > target_chars // 2:
            system_prompt = system_prompt[:target_chars // 2] + "... [truncated]"
        
        # Allocate remaining to user message
        remaining_chars = target_chars - len(system_prompt)
        if len(user_message) > remaining_chars:
            user_message = user_message[:remaining_chars] + "... [truncated]"
        
        return system_prompt, user_message
    
    def _track_token_usage(self, provider: ProviderName, model: str, usage: TokenUsage) -> None:
        """Track token usage for cost estimation"""
        with self._lock:
            key = f"{provider.value}:{model}"
            if key not in self._token_usage:
                self._token_usage[key] = TokenUsage(0, 0, 0)
            
            self._token_usage[key].input_tokens += usage.input_tokens
            self._token_usage[key].output_tokens += usage.output_tokens
            self._token_usage[key].total_tokens += usage.total_tokens
    
    def get_token_usage(self) -> Dict[str, TokenUsage]:
        """Get aggregated token usage statistics"""
        with self._lock:
            return dict(self._token_usage)
    
    def reset_token_usage(self) -> None:
        """Reset token usage statistics"""
        with self._lock:
            self._token_usage.clear()
    
    def clear_cache(self) -> None:
        """Clear the response cache"""
        if self._cache:
            self._cache.clear()
            self._logger.info(LogCategory.AI, "Response cache cleared")


# Global AI interface instance
_ai_interface: Optional[AIInterfaceV2] = None


def get_ai_interface_v2() -> AIInterfaceV2:
    """
    Get the global AI interface instance
    
    Returns:
        AIInterfaceV2 instance
    """
    global _ai_interface
    if _ai_interface is None:
        _ai_interface = AIInterfaceV2()
    return _ai_interface
