"""
OpenClaw-Lite
超輕量化 AI Agent 框架
"""

__version__ = "0.1.0"
__author__ = "OpenClaw-Lite Team"

from .core.config import Config, load_config, get_config
from .core.llm_client import LLMClient, create_llm_client
from .core.tools import get_registry, tool, ToolRegistry

__all__ = [
    "Config",
    "load_config", 
    "get_config",
    "LLMClient",
    "create_llm_client",
    "get_registry",
    "tool",
    "ToolRegistry"
]
