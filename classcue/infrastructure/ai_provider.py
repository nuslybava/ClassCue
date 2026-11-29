from typing import TypeVar
import json
import time

import httpx
import ollama

from pydantic import BaseModel, ValidationError

from classcue.settings import Settings


T = TypeVar("T", bound=BaseModel)


class AIProviderError(RuntimeError):
    pass


class GeminiProvider:

    BASE_URL = (
        "https://generativelanguage.googleapis.com/v1beta"
    )

    def __init__(
        self,
        config: Settings,
        max_attempts: int = 3,
    ):
        self._config = config
        self._max_attempts = max_attempts

        if not config.gemini_api_key:
            raise AIProviderError(
                "GEMINI_API_KEY is not configured."
            )

        self._headers = {
            "x-goog-api-key": config.gemini_api_key,
            "Content-Type": "application/json",
        }

    def health_check(self) -> bool:
        try:
            response = httpx.get(
                (
                    f"{self.BASE_URL}/models/"
                    f"{self._config.gemini_model}"
                ),
                headers=self._headers,
                timeout=30,
            )

            return response.status_code == 200

        except Exception:
            return False

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
    ) -> T:

        schema = json.dumps(
            response_model.model_json_schema(),
            ensure_ascii=False,
        )

        prompt = (
            f"{user_prompt}\n\n"
            "Return only a valid JSON object matching "
            "the following JSON schema.\n"
            "Include every required field.\n"
            "Do not include markdown or commentary.\n\n"
            f"{schema}"
        )

        url = (
            f"{self.BASE_URL}/models/"
            f"{self._config.gemini_model}:generateContent"
        )

        last_error: Exception | None = None

        for attempt in range(self._max_attempts):

            payload = {
                "systemInstruction": {
                    "parts": [
                        {"text": system_prompt}
                    ]
                },
                "contents": [
                    {
                        "role": "user",
                        "parts": [
                            {"text": prompt}
                        ],
                    }
                ],
                "generationConfig": {
                    "temperature": (
                        self._config.ai_temperature
                    ),
                    "responseMimeType": "application/json",
                    "maxOutputTokens": 8192,
                },
            }

            try:
                response = httpx.post(
                    url,
                    headers=self._headers,
                    json=payload,
                    timeout=self._config.ai_timeout,
                )

                if response.status_code in (
                    429, 500, 502, 503, 504
                ):
                    last_error = AIProviderError(
                        "Gemini temporarily unavailable "
                        f"(HTTP {response.status_code})."
                    )

                    if attempt + 1 < self._max_attempts:
                        time.sleep(5 * (attempt + 1))

                    continue

                if response.status_code != 200:
                    raise AIProviderError(
                        "Gemini request failed "
                        f"(HTTP {response.status_code}). "
                        "Check the API key, model name "
                        "and API permissions."
                    )

                data = response.json()

                candidates = data.get("candidates", [])

                if not candidates:
                    raise AIProviderError(
                        "Gemini returned no candidates."
                    )

                candidate = candidates[0]

                parts = candidate.get(
                    "content", {}
                ).get("parts", [])

                content = "".join(
                    part.get("text", "")
                    for part in parts
                    if not part.get("thought", False)
                ).strip()

                if not content:
                    raise AIProviderError(
                        "Gemini returned an empty response."
                    )

                if content.startswith("```"):
                    lines = content.splitlines()

                    if lines:
                        lines = lines[1:]

                    if lines and lines[-1].strip() == "```":
                        lines = lines[:-1]

                    content = "\n".join(lines).strip()

                return response_model.model_validate_json(
                    content
                )

            except ValidationError as exc:
                last_error = exc

                prompt += (
                    "\n\nThe response must strictly match "
                    "the required JSON schema. Include all "
                    "required fields and correct data types."
                )

            except AIProviderError:
                raise

            except (
                httpx.TimeoutException,
                httpx.RequestError,
            ) as exc:

                last_error = exc

                if attempt + 1 < self._max_attempts:
                    time.sleep(3 * (attempt + 1))

            except Exception as exc:
                last_error = exc

        raise AIProviderError(
            "Unable to obtain a valid Gemini response "
            f"after {self._max_attempts} attempts. "
            "Check API availability and quota."
        ) from last_error


class OllamaProvider:

    def __init__(
        self,
        config: Settings,
        max_attempts: int = 3,
    ):
        if max_attempts < 1:
            raise ValueError(
                "At least one attempt is required."
            )

        self._config = config
        self._max_attempts = max_attempts

        self._gemini = None
        self._client = None

        if config.ai_provider == "gemini":

            self._gemini = GeminiProvider(
                config,
                max_attempts=max_attempts,
            )

        elif config.ai_provider == "ollama":

            self._client = ollama.Client(
                host=config.ollama_host,
                timeout=config.ai_timeout,
            )

        else:
            raise AIProviderError(
                "Unsupported AI provider: "
                f"{config.ai_provider}"
            )

    def health_check(self) -> bool:

        if self._gemini is not None:
            return self._gemini.health_check()

        try:
            response = self._client.list()

            available_models = {
                model.model
                for model in response.models
            }

            return (
                self._config.ollama_model
                in available_models
            )

        except Exception:
            return False

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
    ) -> T:

        if self._gemini is not None:
            return self._gemini.generate(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
                response_model=response_model,
            )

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
                        "temperature": (
                            self._config.ai_temperature
                        ),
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