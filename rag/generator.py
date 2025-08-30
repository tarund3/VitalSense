"""
Offline JSON-feedback generator for VitalSense.

Supports two back-ends
----------------------
1. HuggingFace `transformers` (default) using Mistral-7B-Instruct.
2. `llama_cpp` GGUF back-end (set backend="llama_cpp").

Assumes all models/weights are already in the local HF cache or local file
system (TRANSFORMERS_OFFLINE=1).  No network calls are made.
"""

from __future__ import annotations

import json
import os
import re
import logging
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# Generator configuration                                                     #
# --------------------------------------------------------------------------- #
@dataclass
class GeneratorConfig:
    model_name: str = "mistralai/Mistral-7B-Instruct-v0.3"
    backend: str = "transformers"  # "transformers" | "llama_cpp"
    max_new_tokens: int = 512
    temperature: float = 0.6
    top_p: float = 0.9
    device_preference: str = "auto"  # "auto" | "cpu" | "cuda"
    context_window: int = 4096
    # internal: path for llama_cpp if env var set
    gguf_model_path: Optional[str] = field(
        default_factory=lambda: os.getenv("VITALSENSE_GGUF_MODEL")
    )


# --------------------------------------------------------------------------- #
# Helper: JSON extraction & validation                                        #
# --------------------------------------------------------------------------- #
_JSON_RE = re.compile(r"\{.*\}", re.DOTALL)


def _extract_json(text: str) -> Dict[str, Any]:
    """
    Pull JSON block from the LLM output; raises ValueError if none found.
    """
    match = _JSON_RE.search(text)
    if not match:
        raise ValueError("No JSON object found in model output.")
    json_str = match.group(0)
    try:
        return json.loads(json_str)
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON parsing error: {e}")


# --------------------------------------------------------------------------- #
# Feedback generator                                                          #
# --------------------------------------------------------------------------- #
class FeedbackGenerator:
    def __init__(self, cfg: GeneratorConfig):
        self.cfg = cfg
        self._pipeline = None  # lazy load
        self._llm = None  # for llama_cpp

    # --------------------------- Loading models ---------------------------- #
    def _load_transformers(self):
        if self._pipeline is not None:
            return

        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline

        device = "cpu"
        if self.cfg.device_preference == "cuda" or (
            self.cfg.device_preference == "auto" and torch.cuda.is_available()
        ):
            device = "cuda"

        logger.info("Loading model %s with %s backend", self.cfg.model_name, device)

        # Attempt 4-bit or 8-bit quant if bitsandbytes + CUDA present
        load_kwargs = {}
        if device == "cuda":
            try:
                import bitsandbytes as _  # noqa: F401

                load_kwargs.update(
                    {
                        "device_map": "auto",
                        "load_in_4bit": True,
                        "bnb_4bit_use_double_quant": True,
                    }
                )
            except ImportError:
                load_kwargs.update(
                    {
                        "device_map": "auto",
                        "torch_dtype": torch.float16,
                    }
                )
        else:
            load_kwargs.update({"device_map": {"": device}})

        tokenizer = AutoTokenizer.from_pretrained(
            self.cfg.model_name, trust_remote_code=True
        )
        model = AutoModelForCausalLM.from_pretrained(
            self.cfg.model_name, trust_remote_code=True, **load_kwargs
        )

        self._pipeline = pipeline(
            "text-generation",
            model=model,
            tokenizer=tokenizer,
            device=0 if device == "cuda" else -1,
        )

    def _load_llama_cpp(self):
        if self._llm is not None:
            return

        try:
            from llama_cpp import Llama
        except ImportError as e:
            raise RuntimeError(
                "llama_cpp_python is not installed; install to use llama_cpp backend."
            ) from e

        model_path = self.cfg.gguf_model_path or self.cfg.model_name
        model_path = Path(model_path).expanduser()
        if not model_path.exists():
            raise FileNotFoundError(
                f"GGUF model file not found at {model_path}. Set env VITALSENSE_GGUF_MODEL."
            )

        logger.info("Loading GGUF model from %s", model_path)
        self._llm = Llama(
            model_path=str(model_path),
            n_ctx=self.cfg.context_window,
            n_threads=os.cpu_count() or 4,
            n_gpu_layers=0,  # CPU-only by default
        )

    # --------------------------- Generation core --------------------------- #
    def _prepare_prompt(
        self, system_prompt: str, context: str, schema_hint: dict
    ) -> str:
        """
        Use Mistral chat format.
        """
        schema_json = json.dumps(schema_hint, indent=2)
        user_msg = (
            f"{context}\n\n"
            f"Output MUST be a JSON object matching EXACTLY this schema:\n{schema_json}"
        )
        prompt = (
            "<s>[INST] " f"<<SYS>>\n{system_prompt}\n<</SYS>>\n\n{user_msg} [/INST]"
        )
        return prompt

    def _generate_raw(self, prompt: str) -> str:
        """
        Generate raw text with chosen backend.
        """
        if self.cfg.backend == "transformers":
            self._load_transformers()
            outputs = self._pipeline(
                prompt,
                max_new_tokens=self.cfg.max_new_tokens,
                temperature=self.cfg.temperature,
                top_p=self.cfg.top_p,
                do_sample=self.cfg.temperature > 0,
                eos_token_id=self._pipeline.tokenizer.eos_token_id,
            )
            return outputs[0]["generated_text"][len(prompt) :]
        elif self.cfg.backend == "llama_cpp":
            self._load_llama_cpp()
            result = self._llm.create_completion(
                prompt=prompt,
                max_tokens=self.cfg.max_new_tokens,
                temperature=self.cfg.temperature,
                top_p=self.cfg.top_p,
                stop=["</s>", "[/INST]"],
            )
            return result["choices"][0]["text"]
        else:
            raise ValueError(f"Unknown backend: {self.cfg.backend}")

    # ------------------------------ Public --------------------------------- #
    def generate(
        self, context: str, system_prompt: str, schema_hint: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Returns JSON dict adhering to schema_hint.
        Automatic one-shot repair if first output is invalid.
        """
        prompt = self._prepare_prompt(system_prompt, context, schema_hint)
        raw = self._generate_raw(prompt)

        try:
            parsed = _extract_json(raw)
            return parsed
        except ValueError as e1:
            logger.warning("First JSON parse failed: %s. Attempting repair...", e1)

        # --- Self-repair prompt ---
        repair_prompt = self._prepare_prompt(
            system_prompt,
            f"The previous output was invalid JSON.\n\nPrevious output:\n{raw}\n\n"
            "Please return ONLY valid JSON per the schema.",
            schema_hint,
        )
        repaired_raw = self._generate_raw(repair_prompt)

        try:
            parsed = _extract_json(repaired_raw)
            return parsed
        except ValueError as e2:
            logger.error("Repair attempt failed: %s", e2)
            raise RuntimeError("Model failed to produce valid JSON.") from e2
