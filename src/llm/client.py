from __future__ import annotations

from openai import OpenAI

from src.config import load_config


class DeepSeekClient:
    def __init__(self) -> None:
        config = load_config()
        llm = config.get("llm", {})
        api_key = llm.get("api_key", "")
        if not api_key:
            raise ValueError(
                "未配置 DeepSeek API Key。请复制 config.local.yaml.example 为 config.local.yaml 并填入 api_key。"
            )

        self._client = OpenAI(api_key=api_key, base_url=llm.get("base_url", "https://api.deepseek.com"))
        self._model = llm.get("model", "deepseek-v4-flash")
        self._max_tokens = int(llm.get("max_tokens", 120))
        self._temperature = float(llm.get("temperature", 0.4))

    def complete(
        self,
        system_prompt: str,
        user_prompt: str,
        *,
        image_png: bytes | None = None,
        max_tokens: int | None = None,
    ) -> str:
        config = load_config()
        llm = config.get("llm", {})
        vision_enabled = bool(llm.get("vision_enabled", True))

        if image_png and vision_enabled:
            import base64

            b64 = base64.b64encode(image_png).decode("ascii")
            user_content = [
                {"type": "text", "text": user_prompt},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/png;base64,{b64}"},
                },
            ]
        else:
            user_content = user_prompt

        response = self._client.chat.completions.create(
            model=self._model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            max_tokens=max_tokens or self._max_tokens,
            temperature=self._temperature,
            extra_body={"thinking": {"type": "disabled"}},
        )
        content = response.choices[0].message.content
        return (content or "").strip()
