"""Hosted OpenAI-compatible model provider integration.

Wraps ``langchain_openai.ChatOpenAI`` to provide a consistent interface
for hosted model inference. The API key is loaded from settings and is
never logged or included in error messages.

Provider initialization is separate from model invocation: creating the
client does not verify service reachability.
"""

from __future__ import annotations

from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.outputs import ChatResult
from langchain_openai import ChatOpenAI

from voidwalker.config import Settings
from voidwalker.errors import (
    MissingCredentialError,
    ModelInvocationError,
    ProviderInitializationError,
)
from voidwalker.models import ModelProvider, ModelResponse, ModelType


class HostedProvider:
    """Hosted OpenAI-compatible model provider.

    Args:
        api_key: API key for the hosted provider (required).
        base_url: Optional base URL for the OpenAI-compatible API.
            If omitted, the provider's default base URL is used.
        model: Model name (required).
        temperature: Sampling temperature (0.0 to 1.0+).
        request_timeout: Request timeout in seconds.
        max_retries: Maximum number of retry attempts.

    Raises:
        MissingCredentialError: If ``api_key`` or ``model`` is missing.
        ProviderInitializationError: If the hosted client cannot be created.
    """

    def __init__(
        self,
        api_key: str,
        model: str,
        base_url: str | None = None,
        temperature: float = 0.7,
        request_timeout: int = 120,
        max_retries: int = 3,
    ) -> None:
        if not api_key:
            raise MissingCredentialError(  # noqa: TRY003
                "Hosted provider requires an API key."
            )
        if not model:
            raise MissingCredentialError(  # noqa: TRY003
                "Hosted provider requires a model name."
            )

        self.api_key = api_key
        self.base_url = base_url
        self.model = model
        self.temperature = temperature
        self.request_timeout = request_timeout
        self.max_retries = max_retries
        self._client: ChatOpenAI | None = None

        try:
            self._client = ChatOpenAI(
                api_key=api_key,
                base_url=base_url,
                model=model,
                temperature=temperature,
                timeout=request_timeout,
                max_retries=max_retries,
            )
        except Exception as exc:  # noqa: BLE001 - wrap all init failures
            raise ProviderInitializationError(  # noqa: TRY003
                f"Failed to initialize hosted provider for model {model}: {exc}"
            ) from exc

    @property
    def provider_name(self) -> ModelProvider:
        """Return the provider identifier."""
        return ModelProvider.HOSTED

    @property
    def model_name(self) -> str:
        """Return the configured model name."""
        return self.model

    def is_initialized(self) -> bool:
        """Return True if the underlying client was created successfully.

        This does NOT verify that the hosted service is reachable;
        it only confirms the client object exists.
        """
        return self._client is not None

    def invoke(self, prompt: str) -> ModelResponse:
        """Invoke the hosted model synchronously.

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
                "Hosted client is not initialized."
            )

        try:
            result: ChatResult = self._client.generate([[HumanMessage(content=prompt)]])
            generations = result.generations
            if not generations or not generations[0]:
                raise ModelInvocationError(  # noqa: TRY003, TRY301
                    f"Hosted invocation returned no generations for model {self.model}."
                )
            message: AIMessage = generations[0][0].message
            return ModelResponse(
                content=message.content,
                provider=ModelProvider.HOSTED,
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
                f"Hosted invocation failed for model {self.model}: {exc}"
            ) from exc

    async def ainvoke(self, prompt: str) -> ModelResponse:
        """Invoke the hosted model asynchronously.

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
                "Hosted client is not initialized."
            )

        try:
            result: ChatResult = await self._client.agenerate([[HumanMessage(content=prompt)]])
            generations = result.generations
            if not generations or not generations[0]:
                raise ModelInvocationError(  # noqa: TRY003, TRY301
                    f"Hosted async invocation returned no generations for model {self.model}."
                )
            message: AIMessage = generations[0][0].message
            return ModelResponse(
                content=message.content,
                provider=ModelProvider.HOSTED,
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
                f"Hosted async invocation failed for model {self.model}: {exc}"
            ) from exc

    @classmethod
    def from_settings(cls, settings: Settings) -> HostedProvider:
        """Create a HostedProvider from application settings.

        Args:
            settings: VOIDWALKER application settings.

        Returns:
            A configured HostedProvider instance.

        Raises:
            MissingCredentialError: If the hosted API key or model name
                is not configured.
        """
        return cls(
            api_key=settings.hosted_model_api_key or "",
            model=settings.hosted_model_name or "",
            base_url=settings.hosted_model_base_url,
            temperature=settings.temperature,
            request_timeout=settings.request_timeout,
            max_retries=settings.max_retries,
        )
