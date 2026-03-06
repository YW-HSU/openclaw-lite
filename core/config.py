"""
OpenClaw-Lite 配置模組
超輕量化 AI Agent 框架
"""

import os
from typing import Optional, Dict, Any
from dataclasses import dataclass, field


@dataclass
class Config:
    """全局配置類"""
    
    # LLM 設置
    llm_provider: str = "openai"  # openai, anthropic, local, ollama
    llm_model: str = "gpt-4o-mini"
    llm_api_key: Optional[str] = None
    llm_base_url: Optional[str] = None  # for local/ollama
    
    # 本地模型設置 (使用 llama.cpp)
    local_model_path: Optional[str] = None
    local_model_quantization: str = "Q4_K_M"  # Q4_0, Q4_K_M, Q5_K_S, etc.
    
    # 執行設置
    max_steps: int = 20
    max_retries: int = 3
    timeout: int = 30  # seconds
    
    # 瀏覽器設置
    headless: bool = True
    stealth: bool = True
    browser_width: int = 1280
    browser_height: int = 720
    
    # DOM 蒸餾設置
    dom_max_length: int = 8000  # 最大 token 數
    dom_include_images: bool = False
    dom_block_ads: bool = True
    
    # 工具設置
    allowed_directories: list = field(default_factory=lambda: [os.getcwd()])
    tool_timeout: int = 60
    
    # 狀態保存
    save_state: bool = True
    state_file: str = ".openclaw_lite_state.json"
    
    # 日誌
    verbose: bool = False
    log_file: Optional[str] = None


def load_config(**kwargs) -> Config:
    """從環境變量加載配置"""
    config = Config()
    
    # 從環境變量讀取
    config.llm_api_key = os.getenv("OPENAI_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
    config.llm_provider = os.getenv("LLM_PROVIDER", config.llm_provider)
    config.llm_model = os.getenv("LLM_MODEL", config.llm_model)
    config.headless = os.getenv("HEADLESS", "true").lower() == "true"
    
    # 合併傳入的參數
    for key, value in kwargs.items():
        if hasattr(config, key):
            setattr(config, key, value)
    
    return config


# 全局配置實例
_config: Optional[Config] = None


def get_config() -> Config:
    """獲取全局配置"""
    global _config
    if _config is None:
        _config = load_config()
    return _config


def set_config(config: Config):
    """設置全局配置"""
    global _config
    _config = config
