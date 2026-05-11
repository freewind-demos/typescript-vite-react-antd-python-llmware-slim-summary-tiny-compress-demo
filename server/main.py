from __future__ import annotations

import ast
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import httpx
import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel


ROOT_DIR = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT_DIR / "demo.config.json"


class CompressRequest(BaseModel):
    # 原始对话文本。
    dialogue: str
    # 已存在的 memory，部分模型会用到。
    previousMemory: str = ""
    # OpenAI compat 路线需要上游地址。
    upstreamBaseUrl: str = ""
    # OpenAI compat 路线需要模型名。
    modelNameOverride: str = ""


def load_demo_config() -> dict[str, Any]:
    # 每次启动只读一次根配置。
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


DEMO_CONFIG = load_demo_config()


app = FastAPI(title=DEMO_CONFIG["title"])
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class LocalText2TextRunner:
    def __init__(self, model_id: str) -> None:
        # 只有真正调用时才会触发模型下载。
        from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

        self.tokenizer = AutoTokenizer.from_pretrained(model_id)
        self.model = AutoModelForSeq2SeqLM.from_pretrained(model_id)

    def generate(self, prompt: str) -> str:
        # 用较保守的生成参数，避免摘要发散。
        encoded = self.tokenizer(
            prompt,
            return_tensors="pt",
            truncation=True,
            max_length=1024,
        )
        output_ids = self.model.generate(
            **encoded,
            max_new_tokens=192,
            do_sample=False,
        )
        return self.tokenizer.decode(output_ids[0], skip_special_tokens=True).strip()


class LocalCausalRunner:
    def __init__(self, model_id: str) -> None:
        # causal lm 更适合 point list / memory 风格输出。
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.tokenizer = AutoTokenizer.from_pretrained(model_id)
        self.model = AutoModelForCausalLM.from_pretrained(model_id)
        self.pad_token_id = self.tokenizer.pad_token_id or self.tokenizer.eos_token_id

    def generate(self, prompt: str) -> str:
        encoded = self.tokenizer(
            prompt,
            return_tensors="pt",
            truncation=True,
            max_length=1536,
        )
        output_ids = self.model.generate(
            **encoded,
            max_new_tokens=256,
            do_sample=False,
            pad_token_id=self.pad_token_id,
        )
        prompt_length = encoded["input_ids"].shape[1]
        new_ids = output_ids[0][prompt_length:]
        return self.tokenizer.decode(new_ids, skip_special_tokens=True).strip()


class OnnxCausalRunner:
    def __init__(self, model_id: str) -> None:
        # ONNX 版用于 CPU 更友好的因果模型路线。
        from optimum.onnxruntime import ORTModelForCausalLM
        from transformers import AutoTokenizer

        self.tokenizer = AutoTokenizer.from_pretrained(model_id)
        self.model = ORTModelForCausalLM.from_pretrained(model_id)
        self.pad_token_id = self.tokenizer.pad_token_id or self.tokenizer.eos_token_id

    def generate(self, prompt: str) -> str:
        encoded = self.tokenizer(
            prompt,
            return_tensors="pt",
            truncation=True,
            max_length=1536,
        )
        output_ids = self.model.generate(
            **encoded,
            max_new_tokens=256,
            do_sample=False,
            pad_token_id=self.pad_token_id,
        )
        prompt_length = encoded["input_ids"].shape[1]
        new_ids = output_ids[0][prompt_length:]
        return self.tokenizer.decode(new_ids, skip_special_tokens=True).strip()


@lru_cache(maxsize=1)
def get_runner() -> Any:
    adapter = DEMO_CONFIG["adapter"]
    model_id = DEMO_CONFIG["modelId"]

    if adapter == "hf_text2text":
        return LocalText2TextRunner(model_id)

    if adapter == "hf_causal_lm":
        return LocalCausalRunner(model_id)

    if adapter == "hf_onnx_causal_lm":
        return OnnxCausalRunner(model_id)

    if adapter == "openai_compat":
        return None

    raise RuntimeError(f"Unsupported adapter: {adapter}")


def build_prompt(payload: CompressRequest) -> str:
    # 统一做占位符替换，减少各 demo 代码分叉。
    return (
        DEMO_CONFIG["userPromptTemplate"]
        .replace("{dialogue}", payload.dialogue.strip())
        .replace("{previous_memory}", payload.previousMemory.strip())
    )


def normalize_openai_url(base_url: str) -> str:
    # 兼容用户传 origin 或 origin/v1 两种写法。
    stripped = base_url.rstrip("/")

    if stripped.endswith("/chat/completions"):
        return stripped

    if stripped.endswith("/v1"):
        return f"{stripped}/chat/completions"

    parts = urlsplit(stripped)
    path = parts.path.rstrip("/")
    next_path = f"{path}/v1/chat/completions"
    return urlunsplit((parts.scheme, parts.netloc, next_path, "", ""))


async def call_openai_compat(payload: CompressRequest, prompt: str) -> str:
    base_url = payload.upstreamBaseUrl.strip() or DEMO_CONFIG["defaultUpstreamBaseUrl"]
    model_name = payload.modelNameOverride.strip() or DEMO_CONFIG["defaultUpstreamModel"]

    if not base_url or not model_name:
        raise HTTPException(status_code=400, detail="缺少上游 Base URL 或模型名")

    request_url = normalize_openai_url(base_url)
    request_body = {
        "model": model_name,
        "messages": [
            {"role": "system", "content": DEMO_CONFIG["systemPrompt"]},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0,
        "stream": False,
    }

    async with httpx.AsyncClient(timeout=180) as client:
        response = await client.post(request_url, json=request_body)

    if response.status_code >= 400:
        raise HTTPException(status_code=response.status_code, detail=response.text)

    content = response.json()["choices"][0]["message"]["content"]
    return str(content).strip()


def try_parse_json(text: str) -> dict[str, Any] | None:
    # 优先直接按 JSON 解析。
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        pass

    # 再尝试从代码块里抽 JSON。
    match = re.search(r"```json\s*(\{.*?\})\s*```", text, re.DOTALL)

    if not match:
        return None

    try:
        parsed = json.loads(match.group(1))
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def try_parse_bullets(text: str) -> list[str]:
    # 先兼容 python list / json list 风格。
    try:
        parsed = ast.literal_eval(text)

        if isinstance(parsed, list):
            return [str(item).strip() for item in parsed if str(item).strip()]
    except (SyntaxError, ValueError):
        pass

    # 再退化到逐行拆分。
    lines = []

    for raw_line in text.splitlines():
        cleaned = raw_line.strip().lstrip("-*0123456789. ")

        if cleaned:
            lines.append(cleaned)

    return lines


def normalize_output(text: str) -> dict[str, Any]:
    summary_style = DEMO_CONFIG["summaryStyle"]
    parsed_json = try_parse_json(text)
    bullet_points = try_parse_bullets(text)

    if summary_style == "json_memory" and parsed_json:
        normalized_text = json.dumps(parsed_json, ensure_ascii=False, indent=2)
    elif summary_style == "bullet_list" and bullet_points:
        normalized_text = "\n".join(f"- {item}" for item in bullet_points)
    else:
        normalized_text = text.strip()

    return {
        "normalizedText": normalized_text,
        "bulletPoints": bullet_points,
        "parsedJson": parsed_json,
        "rawOutput": text,
    }


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/meta")
async def meta() -> dict[str, Any]:
    return {
        "title": DEMO_CONFIG["title"],
        "subtitle": DEMO_CONFIG["subtitle"],
        "adapter": DEMO_CONFIG["adapter"],
        "modelId": DEMO_CONFIG["modelId"],
        "summaryStyle": DEMO_CONFIG["summaryStyle"],
        "requiresUpstream": DEMO_CONFIG["requiresUpstream"],
        "defaultUpstreamBaseUrl": DEMO_CONFIG["defaultUpstreamBaseUrl"],
        "defaultUpstreamModel": DEMO_CONFIG["defaultUpstreamModel"],
        "sampleDialogue": DEMO_CONFIG["sampleDialogue"],
        "samplePreviousMemory": DEMO_CONFIG["samplePreviousMemory"],
        "notes": DEMO_CONFIG["notes"],
    }


@app.post("/api/compress")
async def compress(payload: CompressRequest) -> dict[str, Any]:
    dialogue = payload.dialogue.strip()

    if not dialogue:
        raise HTTPException(status_code=400, detail="对话不能为空")

    prompt = build_prompt(payload)
    adapter = DEMO_CONFIG["adapter"]

    if adapter == "openai_compat":
        output_text = await call_openai_compat(payload, prompt)
    else:
        runner = get_runner()
        output_text = runner.generate(f"{DEMO_CONFIG['systemPrompt']}\n\n{prompt}")

    normalized = normalize_output(output_text)
    normalized["debugPrompt"] = prompt
    return normalized


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(DEMO_CONFIG["apiPort"]))
