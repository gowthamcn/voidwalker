"""Ollama model provider integration.

Wraps ``langchain_ollama.ChatOllama`` to provide a consistent interface
for local model inference. Provider initialization is separate from
model invocation: creating the client does not verify service reachability.
"""

from __future__ import annotations

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.outputs import ChatResult
from langchain_ollama import ChatOllama

from voidwalker.config import Settings
from voidwalker.errors import (
    ModelInvocationError,
    ProviderInitializationError,
)
from voidwalker.models import ModelProvider, ModelResponse, ModelType


class OllamaProvider:
    """Ollama local model provider.

    Args:
        base_url: Ollama server base URL (e.g. ``http://localhost:11434``).
        model: Model name (default ``qwen3:4b``).
        temperature: Sampling temperature (0.0 to 1.0+).
        request_timeout: Request timeout in seconds.
        max_retries: Maximum number of retry attempts.

    Raises:
        ProviderInitializationError: If the Ollama client cannot be created.
    """

    def __init__(
        self,
        base_url: str = "http://localhost:11434",
        model: str = "qwen3:4b",
        temperature: float = 0.7,
        request_timeout: int = 120,
        max_retries: int = 3,
    ) -> None:
        self.base_url = base_url
        self.model = model
        self.temperature = temperature
        self.request_timeout = request_timeout
        self.max_retries = max_retries
        self._client: ChatOllama | None = None

        try:
            self._client = ChatOllama(
                base_url=base_url,
                model=model,
                temperature=temperature,
                timeout=request_timeout,
                max_retries=max_retries,
            )
        except Exception as exc:  # noqa: BLE001 - wrap all init failures
            raise ProviderInitializationError(  # noqa: TRY003
                f"Failed to initialize Ollama provider at {base_url}: {exc}"
            ) from exc

    @property
    def provider_name(self) -> ModelProvider:
        """Return the provider identifier."""
        return ModelProvider.OLLAMA

    @property
    def model_name(self) -> str:
        """Return the configured model name."""
        return self.model

    def is_initialized(self) -> bool:
        """Return True if the underlying client was created successfully.

        This does NOT verify that the Ollama service is reachable;
        it only confirms the client object exists.
        """
        return self._client is not None

    def invoke(self, prompt: str) -> ModelResponse:
        """Invoke the Ollama model synchronously.

        Args:
            prompt: User prompt text.

        Returns:
            A standardized ``ModelResponse``.

        Raises:
            ProviderInitializationError: If the client was not initialized.
            ModelInvocationError: If the invocation fails.
        """
        if self._client is None:
            raise ProviderInitializationError(  # noqa: TRY003
                "Ollama client is not initialized."
            )

        try:
            result: ChatResult = self._client.generate([[HumanMessage(content=prompt)]])
            generations = result.generations
            if not generations or not generations[0]:
                raise ModelInvocationError(  # noqa: TRY003, TRY301
                    f"Ollama invocation returned no generations for model {self.model}."
                )
            message: AIMessage = generations[0][0].message
            return ModelResponse(
                content=message.content,
                provider=ModelProvider.OLLAMA,
                model=self.model,
                model_type=ModelType.CHAT,
                raw={
                    "llm_output": result.llm_output,
                    "generation_info": (
                        generations[0][0].generation_info
                        if generations[0][0].generation_info
                        else None
                    ),
                },
            )
        except Exception as exc:  # noqa: BLE001 - wrap invocation failures
            raise ModelInvocationError(  # noqa: TRY003
                f"Ollama invocation failed for model {self.model}: {exc}"
            ) from exc

    async def ainvoke(self, prompt: str) -> ModelResponse:
        """Invoke the Ollama model asynchronously.

        Args:
            prompt: User prompt text.

        Returns:
            A standardized ``ModelResponse``.

        Raises:
            ProviderInitializationError: If the client was not initialized.
            ModelInvocationError: If the invocation fails.
        """
        if self._client is None:
            raise ProviderInitializationError(  # noqa: TRY003
                "Ollama client is not initialized."
            )

        try:
            result: ChatResult = await self._client.agenerate([[HumanMessage(content=prompt)]])
            generations = result.generations
            if not generations or not generations[0]:
                raise ModelInvocationError(  # noqa: TRY003, TRY301
                    f"Ollama async invocation returned no generations for model {self.model}."
                )
            message: AIMessage = generations[0][0].message
            return ModelResponse(
                content=message.content,
                provider=ModelProvider.OLLAMA,
                model=self.model,
                model_type=ModelType.CHAT,
                raw={
                    "llm_output": result.llm_output,
                    "generation_info": (
                        generations[0][0].generation_info
                        if generations[0][0].generation_info
                        else None
                    ),
                },
            )
        except Exception as exc:  # noqa: BLE001 - wrap invocation failures
            raise ModelInvocationError(  # noqa: TRY003
                f"Ollama async invocation failed for model {self.model}: {exc}"
            ) from exc

    @classmethod
    def from_settings(cls, settings: Settings) -> OllamaProvider:
        """Create an OllamaProvider from application settings.

        Args:
            settings: VOIDWALKER application settings.

        Returns:
            A configured OllamaProvider instance.
        """
        return cls(
            base_url=settings.ollama_base_url,
            model=settings.ollama_model,
            temperature=settings.temperature,
            request_timeout=settings.request_timeout,
            max_retries=settings.max_retries,
        )
