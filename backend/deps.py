"""
Singleton dependencies for Retriever, Generator, and Coach.
These are expensive to construct, so we create them once per process and
reuse via FastAPI's dependency injection.
"""

from functools import lru_cache

from rag.retriever import Retriever
from rag.generator import GeneratorConfig, FeedbackGenerator
from rag.coach import Coach


@lru_cache
def _retriever_singleton() -> Retriever:
    return Retriever()


@lru_cache
def _generator_singleton() -> FeedbackGenerator:
    # Prefer llama.cpp for CPU/Mac; keep outputs compact
    cfg = GeneratorConfig(
        backend="llama_cpp",
        max_new_tokens=192,  # was 512
        temperature=0.5,
        top_p=0.9,
        context_window=3072,  # keep modest
        device_preference="cpu",
    )
    return FeedbackGenerator(cfg)


@lru_cache
def _coach_singleton() -> Coach:
    return Coach(retriever=_retriever_singleton(), generator=_generator_singleton())


# Dependency helpers -------------------------------------------------------- #
def get_retriever() -> Retriever:
    return _retriever_singleton()


def get_generator() -> FeedbackGenerator:
    return _generator_singleton()


def get_coach() -> Coach:
    return _coach_singleton()
