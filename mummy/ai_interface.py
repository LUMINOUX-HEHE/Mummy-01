"""
AI Interface for MUMMY
Abstraction layer for AI model calls

DEPRECATED: This module is deprecated. Use mummy.core.ai_interface_v2 instead.
For migration guide, see mummy/MIGRATION_PLAN.md.
"""

import warnings

# Show deprecation warning when module is imported
warnings.warn(
    "mummy.ai_interface is deprecated. Use 'from mummy.core.ai_interface_v2 import AIInterfaceV2' instead. "
    "See mummy/MIGRATION_PLAN.md for migration guide.",
    DeprecationWarning,
    stacklevel=2
)

import os
import json
import time
import hashlib
import threading
import logging
from pathlib import Path
from .core.provider_intelligence import ProviderIntelligence
from typing import Dict, Any, Optional, List
from collections import defaultdict
from dotenv import load_dotenv


class _WaitingTimer:
    """
    Context manager that prints elapsed-time progress while a blocking API call runs.
    Runs a daemon thread that outputs a status line every `interval` seconds so
    the user knows the system is alive.
    """

    def __init__(self, label: str = "AI", interval: float = 10.0):
        self.label = label
        self.interval = interval
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._start_time = 0.0

    def _run(self):
        while not self._stop.wait(self.interval):
            elapsed = time.time() - self._start_time
            mins, secs = divmod(int(elapsed), 60)
            try:
                print(f"\r  [WAIT] {self.label} still working... {mins}m {secs:02d}s elapsed", end="", flush=True)
            except Exception:
                pass

    def __enter__(self):
        self._start_time = time.time()
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=1.0)
        # Clear the progress line
        try:
            print("\r" + " " * 80 + "\r", end="", flush=True)
        except Exception:
            pass
        return False

# Load environment variables from the mummy package directory
_env_path = Path(__file__).parent / ".env"
load_dotenv(_env_path)

# Configure module-level logger
logger = logging.getLogger('mummy.ai_interface')

# Only configure if no handlers exist (avoid duplicate handlers)
if not logger.handlers:
    handler = logging.StreamHandler()
    formatter = logging.Formatter('[%(name)s] %(levelname)s: %(message)s')
    handler.setFormatter(formatter)
    logger.addHandler(handler)
    # Set level from environment or default to INFO
    log_level = os.getenv('MUMMY_LOG_LEVEL', 'INFO').upper()
    logger.setLevel(getattr(logging, log_level, logging.INFO))


def log_debug(message: str) -> None:
    """Log debug message (only shown when MUMMY_LOG_LEVEL=DEBUG)."""
    logger.debug(message)


def log_info(message: str) -> None:
    """Log info message."""
    logger.info(message)


def log_warning(message: str) -> None:
    """Log warning message."""
    logger.warning(message)


def log_error(message: str) -> None:
    """Log error message."""
    logger.error(message)


class AIInterface:
    """Abstraction layer for AI model interactions with multi-provider support"""
    
    def __init__(self):
        self.clients = {}
        self.openrouter_keys = {}
        self._initialize_clients()
        
        # Token usage tracking (EC-AI-003)
        self._token_usage_lock = threading.Lock()
        self._token_usage = defaultdict(lambda: {
            'input_tokens': 0,
            'output_tokens': 0,
            'total_tokens': 0,
            'request_count': 0
        })
        
        # Rate limiting (EC-AI-002)
        self._rate_limit_lock = threading.Lock()
        self._request_timestamps = defaultdict(list)
        self._rate_limit_requests_per_minute = 60  # Default rate limit
        self._rate_limit_requests_per_hour = 1000  # Default hourly limit
        
        # Request cache (EC-AI-006 - High priority)
        self._cache_lock = threading.Lock()
        self._response_cache = {}
        self._cache_ttl = 3600  # 1 hour cache TTL
        
        # Retry configuration (EC-AI-001)
        self._max_retries = 3
        self._retry_base_delay = 1.0  # Base delay in seconds
        self._retry_max_delay = 60.0  # Max delay in seconds
        self._continuation_delay = 0.1  # Keep continuation momentum without hammering providers
        self._proactive_rate_limit_base_delay = 0.25
        
        # Context window management (EC-AI-008)
        self._context_window_limits = {
            "anthropic": 200000,  # Claude 3.5 Sonnet
            "openai": 128000,     # GPT-4 Turbo
            "openrouter": 128000,  # Default for OpenRouter
            "nvidia": 128000,     # NVIDIA API
            "modal": 32000        # Modal API - conservative limit for GLM-5
        }
        self._context_usage_lock = threading.Lock()
        self._context_usage = defaultdict(lambda: {
            'total_tokens': 0,
            'request_count': 0
        })
    
    def _initialize_clients(self):
        """Initialize available AI clients based on environment variables"""
        # Anthropic
        anthropic_key = os.getenv("ANTHROPIC_API_KEY")
        if anthropic_key:
            try:
                import anthropic
                self.clients["anthropic"] = anthropic.Anthropic(api_key=anthropic_key)
                print("[AI] Anthropic client initialized")
            except ImportError:
                print("[WARNING] anthropic package not installed")
        
        # OpenAI
        openai_key = os.getenv("OPENAI_API_KEY")
        if openai_key:
            try:
                import openai
                self.clients["openai"] = openai.OpenAI(api_key=openai_key)
                print("[AI] OpenAI client initialized")
            except ImportError:
                print("[WARNING] openai package not installed")
        
        # NVIDIA (uses OpenAI-compatible API)
        # Support for multiple NVIDIA API keys for parallel execution
        nvidia_keys = []
        nvidia_key_1 = os.getenv("NVIDIA_API_KEY")
        nvidia_key_2 = os.getenv("NVIDIA_API_KEY_2")
        if nvidia_key_1:
            nvidia_keys.append(nvidia_key_1)
        if nvidia_key_2:
            nvidia_keys.append(nvidia_key_2)
        
        # Store all NVIDIA keys for round-robin selection
        self.nvidia_keys = nvidia_keys
        self.nvidia_key_index = 0  # For round-robin selection
        self.nvidia_key_lock = threading.Lock()  # Thread-safe key selection
        
        # Track failed NVIDIA API keys for graceful fallback (HIGH CRITICALITY)
        # When a key fails, mark it and try the next one
        self._nvidia_key_failures = {}  # key_index -> failure_count
        self._nvidia_key_failure_threshold = 3  # Mark key as failing after 3 consecutive failures
        self._nvidia_key_cooldown = 300  # 5 minutes cooldown before retrying a failed key
        
        if nvidia_keys:
            try:
                import openai
                # Set longer timeout for NVIDIA API (default 10 min for large token requests)
                # NVIDIA's free tier can be slow with large max_tokens values
                # Use first key as default client
                self.clients["nvidia"] = openai.OpenAI(
                    api_key=nvidia_keys[0],
                    base_url="https://integrate.api.nvidia.com/v1",
                    timeout=600.0  # 10 minutes timeout for large requests
                )
                print(f"[AI] NVIDIA client initialized with {len(nvidia_keys)} API key(s) (timeout: 600s)")
            except ImportError:
                print("[WARNING] openai package not installed for NVIDIA")
        
        # Modal API (uses OpenAI-compatible API)
        modal_key = os.getenv("MODAL_API_KEY")
        modal_base_url = os.getenv("MODAL_API_BASE_URL", "https://api.us-west-2.modal.direct/v1")
        if modal_key:
            try:
                import openai
                self.clients["modal"] = openai.OpenAI(
                    api_key=modal_key,
                    base_url=modal_base_url
                )
                print("[AI] Modal client initialized")
            except ImportError:
                print("[WARNING] openai package not installed for Modal")
        
        # OpenRouter (uses OpenAI-compatible API)
        # Initialize multiple OpenRouter clients with different API keys for different models
        # Note: Models used by multiple agents will use the first matching key
        # Updated with working free models (Feb 2026) - NO QWEN, NO GPT
        openrouter_keys = {
            "meta-llama/llama-3.3-70b-instruct:free": os.getenv("OPENROUTER_PLANNER_KEY") or os.getenv("OPENROUTER_API_KEY"),
            "nousresearch/hermes-3-405b-instruct:free": os.getenv("OPENROUTER_ARCHITECTURE_KEY") or os.getenv("OPENROUTER_API_KEY"),
            "nvidia/nemotron-nano-12b-v2-vl:free": os.getenv("OPENROUTER_DESIGN_RESEARCH_KEY") or os.getenv("OPENROUTER_API_KEY"),
            "mistralai/mistral-small-3.1-24b-instruct:free": os.getenv("OPENROUTER_FRONTEND_CODING_KEY") or os.getenv("OPENROUTER_API_KEY"),
            "nvidia/nemotron-nano-9b-v2:free": os.getenv("OPENROUTER_FIX_PLANNER_KEY") or os.getenv("OPENROUTER_API_KEY"),
            "google/gemma-3-27b-it:free": os.getenv("OPENROUTER_API_KEY"),
            # Removed invalid models: liquid/lfm2.5-1.2b-instruct:free, liquid/lfm2.5-1.2b-thinking:free
            "meta-llama/llama-3.2-3b-instruct:free": os.getenv("OPENROUTER_API_KEY"),
            "qwen/qwen-2.5-7b-instruct:free": os.getenv("OPENROUTER_API_KEY"),
        }
        
        # Agent-specific API key overrides (takes precedence over model-based mapping)
        # This ensures each agent uses its own API key even when sharing models
        agent_keys = {
            "planner": os.getenv("OPENROUTER_PLANNER_KEY") or os.getenv("OPENROUTER_API_KEY"),
            "architecture": os.getenv("OPENROUTER_ARCHITECTURE_KEY") or os.getenv("OPENROUTER_API_KEY"),
            "design_research": os.getenv("OPENROUTER_DESIGN_RESEARCH_KEY") or os.getenv("OPENROUTER_API_KEY"),
            "frontend_coding": os.getenv("OPENROUTER_FRONTEND_CODING_KEY") or os.getenv("OPENROUTER_API_KEY"),
            "backend_coding": os.getenv("OPENROUTER_BACKEND_CODING_KEY") or os.getenv("OPENROUTER_API_KEY"),
            "code_validator": os.getenv("OPENROUTER_CODE_VALIDATOR_KEY") or os.getenv("OPENROUTER_API_KEY"),
            "testing": os.getenv("OPENROUTER_TESTING_KEY") or os.getenv("OPENROUTER_API_KEY"),
            "bug_analysis": os.getenv("OPENROUTER_BUG_ANALYSIS_KEY") or os.getenv("OPENROUTER_API_KEY"),
            "fix_planner": os.getenv("OPENROUTER_FIX_PLANNER_KEY") or os.getenv("OPENROUTER_API_KEY"),
            "fixer": os.getenv("OPENROUTER_FIXER_KEY") or os.getenv("OPENROUTER_API_KEY"),
            "verifier": os.getenv("OPENROUTER_VERIFIER_KEY") or os.getenv("OPENROUTER_API_KEY"),
        }
        
        # Create a default OpenRouter client
        default_openrouter_key = os.getenv("OPENROUTER_API_KEY")
        if default_openrouter_key:
            try:
                import openai
                self.clients["openrouter"] = openai.OpenAI(
                    api_key=default_openrouter_key,
                    base_url="https://openrouter.ai/api/v1"
                )
                print("[AI] OpenRouter client initialized")
            except ImportError:
                print("[WARNING] openai package not installed for OpenRouter")
        
        # Store model-specific OpenRouter keys
        self.openrouter_keys = openrouter_keys
        # Store agent-specific OpenRouter keys (takes precedence)
        self.agent_keys = agent_keys
        
        # Initialize Provider Intelligence
        persistence_path = Path(os.getcwd()) / ".mummy" / "provider_metrics.json"
        self.provider_intelligence = ProviderIntelligence(str(persistence_path))
    
    def call_model(
        self,
        system_prompt: str,
        user_message: str,
        model: str,
        provider: str = "anthropic",
        max_tokens: int = 8000,
        temperature: float = 0.2,
        agent_name: Optional[str] = None,
        timeout: Optional[int] = None,
        key_index: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Call AI model with given prompts and provider
        
        Args:
            system_prompt: System prompt for the AI
            user_message: User message for the AI
            model: Model name to use
            provider: Provider to use (anthropic, openai, openrouter)
            max_tokens: Maximum tokens in response
            temperature: Temperature for generation
            agent_name: Name of the agent making the request
            timeout: Timeout in seconds (None for no timeout)
            key_index: Optional explicit key index for NVIDIA (0=backend, 1=frontend)
            
        Returns:
            Dict with 'content' key containing response text
        """
        provider = provider.lower()
        original_provider = provider
        original_model = model
        if provider not in self.clients:
            # Fallback to first available if requested not found, or error
            if not self.clients:
                raise RuntimeError("No AI providers configured. Please check your .env file.")
            
            new_provider = list(self.clients.keys())[0]
            print(f"[WARNING] Provider {provider} not initialized. Falling back to {new_provider}")
            provider = new_provider
            # Also select an appropriate model for the new provider
            model = self._get_default_model_for_provider(provider, model)
            if model != original_model:
                print(f"[AI] Switched model from {original_model} to {model} for provider {provider}")

        # Log API request details
        print(f"[AI] API REQUEST: provider={provider}, model={model}, max_tokens={max_tokens}, "
              f"temperature={temperature}, system_prompt_len={len(system_prompt)}, user_message_len={len(user_message)}")

        # Check context window and truncate if needed (EC-AI-008)
        if not self._check_context_window(provider, model, system_prompt, user_message):
            print("[AI] Truncating messages to fit context window")
            system_prompt, user_message = self._truncate_to_fit_context(provider, system_prompt, user_message, model)
        
        # Check cache first (EC-AI-006)
        # SKIP cache for fixer and coding agents — they need fresh responses each time
        # especially during fix-as-you-go testing where the same error prompt may be retried
        skip_cache_agents = {'fixer', 'bug_analysis', 'fix_planner', 'frontend_coding', 'backend_coding'}
        use_cache = agent_name not in skip_cache_agents if agent_name else True
        
        cache_key = self._generate_cache_key(system_prompt, user_message, model, provider, temperature)
        if use_cache:
            cached_response = self._get_cached_response(cache_key)
            if cached_response is not None:
                print(f"[AI] Using cached response for {model}")
                return cached_response
        else:
            # Invalidate any existing cache for this request
            with self._cache_lock:
                self._response_cache.pop(cache_key, None)
            print(f"[AI] Cache skipped for {agent_name} agent (needs fresh response)")
        
        # Apply rate limiting (EC-AI-002)
        self._apply_rate_limit(provider)
        
        # Implement auto-continuation for truncated responses
        full_content = ""
        total_usage = {'input_tokens': 0, 'output_tokens': 0}
        
        # Max continuation loops to prevent infinite cycles
        # Increased from 3 to 10 to handle very long responses
        max_continuations = 10
        # message_history maintains the conversation state for continuation
        message_history = []
        
        print(f"[AI] DEBUG: Starting continuation loop with max_continuations={max_continuations}")
        print(f"[AI] DEBUG: Initial request size - system_prompt={len(system_prompt)} chars, user_message={len(user_message)} chars")
        
        for i in range(max_continuations + 1):
            start_time = time.time()
            api_call_start = time.time()
            try:
                # If we have history, it means we are continuing
                if i == 0:
                    user_msg_to_send = user_message
                    print(f"[AI] DEBUG: Attempt {i+1}/{max_continuations+1} - Initial request")
                else:
                    # Include last portion of previous content to help AI know where to continue
                    last_portion = full_content[-800:] if len(full_content) > 800 else full_content
                    user_msg_to_send = f"""CONTINUE from where you left off.

CRITICAL INSTRUCTIONS:
1. DO NOT repeat any content that was already generated
2. Start EXACTLY where the previous response ended
3. Continue with the SAME format and style

Last portion of previous content:
```
{last_portion}
```

Continue NOW with the remaining content (DO NOT repeat the above):"""
                    print(f"[AI] DEBUG: Attempt {i+1}/{max_continuations+1} - Continuation request (full_content so far: {len(full_content)} chars)")
                
                response = self._call_with_retry(
                    provider, system_prompt, user_msg_to_send, model, max_tokens, temperature, agent_name, timeout, history=message_history, key_index=key_index
                )
                
                # Record API call timing
                api_call_duration = time.time() - api_call_start
                print(f"[AI] DEBUG: API call duration for chunk {i+1}: {api_call_duration:.2f}s ({api_call_duration/60:.2f} minutes)")
                
                # Record success metrics
                latency_ms = int((time.time() - start_time) * 1000)
                usage = response.get('usage', {})
                total_usage['input_tokens'] += usage.get('input_tokens', 0)
                total_usage['output_tokens'] += usage.get('output_tokens', 0)
                self.provider_intelligence.record_success(provider, model, latency_ms, usage.get('total_tokens', usage.get('input_tokens', 0) + usage.get('output_tokens', 0)))
                
                # Get new content
                content = response['content']
                print(f"[AI] DEBUG: Received {len(content)} chars in this chunk")
                
                # Deduplication: Check for overlapping content between chunks
                if i > 0 and full_content:
                    original_len = len(content)
                    content = self._deduplicate_continuation(full_content, content)
                    if len(content) != original_len:
                        print(f"[AI] DEBUG: Deduplicated {original_len - len(content)} chars")
                
                # Append content
                full_content += content
                print(f"[AI] DEBUG: Total content length after chunk {i+1}: {len(full_content)} chars")
                
                # Update message history for potential next continuation
                if i == 0:
                    message_history.append({"role": "user", "content": user_message})
                else:
                    message_history.append({"role": "user", "content": user_msg_to_send})
                
                message_history.append({"role": "assistant", "content": content})
                
                # Check for truncation (finish_reason)
                finish_reason = response.get('finish_reason')
                print(f"[AI] DEBUG: finish_reason='{finish_reason}', max_tokens={max_tokens}")
                if finish_reason in ['length', 'max_tokens']:
                    print(f"[AI] Response truncated (reason: {finish_reason}). Continuing (attempt {i+1}/{max_continuations})...")
                    # Add a small delay to avoid rate limiting on continuations
                    time.sleep(self._continuation_delay)
                    continue
                else:
                    # Response complete - log if multiple chunks were needed
                    total_time = time.time() - start_time
                    if i > 0:
                        print(f"[AI] Response completed in {i+1} chunks ({len(full_content)} chars total)")
                        print(f"[AI] DEBUG: Total time for all chunks: {total_time:.2f}s ({total_time/60:.2f} minutes)")
                        print(f"[AI] DEBUG: Average time per chunk: {total_time/(i+1):.2f}s")
                    else:
                        print(f"[AI] Response completed in 1 chunk ({len(full_content)} chars total)")
                        print(f"[AI] DEBUG: Total time: {total_time:.2f}s ({total_time/60:.2f} minutes)")
                    break
                    
            except Exception as e:
                # Record failure metrics
                self.provider_intelligence.record_failure(provider, model, str(e))
                raise e
        
        # Update response object with full content and total usage
        final_response = {
            "content": full_content,
            "model": model,
            "usage": total_usage
        }
        
        # Validate response (EC-AI-005)
        self._validate_response(final_response)
        
        # Track token usage (EC-AI-003)
        self._track_token_usage(provider, model, total_usage)
        
        # Cache response (EC-AI-006)
        self._cache_response(cache_key, final_response)
        
        return final_response
    
    def _generate_cache_key(self, system_prompt: str, user_message: str, model: str, 
                           provider: str, temperature: float) -> str:
        """Generate a cache key for the request"""
        content = f"{system_prompt}|{user_message}|{model}|{provider}|{temperature}"
        return hashlib.sha256(content.encode()).hexdigest()
    
    def _get_cached_response(self, cache_key: str) -> Optional[Dict[str, Any]]:
        """Get cached response if available and not expired"""
        with self._cache_lock:
            if cache_key in self._response_cache:
                cached = self._response_cache[cache_key]
                if time.time() - cached['timestamp'] < self._cache_ttl:
                    return cached['response']
                else:
                    # Expired, remove from cache
                    del self._response_cache[cache_key]
        return None
    
    def _cache_response(self, cache_key: str, response: Dict[str, Any]):
        """Cache a response"""
        with self._cache_lock:
            self._response_cache[cache_key] = {
                'response': response,
                'timestamp': time.time()
            }
    
    def _apply_rate_limit(self, provider: str, model: str = None):
        """
        Apply rate limiting for the provider with enhanced coordination.
        
        Features:
        - Per-provider rate limiting
        - Provider-specific limits (OpenRouter free tier is more restrictive)
        - Proactive backoff when approaching limits
        - Upstream rate limit awareness
        - Exponential backoff when rate limited
        """
        with self._rate_limit_lock:
            now = time.time()
            timestamps = self._request_timestamps[provider]
            
            # Remove timestamps older than 1 minute
            timestamps[:] = [t for t in timestamps if now - t < 60]
            
            # Provider-specific rate limits
            # OpenRouter free tier is more restrictive
            provider_limits = {
                "openrouter": 20,  # Conservative for free tier
                "nvidia": 30,      # NVIDIA is generally more permissive
                "openai": 60,      # OpenAI standard tier
                "anthropic": 60,   # Anthropic standard tier
                "modal": 30,       # Modal moderate
            }
            
            limit = provider_limits.get(provider, self._rate_limit_requests_per_minute)
            
            # Track consecutive rate limit hits for exponential backoff
            if not hasattr(self, '_rate_limit_hits'):
                self._rate_limit_hits = {}
            
            # Check if we're approaching the limit (80% threshold)
            approaching_threshold = int(limit * 0.8)
            if len(timestamps) >= approaching_threshold:
                # Proactive slowdown - add small delay before hitting limit
                proactive_delay = self._proactive_rate_limit_base_delay * (len(timestamps) - approaching_threshold + 1)
                print(f"[AI] Approaching rate limit for {provider} ({len(timestamps)}/{limit}). "
                      f"Adding {proactive_delay:.2f}s proactive delay.")
                time.sleep(proactive_delay)
            
            # Check per-minute limit
            if len(timestamps) >= limit:
                # Calculate exponential backoff based on consecutive rate limit hits
                consecutive_hits = self._rate_limit_hits.get(provider, 0)
                exponential_delay = min(
                    self._retry_base_delay * (2 ** consecutive_hits),  # Exponential: 1s, 2s, 4s, 8s...
                    self._retry_max_delay  # Cap at max delay (60s)
                )
                
                # Add jitter (±20%) to prevent thundering herd
                import random
                jitter = exponential_delay * 0.2 * (2 * random.random() - 1)
                sleep_time = min(exponential_delay + jitter, 60)
                
                # Ensure we don't sleep longer than needed
                time_until_next_minute = 60 - (now - timestamps[0])
                sleep_time = min(sleep_time, time_until_next_minute)
                
                print(f"[AI] Rate limit reached for {provider} ({len(timestamps)}/{limit}). "
                      f"Exponential backoff: {sleep_time:.2f}s (attempt {consecutive_hits + 1})...")
                
                time.sleep(sleep_time)
                
                # Update timestamps after sleep
                now = time.time()
                timestamps[:] = [t for t in timestamps if now - t < 60]
                
                # Increment consecutive rate limit hits
                self._rate_limit_hits[provider] = consecutive_hits + 1
            else:
                # Reset consecutive hits if no rate limit
                self._rate_limit_hits[provider] = 0
            
            # Add current timestamp
            timestamps.append(time.time())
            
            # Track model-specific requests for upstream awareness
            if model:
                model_key = f"{provider}:{model}"
                if not hasattr(self, '_model_request_timestamps'):
                    self._model_request_timestamps = {}
                if model_key not in self._model_request_timestamps:
                    self._model_request_timestamps[model_key] = []
                
                self._model_request_timestamps[model_key].append(now)
                # Keep only last 5 minutes for model tracking
                self._model_request_timestamps[model_key] = [
                    t for t in self._model_request_timestamps[model_key] if now - t < 300
                ]
    
    def _handle_upstream_rate_limit(self, provider: str, model: str, retry_after: int = None):
        """
        Handle upstream rate limits (e.g., OpenRouter provider limits).
        
        Args:
            provider: Provider name
            model: Model that was rate limited
            retry_after: Suggested wait time from API (if provided)
        """
        # Default backoff for upstream rate limits
        backoff_time = retry_after if retry_after else 30
        
        print(f"[AI] Upstream rate limit detected for {provider}/{model}. "
              f"Backing off for {backoff_time}s")
        
        # Record this model as temporarily unavailable
        if not hasattr(self, '_upstream_limited_models'):
            self._upstream_limited_models = {}
        
        self._upstream_limited_models[f"{provider}:{model}"] = {
            'timestamp': time.time(),
            'duration': backoff_time
        }
        
        time.sleep(min(backoff_time, 60))  # Cap at 60 seconds
    
    def _is_model_upstream_limited(self, provider: str, model: str) -> bool:
        """Check if a model is currently under upstream rate limit."""
        if not hasattr(self, '_upstream_limited_models'):
            return False
        
        key = f"{provider}:{model}"
        if key not in self._upstream_limited_models:
            return False
        
        limit_info = self._upstream_limited_models[key]
        elapsed = time.time() - limit_info['timestamp']
        
        if elapsed < limit_info['duration']:
            remaining = limit_info['duration'] - elapsed
            print(f"[AI] Model {model} is upstream rate limited for {remaining:.0f}s more")
            return True
        else:
            # Limit expired, remove it
            del self._upstream_limited_models[key]
            return False
    
    def _call_with_retry(
        self,
        provider: str,
        system_prompt: str,
        user_message: str,
        model: str,
        max_tokens: int,
        temperature: float,
        agent_name: Optional[str],
        timeout: Optional[int],
        history: Optional[List[Dict[str, str]]] = None,
        key_index: Optional[int] = None
    ) -> Dict[str, Any]:
        """Call API with exponential backoff retry logic and fallback support
        
        Args:
            key_index: Optional explicit key index for NVIDIA (0=backend, 1=frontend)
        """
        last_exception = None
        
        # Initialize circuit breakers on first use
        self._init_circuit_breakers()
        
        for attempt in range(self._max_retries):
            try:
                if provider == "anthropic":
                    result = self._call_anthropic(
                        system_prompt, user_message, model, max_tokens, temperature, timeout, history
                    )
                    self._record_circuit_breaker_success(provider)
                    return result
                elif provider == "openai":
                    result = self._call_openai(
                        system_prompt, user_message, model, max_tokens, temperature, timeout, history
                    )
                    self._record_circuit_breaker_success(provider)
                    return result
                elif provider == "openrouter":
                    result = self._call_openrouter(
                        system_prompt, user_message, model, max_tokens, temperature, agent_name, timeout, history
                    )
                    self._record_circuit_breaker_success(provider)
                    return result
                elif provider == "nvidia":
                    result = self._call_nvidia(
                        system_prompt, user_message, model, max_tokens, temperature, timeout, history, key_index
                    )
                    self._record_circuit_breaker_success(provider)
                    return result
                elif provider == "modal":
                    result = self._call_modal(
                        system_prompt, user_message, model, max_tokens, temperature, timeout, history
                    )
                    self._record_circuit_breaker_success(provider)
                    return result
                else:
                    raise ValueError(f"Unsupported provider: {provider}")
            except Exception as e:
                last_exception = e
                error_str = str(e).lower()
                
                # Record failure for circuit breaker
                self._record_circuit_breaker_failure(provider, error_str)
                
                # Check if this is a retryable error (5xx server errors, rate limits, timeouts)
                is_retryable = (
                    '504' in error_str or  # Gateway timeout
                    '502' in error_str or  # Bad gateway
                    '503' in error_str or  # Service unavailable
                    '429' in error_str or  # Rate limit
                    'timeout' in error_str or  # Connection timeout
                    'connection' in error_str  # Connection issues
                )
                
                # Circuit breaker: If we've had too many 504s, immediately switch provider
                if '504' in error_str and hasattr(self, '_circuit_breakers'):
                    cb = self._circuit_breakers.get(provider, {})
                    if cb.get('state') == 'open':
                        print(f"[AI] Circuit breaker OPEN for {provider}, immediately trying fallback...")
                        # Force fallback immediately
                        candidates = self._get_fallback_candidates(provider, model)
                        for fallback in candidates[:3]:
                            fb_provider = fallback['provider']
                            fb_model = fallback['model']
                            if fb_provider == provider and fb_model == model:
                                continue
                            print(f"[AI] Circuit breaker fallback to {fb_provider}/{fb_model}...")
                            try:
                                if fb_provider == "openrouter":
                                    return self._call_openrouter(system_prompt, user_message, fb_model, max_tokens, temperature, agent_name, timeout)
                                elif fb_provider == "nvidia":
                                    return self._call_nvidia(system_prompt, user_message, fb_model, max_tokens, temperature, timeout, history, key_index)
                                elif fb_provider == "anthropic":
                                    return self._call_anthropic(system_prompt, user_message, fb_model, max_tokens, temperature, timeout, history)
                                elif fb_provider == "openai":
                                    return self._call_openai(system_prompt, user_message, fb_model, max_tokens, temperature, timeout, history)
                            except Exception as fb_error:
                                print(f"[AI] Circuit breaker fallback failed: {fb_error}")
                                continue
                        print("[AI] All circuit breaker fallbacks failed")
                
                # Handle upstream rate limits (429 with "upstream" in message)
                if '429' in error_str and 'upstream' in error_str:
                    print(f"[AI] Upstream rate limit detected for {provider}/{model}")
                    self._handle_upstream_rate_limit(provider, model)
                    # After backoff, try fallback instead of retrying same model
                    if attempt == 0:
                        candidates = self._get_fallback_candidates(provider, model)
                        for fallback in candidates[:2]:
                            fb_provider = fallback['provider']
                            fb_model = fallback['model']
                            if fb_provider == provider and fb_model == model:
                                continue
                            print(f"[AI] Trying fallback due to upstream rate limit: {fb_provider}/{fb_model}")
                            try:
                                if fb_provider == "nvidia":
                                    return self._call_nvidia(system_prompt, user_message, fb_model, max_tokens, temperature, timeout)
                                elif fb_provider == "openrouter":
                                    return self._call_openrouter(system_prompt, user_message, fb_model, max_tokens, temperature, agent_name, timeout)
                            except Exception as fb_error:
                                print(f"[AI] Fallback also failed: {fb_error}")
                                continue
                
                # Smart Fallback Logic (Forge AI)
                # If we have a failure, ask ProviderIntelligence for the best fallback
                if attempt == 0:  # Only try fallback on first failure to avoid infinite loops
                    candidates = self._get_fallback_candidates(provider, model)
                    
                    # Try multiple fallback candidates in order (up to 3)
                    for fallback in candidates[:3]:
                        fb_provider = fallback['provider']
                        fb_model = fallback['model']
                        
                        # Skip if this is the same as the current provider/model
                        if fb_provider == provider and fb_model == model:
                            continue
                            
                        print(f"[AI] {provider} failed. Smart fallback to {fb_provider} ({fb_model})...")
                        
                        try:
                            # Recursive call to fallback provider
                            # We use a distinct method or specific call to avoid recursion depth issues with _call_with_retry
                            # For simplicity, we'll try a direct call to the provider method if possible
                            if fb_provider == "openrouter":
                                return self._call_openrouter(system_prompt, user_message, fb_model, max_tokens, temperature, agent_name, timeout)
                            elif fb_provider == "nvidia":
                                return self._call_nvidia(system_prompt, user_message, fb_model, max_tokens, temperature, timeout)
                            elif fb_provider == "anthropic":
                                return self._call_anthropic(system_prompt, user_message, fb_model, max_tokens, temperature, timeout)
                            elif fb_provider == "openai":
                                return self._call_openai(system_prompt, user_message, fb_model, max_tokens, temperature, timeout)
                        except Exception as fb_error:
                            print(f"[AI] Fallback to {fb_provider} ({fb_model}) also failed: {fb_error}")
                            self.provider_intelligence.record_failure(fb_provider, fb_model, str(fb_error))
                            # Continue to try next fallback candidate
                            continue
                    
                    print("[AI] All fallback candidates failed. Continuing with retry...")
                
                # Only retry if error is retryable
                if not is_retryable:
                    print(f"[AI] Non-retryable error: {str(e)}")
                    raise e
                
                if attempt < self._max_retries - 1:
                    # Calculate exponential backoff delay
                    # Use longer delays for server errors (504, 502, 503)
                    base_delay = self._retry_base_delay
                    if '504' in error_str:
                        # Gateway timeouts need much longer delays - NVIDIA can be slow
                        base_delay = max(base_delay, 15.0)  # At least 15 seconds for gateway timeouts
                        print("[AI] Gateway timeout (504) detected, using extended backoff...")
                    elif '502' in error_str or '503' in error_str:
                        base_delay = max(base_delay, 10.0)  # At least 10 seconds for server errors
                    
                    delay = min(
                        base_delay * (2 ** attempt),
                        self._retry_max_delay
                    )
                    print(f"[AI] Attempt {attempt + 1} failed: {str(e)}. Retrying in {delay:.2f}s...")
                    time.sleep(delay)
                else:
                    print(f"[AI] All {self._max_retries} attempts failed.")
        
        raise RuntimeError(f"API call failed after {self._max_retries} retries: {str(last_exception)}")

    def _get_fallback_candidates(self, current_provider: str, current_model: str, skip_provider: bool = False) -> List[Dict[str, str]]:
        """
        Get list of candidate providers/models for fallback.
        This defines the valid fallback options for different scenarios.
        Updated March 2026: Use only verified working models with circuit breaker awareness.
        
        Enhanced with better fallback chain:
        1. Try different model from same provider (if available and skip_provider=False)
        2. Try Modal if available (local inference, no API needed)
        3. Try NVIDIA if OpenRouter failed (and vice versa)
        4. Try other working OpenRouter models
        5. Filter out models in circuit breaker "open" state
        
        Args:
            current_provider: The provider that failed
            current_model: The model that failed
            skip_provider: If True, skip all models from the current provider (for connection errors)
        """
        candidates = []
        
        # Check circuit breaker status before adding candidates
        def is_provider_available(provider: str) -> bool:
            """Check if provider is not in circuit breaker open state"""
            if hasattr(self, '_circuit_breakers'):
                cb = self._circuit_breakers.get(provider)
                if cb and cb.get('state') == 'open':
                    # Check if we should half-open
                    last_failure = cb.get('last_failure', 0)
                    if time.time() - last_failure > cb.get('timeout', 60):
                        cb['state'] = 'half-open'
                        return True
                    return False
            return True
        
        # Modal Candidates (Local inference - highest priority fallback as it doesn't need external API)
        # Modal is especially useful when other providers have connection issues
        if "modal" in self.clients and is_provider_available("modal"):
            candidates.append({"provider": "modal", "model": "zai-org/GLM-5-FP8", "priority": 0})
            candidates.append({"provider": "modal", "model": "meta-llama/Llama-3.1-70B-Instruct", "priority": 1})
        
        # OpenRouter Candidates (Verified working models as of March 2026)
        # Skip if this provider had a connection error
        if "openrouter" in self.clients and is_provider_available("openrouter") and (current_provider != "openrouter" or not skip_provider):
            # Tier 1: Most reliable free models
            candidates.append({"provider": "openrouter", "model": "meta-llama/llama-3.3-70b-instruct:free", "priority": 1})
            candidates.append({"provider": "openrouter", "model": "nousresearch/hermes-3-405b-instruct:free", "priority": 1})
            # Tier 2: Reliable smaller models
            candidates.append({"provider": "openrouter", "model": "microsoft/phi-3-mini-128k-instruct:free", "priority": 2})
            candidates.append({"provider": "openrouter", "model": "microsoft/phi-4-mini-instruct:free", "priority": 2})
            # Tier 3: Additional options
            candidates.append({"provider": "openrouter", "model": "nvidia/nemotron-nano-9b-v2:free", "priority": 3})
            
            # Removed discontinued/problematic models:
            # - qwen/qwen-2.5-7b-instruct:free (404 No endpoints found)
            # - google/gemma-3-27b-it:free (rate limited upstream)
            # - meta-llama/llama-3.2-3b-instruct:free (rate limited upstream)
            
        # NVIDIA Candidates (Use with circuit breaker awareness due to 504 issues)
        # Skip if this provider had a connection error
        if is_provider_available("nvidia") and (current_provider != "nvidia" or not skip_provider):
            if current_provider == "openrouter":
                # When OpenRouter fails, try NVIDIA models with smaller context first
                candidates.append({"provider": "nvidia", "model": "meta/llama-3.1-70b-instruct", "priority": 1})
                candidates.append({"provider": "nvidia", "model": "nvidia/nemotron-3-nano-30b-a3b", "priority": 2})
                candidates.append({"provider": "nvidia", "model": "z-ai/glm4.7", "priority": 3})
                # Larger models as last resort (more prone to 504)
                candidates.append({"provider": "nvidia", "model": "meta/llama-3.1-405b-instruct", "priority": 4})
            elif current_provider == "nvidia":
                # When NVIDIA fails with non-connection error, try other NVIDIA models first
                candidates.append({"provider": "nvidia", "model": "meta/llama-3.1-70b-instruct", "priority": 1})
                candidates.append({"provider": "nvidia", "model": "nvidia/nemotron-3-nano-30b-a3b", "priority": 2})
                candidates.append({"provider": "nvidia", "model": "z-ai/glm4.7", "priority": 3})
                # Then try OpenRouter models as final fallback
                if "openrouter" in self.clients and is_provider_available("openrouter"):
                    candidates.append({"provider": "openrouter", "model": "meta-llama/llama-3.3-70b-instruct:free", "priority": 4})
            else:
                # For other providers, try NVIDIA first (smaller models)
                candidates.append({"provider": "nvidia", "model": "meta/llama-3.1-70b-instruct", "priority": 2})
                candidates.append({"provider": "nvidia", "model": "z-ai/glm4.7", "priority": 3})
                if "openrouter" in self.clients and is_provider_available("openrouter"):
                    candidates.append({"provider": "openrouter", "model": "meta-llama/llama-3.3-70b-instruct:free", "priority": 3})
            
        # Anthropic Candidates (High quality, paid)
        if "anthropic" in self.clients and is_provider_available("anthropic"):
            candidates.append({"provider": "anthropic", "model": "claude-3-5-sonnet-20241022", "priority": 1})
            candidates.append({"provider": "anthropic", "model": "claude-3-5-haiku-20241022", "priority": 2})
            
        # OpenAI Candidates (Reliable, paid)
        if "openai" in self.clients and is_provider_available("openai"):
            candidates.append({"provider": "openai", "model": "gpt-4o", "priority": 1})
            candidates.append({"provider": "openai", "model": "gpt-4o-mini", "priority": 2})
        
        # Sort by priority
        candidates.sort(key=lambda x: x.get('priority', 5))
        
        # Remove priority key from output
        for c in candidates:
            c.pop('priority', None)
            
        # Log the fallback candidates for debugging
        if candidates:
            print(f"[AI] Fallback candidates for {current_provider}/{current_model}: "
                  f"{[(c['provider'], c['model']) for c in candidates[:5]]}")
        else:
            print(f"[AI] WARNING: No fallback candidates available for {current_provider}/{current_model} "
                  f"(all providers in circuit breaker open state)")
            
        return candidates
    
    def _get_default_model_for_provider(self, provider: str, original_model: str) -> str:
        """
        Get an appropriate default model for a provider when falling back.
        
        Args:
            provider: The provider to get a model for
            original_model: The originally requested model (for context)
            
        Returns:
            A valid model name for the given provider
        """
        # Default models for each provider - these are known to work
        default_models = {
            'nvidia': 'minimaxai/minimax-m2.5',  # Working NVIDIA model
            'openrouter': 'meta-llama/llama-3.3-70b-instruct:free',
            'modal': 'zai-org/GLM-5-FP8',
            'anthropic': 'claude-3-5-sonnet-20241022',
            'openai': 'gpt-4o',
        }
        
        # If the original model is already valid for this provider, keep it
        # (e.g., if we're just switching NVIDIA API keys, not providers)
        provider_prefixes = {
            'nvidia': ['meta/', 'nvidia/', 'z-ai/', 'minimaxai/', 'mistralai/'],
            'openrouter': ['meta-llama/', 'nousresearch/', 'microsoft/', 'nvidia/', 'google/'],
            'modal': ['zai-org/', 'meta-llama/'],
            'anthropic': ['claude-'],
            'openai': ['gpt-'],
        }
        
        prefixes = provider_prefixes.get(provider, [])
        if any(original_model.startswith(prefix) for prefix in prefixes):
            return original_model
        
        # Otherwise return the default for this provider
        return default_models.get(provider, original_model)
    
    def _init_circuit_breakers(self):
        """Initialize circuit breakers for providers to handle 504 errors"""
        if not hasattr(self, '_circuit_breakers'):
            self._circuit_breakers = {
                'nvidia': {'state': 'closed', 'failures': 0, 'threshold': 3, 'timeout': 120, 'last_failure': 0},
                'openrouter': {'state': 'closed', 'failures': 0, 'threshold': 5, 'timeout': 60, 'last_failure': 0},
                'anthropic': {'state': 'closed', 'failures': 0, 'threshold': 3, 'timeout': 30, 'last_failure': 0},
                'openai': {'state': 'closed', 'failures': 0, 'threshold': 3, 'timeout': 30, 'last_failure': 0},
            }
    
    def _record_circuit_breaker_failure(self, provider: str, error_str: str):
        """Record a failure for circuit breaker logic"""
        self._init_circuit_breakers()
        cb = self._circuit_breakers.get(provider)
        if not cb:
            return
            
        # Only count 5xx errors and timeouts for circuit breaker
        is_server_error = any(code in error_str for code in ['504', '502', '503', '500'])
        is_timeout = 'timeout' in error_str.lower()
        
        if is_server_error or is_timeout:
            cb['failures'] += 1
            cb['last_failure'] = time.time()
            
            if cb['failures'] >= cb['threshold']:
                cb['state'] = 'open'
                print(f"[AI] CIRCUIT BREAKER OPEN for {provider} - too many failures. "
                      f"Will retry after {cb['timeout']}s")
    
    def _record_circuit_breaker_success(self, provider: str):
        """Record a success to reset circuit breaker"""
        if hasattr(self, '_circuit_breakers') and provider in self._circuit_breakers:
            cb = self._circuit_breakers[provider]
            if cb['state'] == 'half-open' or cb['failures'] > 0:
                cb['state'] = 'closed'
                cb['failures'] = 0
                print(f"[AI] CIRCUIT BREAKER CLOSED for {provider} - service recovered")
    
    def _validate_response(self, response: Dict[str, Any]):
        """Validate API response (EC-AI-005)"""
        if not isinstance(response, dict):
            raise ValueError("Response is not a dictionary")
        
        if 'content' not in response:
            raise ValueError("Response missing 'content' field")
        
        if not isinstance(response['content'], str):
            raise ValueError("Response 'content' is not a string")
        
        if not response['content'].strip():
            raise ValueError("Response 'content' is empty")
        
        # Detailed logging for validation
        model = response.get('model', 'unknown')
        content_length = len(response['content'])
        usage = response.get('usage', {})
        input_tokens = usage.get('input_tokens', 0)
        output_tokens = usage.get('output_tokens', 0)
        
        print(f"[AI] RESPONSE VALIDATED: model={model}, content_length={content_length} chars, "
              f"input_tokens={input_tokens}, output_tokens={output_tokens}")
        
        # Log content preview (first 200 chars)
        content_preview = response['content'][:200].replace('\n', ' ')
        print(f"[AI] Content preview: {content_preview}...")
        
        if 'usage' not in response:
            print("[WARNING] Response missing 'usage' field")
    
    def _track_token_usage(self, provider: str, model: str, usage: Dict[str, int]):
        """Track token usage for cost estimation (EC-AI-003)"""
        with self._token_usage_lock:
            key = f"{provider}:{model}"
            self._token_usage[key]['input_tokens'] += usage.get('input_tokens', 0)
            self._token_usage[key]['output_tokens'] += usage.get('output_tokens', 0)
            self._token_usage[key]['total_tokens'] += (
                usage.get('input_tokens', 0) + usage.get('output_tokens', 0)
            )
            self._token_usage[key]['request_count'] += 1
    
    def get_token_usage(self) -> Dict[str, Dict[str, Any]]:
        """Get aggregated token usage statistics"""
        with self._token_usage_lock:
            return dict(self._token_usage)
    
    def reset_token_usage(self):
        """Reset token usage statistics"""
        with self._token_usage_lock:
            self._token_usage.clear()
    
    def rotate_api_key(self, provider: str, new_key: str):
        """Rotate API key for a provider (EC-AI-004)"""
        provider = provider.lower()
        
        if provider == "anthropic":
            try:
                import anthropic
                self.clients["anthropic"] = anthropic.Anthropic(api_key=new_key)
                print("[AI] Anthropic API key rotated successfully")
            except ImportError:
                raise RuntimeError("anthropic package not installed")
        elif provider == "openai":
            try:
                import openai
                self.clients["openai"] = openai.OpenAI(api_key=new_key)
                print("[AI] OpenAI API key rotated successfully")
            except ImportError:
                raise RuntimeError("openai package not installed")
        elif provider == "openrouter":
            try:
                import openai
                self.clients["openrouter"] = openai.OpenAI(
                    api_key=new_key,
                    base_url="https://openrouter.ai/api/v1"
                )
                print("[AI] OpenRouter API key rotated successfully")
            except ImportError:
                raise RuntimeError("openai package not installed")
        else:
            raise ValueError(f"Unsupported provider: {provider}")
    
    def clear_cache(self):
        """Clear the response cache"""
        with self._cache_lock:
            self._response_cache.clear()
        print("[AI] Response cache cleared")
    
    def _count_tokens(self, text: str, model: str = None) -> int:
        """
        Count tokens accurately using tiktoken when available.
        
        Args:
            text: Text to count tokens for
            model: Model name (for tokenizer selection)
            
        Returns:
            Estimated token count
        """
        try:
            import tiktoken
            
            # Select encoding based on model
            if model:
                model_lower = model.lower()
                if 'gpt-4' in model_lower or 'gpt-3.5' in model_lower:
                    encoding = tiktoken.encoding_for_model(model)
                elif 'claude' in model_lower:
                    # Claude uses similar tokenization to GPT-4
                    encoding = tiktoken.get_encoding("cl100k_base")
                elif 'llama' in model_lower or 'glm' in model_lower:
                    # LLaMA and GLM models use similar tokenization
                    encoding = tiktoken.get_encoding("cl100k_base")
                else:
                    # Default to cl100k_base (GPT-4 encoding)
                    encoding = tiktoken.get_encoding("cl100k_base")
            else:
                encoding = tiktoken.get_encoding("cl100k_base")
            
            return len(encoding.encode(text))
            
        except ImportError:
            # Fallback to character-based estimation if tiktoken not installed
            # 1 token ≈ 4 characters for English text
            return len(text) // 4
        except Exception as e:
            # If tiktoken fails, fall back to estimation
            print(f"[AI] Token counting fallback: {e}")
            return len(text) // 4
    
    def _check_context_window(self, provider: str, model: str, system_prompt: str, user_message: str) -> bool:
        """
        Check if request fits within context window (EC-AI-008)
        
        Uses tiktoken for accurate token counting when available.
        
        Args:
            provider: Provider name
            model: Model name
            system_prompt: System prompt
            user_message: User message
            
        Returns:
            True if within limits, False otherwise
        """
        # Use accurate token counting
        system_tokens = self._count_tokens(system_prompt, model)
        user_tokens = self._count_tokens(user_message, model)
        estimated_tokens = system_tokens + user_tokens
        
        # Get context limit for provider
        context_limit = self._context_window_limits.get(provider, 128000)
        
        # Check if within 80% of limit (safety margin)
        if estimated_tokens > context_limit * 0.8:
            print("[AI] WARNING: Request may exceed context window. "
                  f"Estimated: {estimated_tokens} tokens (system: {system_tokens}, user: {user_tokens}), "
                  f"Limit: {context_limit}")
            return False
        
        return True
    
    def _truncate_to_fit_context(self, provider: str, system_prompt: str, user_message: str, model: str = None) -> tuple:
        """
        Truncate messages to fit within context window (EC-AI-008)
        
        Uses tiktoken for accurate token-based truncation when available.
        
        Args:
            provider: Provider name
            system_prompt: System prompt
            user_message: User message
            model: Model name (for tokenizer selection)
            
        Returns:
            Tuple of (truncated_system_prompt, truncated_user_message)
        """
        context_limit = self._context_window_limits.get(provider, 128000)
        # Use more conservative limit for Modal (50% instead of 75%)
        if provider == "modal":
            target_tokens = int(context_limit * 0.5)  # 50% of limit for Modal
        else:
            target_tokens = int(context_limit * 0.75)  # 75% of limit for others
        
        print(f"[AI] Truncating context for {provider}: target {target_tokens} tokens")
        
        # Count current tokens
        system_tokens = self._count_tokens(system_prompt, model)
        user_tokens = self._count_tokens(user_message, model)
        
        # If already within limits, return as-is
        if system_tokens + user_tokens <= target_tokens:
            return system_prompt, user_message
        
        # Need to truncate - allocate tokens proportionally
        # System prompt gets up to 40% of target, user message gets 60%
        max_system_tokens = int(target_tokens * 0.4)
        max_user_tokens = int(target_tokens * 0.6)
        
        # Truncate system prompt if needed
        if system_tokens > max_system_tokens:
            # Estimate chars per token (roughly 4 for English)
            chars_per_token = len(system_prompt) / max(1, system_tokens)
            target_chars = int(max_system_tokens * chars_per_token)
            system_prompt = system_prompt[:target_chars] + "\n... [truncated for context limit]"
            print(f"[AI] Truncated system prompt: {system_tokens} -> ~{max_system_tokens} tokens")
        
        # Truncate user message if needed
        if user_tokens > max_user_tokens:
            chars_per_token = len(user_message) / max(1, user_tokens)
            target_chars = int(max_user_tokens * chars_per_token)
            user_message = user_message[:target_chars] + "\n... [truncated for context limit]"
            print(f"[AI] Truncated user message: {user_tokens} -> ~{max_user_tokens} tokens")
        
        return system_prompt, user_message
    
    def _deduplicate_continuation(self, previous_content: str, new_content: str) -> str:
        """
        Remove duplicated content between chunks during continuation.
        
        This method detects and removes overlapping text that may occur when
        the AI model repeats content from the previous chunk.
        
        Args:
            previous_content: The content from previous chunks
            new_content: The new content from the current chunk
            
        Returns:
            Deduplicated new content with overlapping portions removed
        """
        if not previous_content or not new_content:
            return new_content
        
        # Get the last portion of previous content to check for overlap
        check_length = min(len(previous_content), 1000)  # Check up to 1000 chars
        last_portion = previous_content[-check_length:]
        
        # Find the longest common suffix/prefix overlap
        best_overlap = 0
        min_overlap_check = min(50, len(last_portion), len(new_content))  # Minimum 50 chars to consider
        
        # Check for overlaps of different lengths
        for overlap_len in range(min_overlap_check, min(len(last_portion), len(new_content)) + 1):
            # Check if the end of previous matches the start of new
            if last_portion[-overlap_len:] == new_content[:overlap_len]:
                best_overlap = overlap_len
        
        if best_overlap > 0:
            print(f"[AI] Detected {best_overlap} chars of overlapping content, removing duplicate")
            return new_content[best_overlap:]
        
        # Also check for partial sentence/line duplication
        # Split into lines and check if first few lines of new_content match last few of previous
        prev_lines = previous_content.split('\n')
        new_lines = new_content.split('\n')
        
        if len(prev_lines) > 0 and len(new_lines) > 0:
            # Check for duplicate lines
            duplicate_lines = 0
            for i in range(min(5, len(prev_lines), len(new_lines))):
                if prev_lines[-(i+1)] == new_lines[i]:
                    duplicate_lines = i + 1
                else:
                    break
            
            if duplicate_lines > 0:
                print(f"[AI] Detected {duplicate_lines} duplicate lines, removing")
                return '\n'.join(new_lines[duplicate_lines:])
        
        return new_content
    
    # =========================================================================
    # STREAMING API - for real-time file generation display
    # =========================================================================
    
    def call_model_streaming(
        self,
        system_prompt: str,
        user_message: str,
        model: str,
        provider: str = "anthropic",
        max_tokens: int = 8000,
        temperature: float = 0.2,
        agent_name: Optional[str] = None,
        timeout: Optional[int] = None,
        key_index: Optional[int] = None
    ):
        """
        Call AI model with STREAMING response.
        Yields text chunks as they arrive from the API.
        
        This enables real-time file extraction - files appear in the terminal
        as the AI generates them, not all at once after a 5-minute wait.
        
        Yields:
            str: Text chunks from the streaming response
            
        Returns after iteration:
            Use the returned generator - the full content is accumulated
            by the StreamingFileExtractor that consumes these chunks.
        """
        provider = provider.lower()
        original_provider = provider
        original_model = model
        if provider not in self.clients:
            if not self.clients:
                raise RuntimeError("No AI providers configured.")
            new_provider = list(self.clients.keys())[0]
            print(f"[WARNING] Provider {provider} not initialized. Falling back to {new_provider}")
            provider = new_provider
            # Also select an appropriate model for the new provider
            model = self._get_default_model_for_provider(provider, model)
            if model != original_model:
                print(f"[AI] Switched model from {original_model} to {model} for provider {provider}")
        
        # Apply rate limiting
        self._apply_rate_limit(provider)
        
        print(f"[AI] STREAMING request: provider={provider}, model={model}, max_tokens={max_tokens}")
        
        try:
            if provider == "anthropic":
                yield from self._stream_anthropic(system_prompt, user_message, model, max_tokens, temperature, timeout)
            elif provider == "nvidia":
                yield from self._stream_openai_compatible(
                    self._get_nvidia_client(key_index=key_index),
                    system_prompt, user_message, model, max_tokens, temperature, timeout,
                    provider_name="NVIDIA"
                )
            elif provider == "openrouter":
                # Build OpenRouter client with correct API key
                import openai
                if agent_name and agent_name in self.agent_keys:
                    api_key = self.agent_keys.get(agent_name)
                else:
                    api_key = self.openrouter_keys.get(model) or os.getenv("OPENROUTER_API_KEY")
                client = openai.OpenAI(api_key=api_key, base_url="https://openrouter.ai/api/v1")
                yield from self._stream_openai_compatible(
                    client, system_prompt, user_message, model, max_tokens, temperature, timeout,
                    provider_name="OpenRouter"
                )
            elif provider == "openai":
                yield from self._stream_openai_compatible(
                    self.clients.get("openai"),
                    system_prompt, user_message, model, max_tokens, temperature, timeout,
                    provider_name="OpenAI"
                )
            elif provider == "modal":
                yield from self._stream_openai_compatible(
                    self.clients.get("modal"),
                    system_prompt, user_message, model, max_tokens, temperature, timeout,
                    provider_name="Modal"
                )
            else:
                raise ValueError(f"Unsupported provider for streaming: {provider}")
        except Exception as e:
            print(f"[AI] Streaming failed for {provider}/{model}: {e}")
            print(f"[AI] Falling back to non-streaming call...")
            # Fallback: do a normal call and yield the full content as one chunk
            # CRITICAL: For NVIDIA, explicitly disable internal streaming to avoid double-hang
            if provider == "nvidia":
                response = self._call_nvidia(
                    system_prompt, user_message, model, max_tokens, temperature,
                    timeout, history=None, key_index=key_index, use_streaming=False
                )
            else:
                response = self.call_model(
                    system_prompt, user_message, model, provider,
                    max_tokens, temperature, agent_name, timeout, key_index
                )
            yield response.get('content', '')
    
    def _stream_anthropic(self, system_prompt, user_message, model, max_tokens, temperature, timeout):
        """Stream from Anthropic Claude API."""
        client = self.clients.get("anthropic")
        messages = [{"role": "user", "content": user_message}]
        
        print(f"[AI] Starting streaming from Anthropic...")
        chunk_count = 0
        total_chars = 0
        with client.messages.stream(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system_prompt,
            messages=messages,
        ) as stream:
            for text in stream.text_stream:
                chunk_count += 1
                total_chars += len(text)
                if chunk_count % 50 == 0:
                    print(f"[AI] Streaming: {chunk_count} chunks, {total_chars} chars received...")
                yield text
        
        print(f"[AI] Stream complete: {chunk_count} chunks, {total_chars} total chars")
    
    def _stream_openai_compatible(self, client, system_prompt, user_message, model, 
                                   max_tokens, temperature, timeout, provider_name="API"):
        """Stream from any OpenAI-compatible API (NVIDIA, OpenRouter, OpenAI, Modal).
        
        Includes inter-chunk timeout protection: if no chunk arrives within
        STREAM_CHUNK_TIMEOUT seconds, the stream is terminated and whatever
        content was received so far is returned. This prevents infinite hangs
        when NVIDIA or other providers stall mid-stream.
        """
        import threading
        import queue
        import time as _time
        
        # Configurable timeouts
        STREAM_CHUNK_TIMEOUT = 45   # Max seconds to wait between chunks once streaming starts
        # First token can take much longer on some NVIDIA models (e.g., minimax-m2.5)
        FIRST_CHUNK_TIMEOUT = 150 if provider_name == "NVIDIA" else STREAM_CHUNK_TIMEOUT
        STREAM_TOTAL_TIMEOUT = max(timeout or 300, 300)  # Overall streaming deadline
        
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message}
        ]
        
        kwargs = {
            "model": model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": messages,
            "stream": True,
        }
        
        # NVIDIA models require top_p
        if provider_name == "NVIDIA":
            kwargs["top_p"] = 1.0
        
        # Set timeout (HTTP connection timeout)
        if provider_name == "NVIDIA":
            kwargs["timeout"] = max(timeout or 0, 300.0)  # Reduced from 900s
        elif timeout:
            kwargs["timeout"] = timeout
        
        print(f"[AI] Connecting to {provider_name} for streaming (first_chunk_timeout={FIRST_CHUNK_TIMEOUT}s, chunk_timeout={STREAM_CHUNK_TIMEOUT}s, total_timeout={STREAM_TOTAL_TIMEOUT}s)...")
        # Flush so the above print appears immediately even on Windows
        import sys as _sys
        try:
            _sys.stdout.flush()
        except Exception:
            pass

        # Use a queue + background thread to add inter-chunk timeout capability.
        # CRITICAL FIX: client.chat.completions.create() is moved INSIDE the reader
        # thread so it never blocks the main thread while waiting for the first byte.
        # Previously it ran synchronously here, causing up to 300s silent hang when
        # the NVIDIA API was slow to send the first byte.
        _SENTINEL = object()
        chunk_queue = queue.Queue()

        def _reader():
            """Background thread: creates the stream AND reads chunks, pushes to queue."""
            try:
                stream = client.chat.completions.create(**kwargs)
                for chunk in stream:
                    chunk_queue.put(chunk)
                chunk_queue.put(_SENTINEL)  # Signal normal completion
            except Exception as exc:
                chunk_queue.put(exc)  # Signal error

        reader_thread = threading.Thread(target=_reader, daemon=True)
        reader_thread.start()

        chunk_count = 0
        total_chars = 0
        stream_start = _time.monotonic()
        timed_out = False

        # Wrap the chunk-reading loop with _WaitingTimer so the user sees
        # "[WAIT] still working... Xm Ys elapsed" every 10s instead of silence.
        with _WaitingTimer(label=f"{provider_name}/{model}", interval=10.0):
            while True:
                # Check overall deadline
                elapsed = _time.monotonic() - stream_start
                if elapsed > STREAM_TOTAL_TIMEOUT:
                    print(f"\n[AI] ⚠ Stream total timeout ({STREAM_TOTAL_TIMEOUT}s) reached after {chunk_count} chunks, {total_chars} chars. Terminating stream.")
                    timed_out = True
                    break

                try:
                    wait_timeout = FIRST_CHUNK_TIMEOUT if chunk_count == 0 else STREAM_CHUNK_TIMEOUT
                    item = chunk_queue.get(timeout=wait_timeout)
                except queue.Empty:
                    # No chunk arrived within STREAM_CHUNK_TIMEOUT seconds
                    waited = FIRST_CHUNK_TIMEOUT if chunk_count == 0 else STREAM_CHUNK_TIMEOUT
                    print(f"\n[AI] ? Stream stalled ? no chunk received in {waited}s after {chunk_count} chunks, {total_chars} chars. Terminating stream.")
                    timed_out = True
                    break

                # Check for sentinel (normal end) or exception
                if item is _SENTINEL:
                    break
                if isinstance(item, Exception):
                    print(f"\n[AI] Stream reader error: {item}")
                    raise item  # Re-raise the exception to trigger fallback

                # Process the chunk
                chunk = item
                if chunk.choices and chunk.choices[0].delta and chunk.choices[0].delta.content:
                    text = chunk.choices[0].delta.content
                    chunk_count += 1
                    total_chars += len(text)
                    # Print progress every 50 chunks
                    if chunk_count % 50 == 0:
                        print(f"[AI] Streaming: {chunk_count} chunks, {total_chars} chars received...")
                    yield text

        elapsed = _time.monotonic() - stream_start
        if timed_out:
            print(f"[AI] Stream terminated (timeout): {chunk_count} chunks, {total_chars} total chars in {elapsed:.1f}s")
            # Raise exception if stream timed out with no content - triggers fallback to non-streaming
            if chunk_count == 0:
                raise RuntimeError(f"Streaming timeout: No chunks received from {provider_name} within {FIRST_CHUNK_TIMEOUT}s")
        else:
            print(f"[AI] Stream complete: {chunk_count} chunks, {total_chars} total chars in {elapsed:.1f}s")
            # Also raise if stream completed normally but with no content
            if chunk_count == 0:
                raise RuntimeError(f"Streaming failed: No content received from {provider_name}")
    
    def _call_anthropic(
        self,
        system_prompt: str,
        user_message: str,
        model: str,
        max_tokens: int,
        temperature: float,
        timeout: Optional[int] = None,
        history: Optional[List[Dict[str, str]]] = None,
        use_streaming: bool = True
    ) -> Dict[str, Any]:
        """Call Anthropic Claude API with streaming and timeout support"""
        client = self.clients.get("anthropic")
        total_chars = len(system_prompt) + len(user_message)
        print(f"[AI] Anthropic request: model={model}, streaming={use_streaming}")
        
        try:
            messages = history.copy() if history else []
            messages.append({"role": "user", "content": user_message})
            
            anthropic_start = time.time()
            
            if use_streaming:
                # STREAMING MODE: Show AI response as it generates
                print(f"\n{'='*60}")
                print(f"[AI RESPONSE - {model}]")
                print(f"{'='*60}")
                
                content_chunks = []
                input_tokens = 0
                output_tokens = 0
                
                with client.messages.stream(
                    model=model,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    system=system_prompt,
                    messages=messages
                ) as stream:
                    for text in stream.text_stream:
                        content_chunks.append(text)
                        print(text, end="", flush=True)
                    
                    # Get final message for usage stats
                    final_message = stream.get_final_message()
                    if final_message and final_message.usage:
                        input_tokens = final_message.usage.input_tokens
                        output_tokens = final_message.usage.output_tokens
                
                content = "".join(content_chunks)
                print(f"\n{'='*60}")
                print(f"[END RESPONSE - {len(content)} chars]")
                print(f"{'='*60}\n")
                
                duration = time.time() - anthropic_start
                print(f"[AI] Anthropic streaming response in {duration:.1f}s")
                
                if output_tokens == 0:
                    output_tokens = len(content) // 4
                if input_tokens == 0:
                    input_tokens = total_chars // 4
                
                return {
                    "content": content,
                    "model": model,
                    "finish_reason": "end_turn",
                    "usage": {
                        "input_tokens": input_tokens,
                        "output_tokens": output_tokens
                    }
                }
            else:
                # NON-STREAMING MODE
                message = client.messages.create(
                    model=model,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    system=system_prompt,
                    messages=messages
                )
                
                # Extract text content
                content = ""
                for block in message.content:
                    if hasattr(block, 'text'):
                        content += block.text
                
                return {
                    "content": content,
                    "model": message.model,
                    "finish_reason": message.stop_reason,
                    "usage": {
                        "input_tokens": message.usage.input_tokens,
                        "output_tokens": message.usage.output_tokens
                    }
                }
        except Exception as e:
            raise RuntimeError(f"Anthropic API call failed: {str(e)}")
    
    def _call_openai(
        self,
        system_prompt: str,
        user_message: str,
        model: str,
        max_tokens: int,
        temperature: float,
        timeout: Optional[int] = None,
        history: Optional[List[Dict[str, str]]] = None,
        use_streaming: bool = True
    ) -> Dict[str, Any]:
        """Call OpenAI API with streaming and timeout support"""
        client = self.clients.get("openai")
        total_chars = len(system_prompt) + len(user_message)
        
        try:
            # Map Claude model names to OpenAI equivalents if needed
            openai_model = model
            if "claude" in model.lower():
                openai_model = "gpt-4-turbo-preview"
            
            print(f"[AI] OpenAI request: model={openai_model}, streaming={use_streaming}")
            
            messages = [{"role": "system", "content": system_prompt}]
            if history:
                messages.extend(history)
            messages.append({"role": "user", "content": user_message})
            
            # Build request parameters
            kwargs = {
                "model": openai_model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "messages": messages,
                "stream": use_streaming
            }
            
            if timeout is not None:
                kwargs["timeout"] = timeout
            
            openai_start = time.time()
            
            if use_streaming:
                # STREAMING MODE: Show AI response as it generates
                stream = client.chat.completions.create(**kwargs)
                content_chunks = []
                finish_reason = None
                model_name = openai_model
                
                print(f"\n{'='*60}")
                print(f"[AI RESPONSE - {openai_model}]")
                print(f"{'='*60}")
                for chunk in stream:
                    if chunk.choices and len(chunk.choices) > 0:
                        delta = chunk.choices[0].delta
                        if delta and delta.content:
                            content_chunks.append(delta.content)
                            print(delta.content, end="", flush=True)
                        
                        if chunk.choices[0].finish_reason:
                            finish_reason = chunk.choices[0].finish_reason
                    
                    if hasattr(chunk, 'model') and chunk.model:
                        model_name = chunk.model
                
                content = "".join(content_chunks)
                print(f"\n{'='*60}")
                print(f"[END RESPONSE - {len(content)} chars]")
                print(f"{'='*60}\n")
                
                duration = time.time() - openai_start
                print(f"[AI] OpenAI streaming response in {duration:.1f}s")
                
                return {
                    "content": content,
                    "model": model_name,
                    "finish_reason": finish_reason,
                    "usage": {
                        "input_tokens": total_chars // 4,
                        "output_tokens": len(content) // 4
                    }
                }
            else:
                # NON-STREAMING MODE
                response = client.chat.completions.create(**kwargs)
                
                return {
                    "content": response.choices[0].message.content,
                    "model": response.model,
                    "finish_reason": response.choices[0].finish_reason,
                    "usage": {
                        "input_tokens": response.usage.prompt_tokens,
                        "output_tokens": response.usage.completion_tokens
                    }
                }
        except Exception as e:
            raise RuntimeError(f"OpenAI API call failed: {str(e)}")
    
    def _call_openrouter(
        self,
        system_prompt: str,
        user_message: str,
        model: str,
        max_tokens: int,
        temperature: float,
        agent_name: Optional[str] = None,
        timeout: Optional[int] = None,
        history: Optional[List[Dict[str, str]]] = None,
        use_streaming: bool = True
    ) -> Dict[str, Any]:
        """Call OpenRouter API (OpenAI-compatible) with streaming and timeout support"""
        # Get the appropriate API key for this agent (takes precedence)
        # If no agent_name provided, fall back to model-based mapping
        if agent_name and agent_name in self.agent_keys:
            api_key = self.agent_keys.get(agent_name)
            print(f"[AI] Using agent-specific API key for: {agent_name}")
        else:
            # Get the appropriate API key for this model
            api_key = self.openrouter_keys.get(model) or os.getenv("OPENROUTER_API_KEY")
        
        if not api_key:
            raise RuntimeError(f"No OpenRouter API key found for model: {model}")
        
        try:
            import openai
            # Create a client with the specific API key for this model
            client = openai.OpenAI(
                api_key=api_key,
                base_url="https://openrouter.ai/api/v1"
            )
            
            total_chars = len(system_prompt) + len(user_message)
            print(f"[AI] OpenRouter request: model={model}, max_tokens={max_tokens}, streaming={use_streaming}")
            
            # Build request parameters
            kwargs = {
                "model": model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message}
                ],
                "stream": use_streaming
            }
            
            if timeout is not None:
                kwargs["timeout"] = timeout
            
            openrouter_start = time.time()
            
            if use_streaming:
                # STREAMING MODE: Show AI response as it generates
                stream = client.chat.completions.create(**kwargs)
                content_chunks = []
                finish_reason = None
                input_tokens = 0
                output_tokens = 0
                model_name = model
                
                print(f"\n{'='*60}")
                print(f"[AI RESPONSE - {model}]")
                print(f"{'='*60}")
                for chunk in stream:
                    if chunk.choices and len(chunk.choices) > 0:
                        delta = chunk.choices[0].delta
                        if delta and delta.content:
                            content_chunks.append(delta.content)
                            # Print each token as it arrives (real-time streaming)
                            print(delta.content, end="", flush=True)
                        
                        if chunk.choices[0].finish_reason:
                            finish_reason = chunk.choices[0].finish_reason
                    
                    if hasattr(chunk, 'usage') and chunk.usage:
                        input_tokens = chunk.usage.prompt_tokens if hasattr(chunk.usage, 'prompt_tokens') else 0
                        output_tokens = chunk.usage.completion_tokens if hasattr(chunk.usage, 'completion_tokens') else 0
                    
                    if hasattr(chunk, 'model') and chunk.model:
                        model_name = chunk.model
                
                content = "".join(content_chunks)
                print(f"\n{'='*60}")
                print(f"[END RESPONSE - {len(content)} chars]")
                print(f"{'='*60}\n")
                
                duration = time.time() - openrouter_start
                print(f"[AI] OpenRouter streaming response in {duration:.1f}s")
                
                if output_tokens == 0:
                    output_tokens = len(content) // 4
                if input_tokens == 0:
                    input_tokens = total_chars // 4
                
                return {
                    "content": content,
                    "model": model_name,
                    "finish_reason": finish_reason,
                    "usage": {
                        "input_tokens": input_tokens,
                        "output_tokens": output_tokens
                    }
                }
            else:
                # NON-STREAMING MODE
                response = client.chat.completions.create(**kwargs)
            
            # Check if response is valid
            if response is None:
                raise RuntimeError(f"OpenRouter API returned None response for model: {model}")
            
            if not hasattr(response, 'choices') or response.choices is None:
                raise RuntimeError(f"OpenRouter API response missing 'choices' for model: {model}")
            
            if len(response.choices) == 0:
                raise RuntimeError(f"OpenRouter API returned empty choices for model: {model}")
            
            if not hasattr(response.choices[0], 'message') or response.choices[0].message is None:
                raise RuntimeError(f"OpenRouter API response missing 'message' for model: {model}")
            
            # Get content from message
            content = None
            message = response.choices[0].message
            
            # Try to get content from the message
            if hasattr(message, 'content') and message.content:
                content = message.content
            
            # For reasoning models (like deepseek-r1), content may be empty but reasoning field has the output
            # Check for reasoning field if content is empty
            if (not content or not content.strip()) and hasattr(message, 'reasoning'):
                reasoning = message.reasoning
                if reasoning and reasoning.strip():
                    print(f"[AI] NOTE - Using reasoning field as content for model: {model}")
                    content = reasoning
            
            # Also check for reasoning_details which may contain the reasoning text
            if (not content or not content.strip()) and hasattr(message, 'reasoning_details'):
                reasoning_details = message.reasoning_details
                if reasoning_details and isinstance(reasoning_details, list):
                    reasoning_texts = []
                    for detail in reasoning_details:
                        if hasattr(detail, 'text') and detail.text:
                            reasoning_texts.append(detail.text)
                    if reasoning_texts:
                        print(f"[AI] NOTE - Using reasoning_details as content for model: {model}")
                        content = '\n'.join(reasoning_texts)
            
            # Check if content is empty after all attempts
            if not content or not content.strip():
                print(f"[AI] DEBUG - Empty content received from model: {model}")
                print(f"[AI] DEBUG - Full response: {response}")
                print(f"[AI] DEBUG - Message: {message}")
                raise RuntimeError(f"OpenRouter API returned empty content for model: {model}")
            
            return {
                "content": content,
                "model": response.model,
                "finish_reason": response.choices[0].finish_reason if response.choices else None,
                "usage": {
                    "input_tokens": response.usage.prompt_tokens if response.usage else 0,
                    "output_tokens": response.usage.completion_tokens if response.usage else 0
                }
            }
        except Exception as e:
            import traceback
            error_details = f"{str(e)}\n\nTraceback:\n{traceback.format_exc()}"
            print(f"[AI] ERROR - OpenRouter API call failed for model {model}:")
            print(f"[AI] ERROR - {error_details}")
            raise RuntimeError(f"OpenRouter API call failed: {error_details}")
    
    def _get_nvidia_client(self, key_index: Optional[int] = None) -> Any:
        """
        Get NVIDIA client with explicit or round-robin key selection for parallel execution.
        
        Args:
            key_index: Optional explicit key index (0-based). If None, uses round-robin.
                      Use 0 for backend, 1 for frontend in parallel execution.
        
        This ensures different threads use different API keys to avoid rate limiting.
        Also handles graceful fallback when keys fail - skips keys that have been
        marked as failing and tries the next available key.
        """
        if not self.nvidia_keys:
            raise RuntimeError("No NVIDIA API keys configured. Check NVIDIA_API_KEY in .env")
        
        # Check if key_index is valid and not in cooldown
        def is_key_available(idx: int) -> bool:
            if idx not in self._nvidia_key_failures:
                return True
            failure_info = self._nvidia_key_failures[idx]
            # Check if key is in cooldown period
            if time.time() - failure_info['last_failure_time'] < self._nvidia_key_cooldown:
                return False
            # Reset failure count if cooldown passed
            failure_info['failure_count'] = 0
            return True
        
        # Use explicit key index if provided and available, otherwise find available key
        if key_index is not None:
            if key_index < 0 or key_index >= len(self.nvidia_keys):
                raise RuntimeError(f"Invalid key index {key_index}. Available keys: 0-{len(self.nvidia_keys)-1}")
            
            # Check if explicit key is available, otherwise find next available
            if is_key_available(key_index):
                selected_key = self.nvidia_keys[key_index]
                print(f"[AI] Using NVIDIA API key #{key_index + 1} of {len(self.nvidia_keys)} (explicit)")
            else:
                # Find next available key
                available_idx = None
                for i in range(len(self.nvidia_keys)):
                    if is_key_available(i):
                        available_idx = i
                        break
                if available_idx is None:
                    # All keys failed - reset all and try the first one
                    print("[AI] WARNING: All NVIDIA API keys in cooldown. Resetting and retrying first key.")
                    self._nvidia_key_failures.clear()
                    available_idx = 0
                key_index = available_idx
                selected_key = self.nvidia_keys[key_index]
                print(f"[AI] Explicit key #{key_index + 1} unavailable, using key #{key_index + 1} instead")
        else:
            # Round-robin key selection with failure awareness
            with self.nvidia_key_lock:
                # Try each key starting from current index
                keys_checked = 0
                selected_key = None
                while keys_checked < len(self.nvidia_keys):
                    current_idx = self.nvidia_key_index
                    self.nvidia_key_index = (self.nvidia_key_index + 1) % len(self.nvidia_keys)
                    
                    if is_key_available(current_idx):
                        key_index = current_idx
                        selected_key = self.nvidia_keys[key_index]
                        print(f"[AI] Using NVIDIA API key #{key_index + 1} of {len(self.nvidia_keys)} (round-robin)")
                        break
                    
                    keys_checked += 1
                
                if selected_key is None:
                    # All keys failed - reset all and use first
                    print("[AI] WARNING: All NVIDIA API keys in cooldown. Resetting and retrying.")
                    self._nvidia_key_failures.clear()
                    key_index = 0
                    selected_key = self.nvidia_keys[0]
                    self.nvidia_key_index = 1
                    print(f"[AI] Using NVIDIA API key #1 (fallback after all keys failed)")
        
        # Store the current key index for failure tracking
        self._current_nvidia_key_index = key_index
        
        # Create a new client with the selected key
        try:
            import openai
            return openai.OpenAI(
                api_key=selected_key,
                base_url="https://integrate.api.nvidia.com/v1",
                timeout=900.0  # Increased from 600s to handle large requests
            )
        except ImportError:
            raise RuntimeError("openai package not installed for NVIDIA")
    
    def _record_nvidia_key_failure(self, key_index: int, error_msg: str):
        """
        Record a failure for a specific NVIDIA API key.
        When a key fails too many times, it will be temporarily disabled.
        """
        if key_index not in self._nvidia_key_failures:
            self._nvidia_key_failures[key_index] = {
                'failure_count': 0,
                'last_failure_time': 0,
                'last_error': ''
            }
        
        self._nvidia_key_failures[key_index]['failure_count'] += 1
        self._nvidia_key_failures[key_index]['last_failure_time'] = time.time()
        self._nvidia_key_failures[key_index]['last_error'] = str(error_msg)[:100]
        
        failure_count = self._nvidia_key_failures[key_index]['failure_count']
        print(f"[AI] NVIDIA API key #{key_index + 1} failure #{failure_count}: {error_msg}")
        
        if failure_count >= self._nvidia_key_failure_threshold:
            print(f"[AI] WARNING: NVIDIA API key #{key_index + 1} marked as failing (>{self._nvidia_key_failure_threshold} failures). "
                  f"Will skip for {self._nvidia_key_cooldown//60} minutes.")
    
    def _call_nvidia(
        self,
        system_prompt: str,
        user_message: str,
        model: str,
        max_tokens: int,
        temperature: float,
        timeout: Optional[int] = None,
        history: Optional[List[Dict[str, str]]] = None,
        key_index: Optional[int] = None,
        use_streaming: bool = True
    ) -> Dict[str, Any]:
        """Call NVIDIA API (OpenAI-compatible) with timeout support and progress display.
        
        Args:
            key_index: Optional explicit key index (0-based). Use 0 for backend, 1 for frontend.
            use_streaming: Whether to use streaming mode. Note that inline streaming is
                disabled by default on Windows because print(flush=True) throws [Errno 22]
                when Rich has replaced sys.stdout. Use call_model_streaming() for real
                streaming with proper threading.
        """
        # For direct calls, respect the use_streaming parameter
        # Streaming for live file display goes through call_model_streaming() which is properly threaded
        if use_streaming:
            print("[AI] Streaming enabled for _call_nvidia - tokens will appear in real-time")
        # Use explicit or round-robin client selection for parallel execution
        client = self._get_nvidia_client(key_index=key_index)
        
        # Log request details
        total_chars = len(system_prompt) + len(user_message)
        print(f"[AI] NVIDIA request: model={model}, max_tokens={max_tokens}, temp={temperature}")
        print(f"[AI] Request size: {total_chars} chars (~{total_chars // 4} tokens)")
        
        try:
            messages = [{"role": "system", "content": system_prompt}]
            if history:
                messages.extend(history)
            messages.append({"role": "user", "content": user_message})
            
            # Estimate input tokens (rough approximation: ~4 chars per token)
            # Also account for message formatting overhead (~4 tokens per message)
            estimated_input_tokens = (total_chars // 4) + (len(messages) * 4)
            
            # Model context limits - dynamically adjust max_tokens to fit within limits
            MODEL_CONTEXT_LIMITS = {
                "qwen2.5-coder-7b-instruct": 32768,
                "qwen/qwen2.5-coder-7b-instruct": 32768,
                "qwen2.5-7b-instruct": 32768,
                "qwen/qwen2.5-7b-instruct": 32768,
                "llama-3.1-8b-instruct": 131072,
                "meta/llama-3.1-8b-instruct": 131072,
                "llama-3.2-3b-instruct": 131072,
                "meta/llama-3.2-3b-instruct": 131072,
                "mistral-nemo-12b-instruct": 131072,
                "mistralai/mistral-nemo-12b-instruct": 131072,
                "gemma-2-9b-it": 8192,
                "google/gemma-2-9b-it": 8192,
            }
            
            # Get context limit for this model (default to 32768 for unknown models)
            context_limit = MODEL_CONTEXT_LIMITS.get(model, 32768)
            
            # Calculate safe max_tokens with buffer for safety
            # Leave 500 tokens buffer for message formatting and safety margin
            safe_max_tokens = context_limit - estimated_input_tokens - 500
            
            if safe_max_tokens < 1000:
                # Input is too large - we need to truncate or fail gracefully
                print(f"[AI] WARNING: Input tokens ({estimated_input_tokens}) too large for model {model} (limit: {context_limit})")
                print(f"[AI] Reducing max_tokens from {max_tokens} to {max(1000, safe_max_tokens)}")
                safe_max_tokens = max(1000, safe_max_tokens)
            
            # Use the minimum of requested max_tokens and safe_max_tokens
            effective_max_tokens = min(max_tokens, safe_max_tokens)
            
            if effective_max_tokens != max_tokens:
                print(f"[AI] Adjusted max_tokens from {max_tokens} to {effective_max_tokens} (input: ~{estimated_input_tokens} tokens, limit: {context_limit})")
            
            # Build request parameters
            kwargs = {
                "model": model,
                "max_tokens": effective_max_tokens,
                "temperature": temperature,
                "top_p": 1.0,  # Changed to 1.0 for GLM-5
                "messages": messages,
                "stream": use_streaming  # Enable streaming for faster perceived response
            }
            
            # NOTE: Thinking mode DISABLED for GLM-5 because it generates internal
            # reasoning tokens that count toward max_tokens but aren't visible in output.
            # This was causing premature truncation. Re-enable if you need reasoning.
            # if "glm5" in model.lower() or "glm-5" in model.lower():
            #     kwargs["extra_body"] = {
            #         "chat_template_kwargs": {
            #             "enable_thinking": True,
            #             "clear_thinking": False
            #         }
            #     }
            
            # Use the larger of: passed timeout, or 300s default
            # Reduced from 900s — long timeouts mask stalled requests;
            # better to fail fast and let retry/fallback handle it
            effective_timeout = max(timeout, 300.0) if timeout else 300.0
            kwargs["timeout"] = effective_timeout
            
            print(f"[AI] Calling NVIDIA API (timeout: {effective_timeout}s, streaming={use_streaming})...")
            nvidia_api_start = time.time()
            
            if use_streaming:
                # STREAMING MODE: Show tokens as they arrive (like Kilo Code and other tools)
                stream = client.chat.completions.create(**kwargs)
                content_chunks = []
                finish_reason = None
                input_tokens = 0
                output_tokens = 0
                model_name = model
                
                print(f"\n{'='*60}")
                print(f"[AI RESPONSE - {model}]")
                print(f"{'='*60}")
                for chunk in stream:
                    if chunk.choices and len(chunk.choices) > 0:
                        delta = chunk.choices[0].delta
                        if delta and delta.content:
                            content_chunks.append(delta.content)
                            # Print each token/chunk as it arrives (real-time streaming visible to user)
                            print(delta.content, end="", flush=True)
                        
                        # Capture finish reason from the last chunk
                        if chunk.choices[0].finish_reason:
                            finish_reason = chunk.choices[0].finish_reason
                    
                    # Capture usage from the last chunk if available
                    if hasattr(chunk, 'usage') and chunk.usage:
                        input_tokens = chunk.usage.prompt_tokens if hasattr(chunk.usage, 'prompt_tokens') else 0
                        output_tokens = chunk.usage.completion_tokens if hasattr(chunk.usage, 'completion_tokens') else 0
                    
                    # Capture model name
                    if hasattr(chunk, 'model') and chunk.model:
                        model_name = chunk.model
                
                content = "".join(content_chunks)
                print(f"\n{'='*60}")
                print(f"[END RESPONSE - {len(content)} chars]")
                print(f"{'='*60}\n")
                
                nvidia_api_duration = time.time() - nvidia_api_start
                print(f"[AI] NVIDIA streaming response received in {nvidia_api_duration:.1f}s ({nvidia_api_duration/60:.1f} min)")
                
                # Estimate tokens if not provided in stream
                if output_tokens == 0:
                    output_tokens = len(content) // 4
                if input_tokens == 0:
                    input_tokens = total_chars // 4
                
                return {
                    "content": content,
                    "model": model_name,
                    "finish_reason": finish_reason,
                    "usage": {
                        "input_tokens": input_tokens,
                        "output_tokens": output_tokens
                    }
                }
            else:
                # NON-STREAMING MODE: Wait for full response
                with _WaitingTimer(label=f"NVIDIA {model}", interval=10.0):
                    response = client.chat.completions.create(**kwargs)
                nvidia_api_duration = time.time() - nvidia_api_start
                print(f"[AI] NVIDIA API response received in {nvidia_api_duration:.1f}s ({nvidia_api_duration/60:.1f} min)")
                
                # Check if response is valid
                if response is None:
                    raise RuntimeError(f"NVIDIA API returned None response for model: {model}")
                
                if not hasattr(response, 'choices') or response.choices is None:
                    raise RuntimeError(f"NVIDIA API response missing 'choices' for model: {model}")
                
                if len(response.choices) == 0:
                    raise RuntimeError(f"NVIDIA API returned empty choices for model: {model}")
                
                if not hasattr(response.choices[0], 'message') or response.choices[0].message is None:
                    raise RuntimeError(f"NVIDIA API response missing 'message' for model: {model}")
                
                content = response.choices[0].message.content
                
                # Handle "thinking" models like z-ai/glm4.7 that return reasoning_content instead of content
                if content is None:
                    # Check for reasoning_content (used by thinking models)
                    if hasattr(response.choices[0].message, 'reasoning_content') and response.choices[0].message.reasoning_content:
                        content = response.choices[0].message.reasoning_content
                        print(f"[AI] NVIDIA using reasoning_content (thinking model): {len(content)} characters")
                    else:
                        raise RuntimeError(f"NVIDIA API response missing 'content' for model: {model}")
                
                print(f"[AI] NVIDIA response content length: {len(content)} characters")
                
                finish_reason = response.choices[0].finish_reason if response.choices else None
                print(f"[AI] NVIDIA DEBUG: finish_reason='{finish_reason}', completion_tokens={response.usage.completion_tokens if response.usage else 0}, max_tokens={max_tokens}")
                
                return {
                    "content": content,
                    "model": response.model,
                    "finish_reason": finish_reason,
                    "usage": {
                        "input_tokens": response.usage.prompt_tokens if response.usage else 0,
                        "output_tokens": response.usage.completion_tokens if response.usage else 0
                    }
                }
        except Exception as e:
            import traceback
            error_details = f"{str(e)}\n\nTraceback:\n{traceback.format_exc()}"
            print(f"[AI] NVIDIA API ERROR: {error_details}")
            
            # Record failure for the current key to enable graceful fallback
            if hasattr(self, '_current_nvidia_key_index'):
                self._record_nvidia_key_failure(self._current_nvidia_key_index, str(e))
            
            raise RuntimeError(f"NVIDIA API call failed: {error_details}")
    
    def _call_modal(
        self,
        system_prompt: str,
        user_message: str,
        model: str,
        max_tokens: int,
        temperature: float,
        timeout: Optional[int] = None,
        history: Optional[List[Dict[str, str]]] = None,
        use_streaming: bool = True
    ) -> Dict[str, Any]:
        """Call Modal API (OpenAI-compatible) with streaming and timeout support"""
        client = self.clients.get("modal")
        if client is None:
            raise RuntimeError("Modal client not initialized. Check MODAL_API_KEY in .env")
        
        # Use the model from env if not specified
        if not model or model == "default":
            model = os.getenv("MODAL_MODEL", "zai-org/GLM-5-FP8")
        
        # Log context size for debugging
        total_chars = len(system_prompt) + len(user_message)
        estimated_tokens = total_chars // 4
        print(f"[AI] Modal request: model={model}, size={total_chars} chars (~{estimated_tokens} tokens), streaming={use_streaming}")
        
        try:
            # Build request parameters
            kwargs = {
                "model": model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message}
                ],
                "stream": use_streaming
            }
            
            if timeout is not None:
                kwargs["timeout"] = timeout
            
            modal_start = time.time()
            
            if use_streaming:
                # STREAMING MODE: Show AI response as it generates
                stream = client.chat.completions.create(**kwargs)
                content_chunks = []
                finish_reason = None
                input_tokens = 0
                output_tokens = 0
                model_name = model
                
                print(f"\n{'='*60}")
                print(f"[AI RESPONSE - {model}]")
                print(f"{'='*60}")
                for chunk in stream:
                    if chunk.choices and len(chunk.choices) > 0:
                        delta = chunk.choices[0].delta
                        if delta and delta.content:
                            content_chunks.append(delta.content)
                            # Print each token as it arrives (real-time streaming)
                            print(delta.content, end="", flush=True)
                        
                        if chunk.choices[0].finish_reason:
                            finish_reason = chunk.choices[0].finish_reason
                    
                    if hasattr(chunk, 'usage') and chunk.usage:
                        input_tokens = chunk.usage.prompt_tokens if hasattr(chunk.usage, 'prompt_tokens') else 0
                        output_tokens = chunk.usage.completion_tokens if hasattr(chunk.usage, 'completion_tokens') else 0
                    
                    if hasattr(chunk, 'model') and chunk.model:
                        model_name = chunk.model
                
                content = "".join(content_chunks)
                print(f"\n{'='*60}")
                print(f"[END RESPONSE - {len(content)} chars]")
                print(f"{'='*60}\n")
                
                duration = time.time() - modal_start
                print(f"[AI] Modal streaming response in {duration:.1f}s")
                
                if output_tokens == 0:
                    output_tokens = len(content) // 4
                if input_tokens == 0:
                    input_tokens = total_chars // 4
                
                return {
                    "content": content,
                    "model": model_name,
                    "finish_reason": finish_reason,
                    "usage": {
                        "input_tokens": input_tokens,
                        "output_tokens": output_tokens
                    }
                }
            else:
                # NON-STREAMING MODE
                response = client.chat.completions.create(**kwargs)
            
            # Check if response is valid
            if response is None:
                raise RuntimeError(f"Modal API returned None response for model: {model}")
            
            if not hasattr(response, 'choices') or response.choices is None:
                raise RuntimeError(f"Modal API response missing 'choices' for model: {model}")
            
            if len(response.choices) == 0:
                raise RuntimeError(f"Modal API returned empty choices for model: {model}")
            
            if not hasattr(response.choices[0], 'message') or response.choices[0].message is None:
                raise RuntimeError(f"Modal API response missing 'message' for model: {model}")
            
            if not hasattr(response.choices[0].message, 'content') or response.choices[0].message.content is None:
                # Check for reasoning_content field (used by some models like GLM-5)
                if hasattr(response.choices[0].message, 'reasoning_content') and response.choices[0].message.reasoning_content:
                    content = response.choices[0].message.reasoning_content
                else:
                    raise RuntimeError(f"Modal API response missing 'content' for model: {model}")
            else:
                content = response.choices[0].message.content
            
            return {
                "content": content,
                "model": response.model,
                "finish_reason": response.choices[0].finish_reason if response.choices else None,
                "usage": {
                    "input_tokens": response.usage.prompt_tokens if response.usage else 0,
                    "output_tokens": response.usage.completion_tokens if response.usage else 0
                }
            }
        except Exception as e:
            import traceback
            error_details = f"{str(e)}\n\nTraceback:\n{traceback.format_exc()}"
            raise RuntimeError(f"Modal API call failed: {error_details}")
    
    def estimate_tokens(self, text: str) -> int:
        """Rough token estimation (4 chars ≈ 1 token)"""
        return len(text) // 4

    # ================================================================
    # TOOL-BASED GENERATION (replaces markdown extraction)
    # ================================================================

    def call_model_with_tools(
        self,
        system_prompt: str,
        user_message: str,
        model: str,
        provider: str = "anthropic",
        max_tokens: int = 8000,
        temperature: float = 0.2,
        tool_handler=None,
        agent_name: Optional[str] = None,
        timeout: Optional[int] = None,
        key_index: Optional[int] = None,
        max_tool_rounds: int = 50,
    ) -> Dict[str, Any]:
        """
        Call AI model with tool support for direct file generation.

        Instead of returning markdown content for regex extraction,
        this method handles read_file/patch_file/write_file/create_directory tool calls
        in an agentic loop until the model signals completion.

        Args:
            system_prompt: System prompt (will be prefixed with tool-use instructions)
            user_message: User message / task description
            model: Model name
            provider: Provider ('anthropic', 'openai', 'nvidia', 'openrouter', 'modal')
            max_tokens: Max tokens per API call
            temperature: Generation temperature
            tool_handler: ToolHandler instance that executes the tools
            agent_name: Agent name for key selection
            timeout: Timeout in seconds
            key_index: Optional key index for NVIDIA
            max_tool_rounds: Max rounds of tool call loops (safety limit)

        Returns:
            Dict with:
                'files_written': List[str] - paths of files created
                'files_patched': List[str] - paths of files edited in place
                'files_read': List[str] - paths of files inspected
                'touched_files': List[str] - union of created/edited paths
                'directories_created': List[str] - paths of dirs created
                'total_tool_calls': int - number of tool calls made
                'total_api_rounds': int - number of API round trips
                'text_content': str - any non-tool text the model produced
                'model': str - model used
                'usage': dict - token usage
        """
        from .core.tool_handler import ToolHandler as TH

        if tool_handler is None:
            raise ValueError("tool_handler is required for call_model_with_tools")

        provider = provider.lower()
        original_provider = provider
        original_model = model
        if provider not in self.clients:
            if not self.clients:
                raise RuntimeError("No AI providers configured. Please check your .env file.")
            new_provider = list(self.clients.keys())[0]
            print(f"[WARNING] Provider {provider} not initialized. Falling back to {new_provider}")
            provider = new_provider
            # Also select an appropriate model for the new provider
            model = self._get_default_model_for_provider(provider, model)
            if model != original_model:
                print(f"[AI] Switched model from {original_model} to {model} for provider {provider}")

        # Apply rate limiting
        self._apply_rate_limit(provider)

        # Get tool definitions in the correct format
        tools = TH.get_tools_for_provider(provider)

        # Prepend tool-use instructions to system prompt
        from .core.tool_handler import TOOL_USE_PROMPT_PREFIX
        enhanced_system_prompt = TOOL_USE_PROMPT_PREFIX + system_prompt

        # Truncate if needed
        if not self._check_context_window(provider, model, enhanced_system_prompt, user_message):
            enhanced_system_prompt, user_message = self._truncate_to_fit_context(
                provider, enhanced_system_prompt, user_message, model
            )

        print(f"[AI-TOOLS] Starting tool-based generation: provider={provider}, model={model}")
        print(f"[AI-TOOLS] System prompt: {len(enhanced_system_prompt)} chars, User msg: {len(user_message)} chars")

        # Route to provider-specific tool loop
        if provider == "anthropic":
            return self._tool_loop_anthropic(
                enhanced_system_prompt, user_message, model, max_tokens,
                temperature, tools, tool_handler, timeout, max_tool_rounds
            )
        else:
            # OpenAI-compatible loop for NVIDIA, OpenRouter, OpenAI, Modal
            return self._tool_loop_openai_compat(
                enhanced_system_prompt, user_message, model, max_tokens,
                temperature, tools, tool_handler, provider, agent_name,
                timeout, key_index, max_tool_rounds
            )

    def _tool_loop_anthropic(
        self,
        system_prompt: str,
        user_message: str,
        model: str,
        max_tokens: int,
        temperature: float,
        tools: list,
        tool_handler,
        timeout: Optional[int],
        max_tool_rounds: int
    ) -> Dict[str, Any]:
        """
        Anthropic tool-use loop.

        Flow:
        1. Send initial request with tools
        2. If response contains tool_use blocks, execute them
        3. Send tool_result blocks back
        4. Repeat until stop_reason is 'end_turn' or max rounds
        """
        client = self.clients.get("anthropic")
        if not client:
            raise RuntimeError("Anthropic client not initialized")

        messages = [{"role": "user", "content": user_message}]
        text_content = ""
        total_usage = {'input_tokens': 0, 'output_tokens': 0}

        for round_num in range(max_tool_rounds):
            tool_handler.summary.total_api_rounds += 1
            start_time = time.time()

            try:
                print(f"[AI-TOOLS] Anthropic round {round_num + 1}: calling API...")
                with _WaitingTimer(label=f"Anthropic round {round_num + 1}", interval=10.0):
                    response = client.messages.create(
                        model=model,
                        max_tokens=max_tokens,
                        temperature=temperature,
                        system=system_prompt,
                        messages=messages,
                        tools=tools
                    )
            except Exception as e:
                print(f"[AI-TOOLS] Anthropic API error on round {round_num + 1}: {e}")
                raise

            duration = time.time() - start_time
            print(f"[AI-TOOLS] Anthropic round {round_num + 1}: done in {duration:.1f}s, "
                  f"stop_reason={response.stop_reason}")

            # Track usage
            if response.usage:
                total_usage['input_tokens'] += response.usage.input_tokens
                total_usage['output_tokens'] += response.usage.output_tokens

            # Process response content blocks
            tool_results = []
            assistant_content = []

            for block in response.content:
                if block.type == "text":
                    text_content += block.text
                    assistant_content.append(block)
                elif block.type == "tool_use":
                    assistant_content.append(block)
                    # Execute the tool
                    try:
                        args = block.input if isinstance(block.input, dict) else json.loads(block.input)
                    except (json.JSONDecodeError, TypeError):
                        args = block.input or {}

                    result = tool_handler.execute_tool(
                        name=block.name,
                        arguments=args,
                        tool_use_id=block.id
                    )

                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": result.result
                    })

            if tool_handler.summary.task_completed:
                print(f"[AI-TOOLS] Anthropic task_complete received after {round_num + 1} rounds")
                break

            # If no tool calls, we're done
            if not tool_results or response.stop_reason == "end_turn":
                if tool_results:
                    # Execute remaining tool results but don't continue loop
                    pass
                print(f"[AI-TOOLS] Anthropic generation complete after {round_num + 1} rounds")
                break

            # Add assistant response and tool results to conversation
            messages.append({"role": "assistant", "content": assistant_content})
            messages.append({"role": "user", "content": tool_results})

        return self._build_tool_response(tool_handler, text_content, model, total_usage)

    def _tool_loop_openai_compat(
        self,
        system_prompt: str,
        user_message: str,
        model: str,
        max_tokens: int,
        temperature: float,
        tools: list,
        tool_handler,
        provider: str,
        agent_name: Optional[str],
        timeout: Optional[int],
        key_index: Optional[int],
        max_tool_rounds: int
    ) -> Dict[str, Any]:
        """
        OpenAI-compatible tool-use loop (works with NVIDIA, OpenRouter, OpenAI, Modal).

        Flow:
        1. Send initial request with tools
        2. If response has tool_calls, execute them
        3. Send tool results as 'tool' role messages
        4. Repeat until no more tool_calls or max rounds
        """
        # Get the client based on provider
        client = self._get_openai_compat_client(provider, agent_name, model, key_index)
        if not client:
            raise RuntimeError(f"{provider} client not initialized")

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message}
        ]
        text_content = ""
        total_usage = {'input_tokens': 0, 'output_tokens': 0}

        for round_num in range(max_tool_rounds):
            tool_handler.summary.total_api_rounds += 1
            start_time = time.time()

            kwargs = {
                "model": model,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "messages": messages,
                "tools": tools,
            }

            # Provider-specific timeout
            effective_timeout = timeout
            if provider == "nvidia":
                effective_timeout = max(timeout or 0, 900)
                kwargs["timeout"] = effective_timeout
                kwargs["top_p"] = 1.0

            try:
                print(f"[AI-TOOLS] {provider} round {round_num + 1}: calling API ({model})...")
                with _WaitingTimer(label=f"{provider} round {round_num + 1}", interval=10.0):
                    response = client.chat.completions.create(**kwargs)
            except Exception as e:
                error_str = str(e).lower()
                # If the model doesn't support tool use, raise with clear message
                if 'tool' in error_str and ('not supported' in error_str or 'unsupported' in error_str or 'invalid' in error_str):
                    raise RuntimeError(
                        f"TOOL_USE_NOT_SUPPORTED: Model {model} on {provider} does not support tool use. "
                        f"Falling back to markdown extraction. Error: {e}"
                    )
                print(f"[AI-TOOLS] {provider} API error on round {round_num + 1}: {e}")
                raise

            duration = time.time() - start_time
            choice = response.choices[0] if response.choices else None

            if not choice:
                print(f"[AI-TOOLS] {provider} returned empty choices on round {round_num + 1}")
                break

            print(f"[AI-TOOLS] {provider} round {round_num + 1}: {duration:.1f}s, "
                  f"finish_reason={choice.finish_reason}")

            # Track usage
            if response.usage:
                total_usage['input_tokens'] += response.usage.prompt_tokens or 0
                total_usage['output_tokens'] += response.usage.completion_tokens or 0

            message = choice.message

            # Collect text content
            if message.content:
                text_content += message.content

            # Check for tool calls
            if not message.tool_calls:
                print(f"[AI-TOOLS] {provider} generation complete after {round_num + 1} rounds "
                      f"(no more tool calls)")
                break

            # Add assistant message to history (with tool calls)
            messages.append(message)

            # Execute each tool call and send results back
            round_results = []
            for tool_call in message.tool_calls:
                func = tool_call.function
                try:
                    args = json.loads(func.arguments) if isinstance(func.arguments, str) else func.arguments
                except json.JSONDecodeError:
                    args = {}

                result = tool_handler.execute_tool(
                    name=func.name,
                    arguments=args,
                    tool_use_id=tool_call.id
                )
                round_results.append(result)

                # Add tool result to messages
                messages.append({
                    "role": "tool",
                    "tool_call_id": tool_call.id,
                    "content": result.result
                })

            if tool_handler.summary.task_completed:
                print(f"[AI-TOOLS] {provider} task_complete received after {round_num + 1} rounds")
                break

            # If finish_reason indicates we should stop
            if choice.finish_reason == "stop":
                print(f"[AI-TOOLS] {provider} signaled stop after {round_num + 1} rounds")
                break

        return self._build_tool_response(tool_handler, text_content, model, total_usage)

    def _get_openai_compat_client(self, provider: str, agent_name: Optional[str],
                                   model: str, key_index: Optional[int]):
        """Get the appropriate OpenAI-compatible client for a provider"""
        if provider == "nvidia":
            return self._get_nvidia_client(key_index=key_index)
        elif provider == "openrouter":
            # Build client with correct API key
            if agent_name and agent_name in self.agent_keys:
                api_key = self.agent_keys.get(agent_name)
            else:
                api_key = self.openrouter_keys.get(model) or os.getenv("OPENROUTER_API_KEY")
            if not api_key:
                raise RuntimeError(f"No OpenRouter API key for model: {model}")
            import openai
            return openai.OpenAI(api_key=api_key, base_url="https://openrouter.ai/api/v1")
        elif provider == "openai":
            return self.clients.get("openai")
        elif provider == "modal":
            return self.clients.get("modal")
        else:
            return self.clients.get(provider)

    @staticmethod
    def _build_tool_response(tool_handler, text_content: str, model: str,
                              usage: Dict[str, int]) -> Dict[str, Any]:
        """Build the final response dict from tool execution results"""
        summary = tool_handler.summary
        touched_files = list(dict.fromkeys(list(summary.files_written) + list(summary.files_patched)))
        print(f"[AI-TOOLS] Generation summary: {len(touched_files)} touched files, "
              f"{len(summary.files_written)} written, {len(summary.files_patched)} patched, "
              f"{len(summary.files_read)} read, {summary.total_tool_calls} tool calls, "
              f"{summary.total_api_rounds} API rounds")
        if summary.errors:
            print(f"[AI-TOOLS] Errors: {summary.errors}")

        return {
            "files_written": list(summary.files_written),
            "files_patched": list(summary.files_patched),
            "files_read": list(summary.files_read),
            "touched_files": touched_files,
            "directories_created": list(summary.directories_created),
            "directories_listed": list(summary.directories_listed),
            "paths_deleted": list(summary.paths_deleted),
            "search_queries": list(summary.search_queries),
            "commands_run": list(summary.commands_run),
            "total_tool_calls": summary.total_tool_calls,
            "total_api_rounds": summary.total_api_rounds,
            "errors": list(summary.errors),
            "task_completed": bool(summary.task_completed),
            "completion_summary": summary.completion_summary,
            "text_content": text_content,
            "model": model,
            "usage": usage,
            # Keep backward compatible 'content' key with the text portion
            "content": text_content,
        }


# Singleton instance
_ai_interface: Optional[AIInterface] = None


def get_ai_interface() -> AIInterface:
    """Get or create AI interface singleton (multi-provider)"""
    global _ai_interface
    
    if _ai_interface is None:
        _ai_interface = AIInterface()
    
    return _ai_interface
