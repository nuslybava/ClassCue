
from typing import TypeVar

import ollama
from pydantic import BaseModel, ValidationError

from classcue.settings import Settings


T = TypeVar("T", bound=BaseModel)


class AIProviderError(RuntimeError):
    pass


class OllamaProvider:

    def __init__(
        self,
        config: Settings,
        max_attempts: int = 3,
    ):
        if max_attempts < 1:
            raise ValueError("At least one attempt is required.")

        self._config = config
        self._max_attempts = max_attempts

        self._client = ollama.Client(
            host=config.ollama_host,
            timeout=config.ai_timeout,
        )

    def health_check(self) -> bool:
        try:
            response = self._client.list()

            available_models = {
                model.model
                for model in response.models
            }

            return self._config.ollama_model in available_models

        except Exception:
            return False

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
    ) -> T:

        messages = [
            {
                "role": "system",
                "content": system_prompt,
            },
            {
                "role": "user",
                "content": user_prompt,
            },
        ]

        last_error: Exception | None = None

        for attempt in range(self._max_attempts):

            try:
                response = self._client.chat(
                    model=self._config.ollama_model,
                    messages=messages,
                    format=response_model.model_json_schema(),
                    options={
                        "temperature": self._config.ai_temperature,
                        "num_ctx": 8192,
                        "num_predict": 2048,
                    },
                    stream=False,
                )

                content = response.message.content

                if not content or not content.strip():
                    raise AIProviderError(
                        "The AI returned an empty response."
                    )

                return response_model.model_validate_json(
                    content
                )

            except ValidationError as exc:
                last_error = exc

                if attempt + 1 < self._max_attempts:
                    messages.append({
                        "role": "user",
                        "content": (
                            "Your previous response did not "
                            "match the required JSON schema. "
                            "Return a complete and valid JSON "
                            "object with all required fields. "
                            "Do not include markdown or "
                            "additional commentary."
                        ),
                    })

            except ollama.ResponseError as exc:
                raise AIProviderError(
                    f"Ollama request failed "
                    f"(status: {exc.status_code}). "
                    "Verify the model is installed "
                    "and Ollama is running."
                ) from exc

            except Exception as exc:
                last_error = exc

        raise AIProviderError(
            "Unable to obtain a valid AI response "
            f"after {self._max_attempts} attempts."
        ) from last_error
