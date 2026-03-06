"""
OpenClaw-Lite CLI 界面
"""

import sys
import json
import logging
import asyncio
from typing import Optional

from ..core.config import load_config, Config, get_config, set_config
from ..core.llm_client import create_llm_client
from ..core.tools import get_registry, BROWSER_PARAMS, CLICK_PARAMS, TYPE_PARAMS, SCROLL_PARAMS, EXTRACT_PARAMS, WAIT_PARAMS
from ..tools.browser import create_browser
from ..agent.loop import create_agent


# 配置日誌
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class OpenClawLite:
    """OpenClaw-Lite 主類"""
    
    def __init__(self, config: Optional[Config] = None):
        self.config = config or load_config()
        set_config(self.config)
        
        self.llm = None
        self.browser = None
        self.agent = None
        self.tools = get_registry()
        
        self._setup_tools()
    
    def _setup_tools(self):
        """設置內置工具"""
        
        @self.tools.register(
            name="done",
            description="Mark the task as complete",
            parameters={
                "type": "object",
                "properties": {
                    "reason": {"type": "string", "description": "Reason for completing"}
                },
                "required": ["reason"]
            },
            category="agent"
        )
        def done(reason: str = ""):
            """標記任務完成"""
            return {"success": True, "message": f"Task completed: {reason}"}
        
        @self.tools.register(
            name="browser_navigate",
            description="Navigate to a URL",
            parameters=BROWSER_PARAMS,
            category="browser"
        )
        def navigate(url: str, reason: str = ""):
            """導航到 URL"""
            if not self.browser:
                return {"success": False, "error": "Browser not started"}
            return asyncio.run(self.browser.navigate(url))
        
        @self.tools.register(
            name="browser_click",
            description="Click on an element (CSS selector or XPath)",
            parameters=CLICK_PARAMS,
            category="browser"
        )
        def click(selector: str, index: int = 0, reason: str = ""):
            """點擊元素"""
            if not self.browser:
                return {"success": False, "error": "Browser not started"}
            return asyncio.run(self.browser.click(selector, index))
        
        @self.tools.register(
            name="browser_type",
            description="Type text into an input field",
            parameters=TYPE_PARAMS,
            category="browser"
        )
        def type_text(selector: str, text: str, clear: bool = True, reason: str = ""):
            """輸入文字"""
            if not self.browser:
                return {"success": False, "error": "Browser not started"}
            return asyncio.run(self.browser.type_text(selector, text, clear))
        
        @self.tools.register(
            name="browser_scroll",
            description="Scroll the page",
            parameters=SCROLL_PARAMS,
            category="browser"
        )
        def scroll(direction: str = "down", amount: int = 500, reason: str = ""):
            """滾動頁面"""
            if not self.browser:
                return {"success": False, "error": "Browser not started"}
            return asyncio.run(self.browser.scroll(direction, amount))
        
        @self.tools.register(
            name="browser_extract",
description="Extract content from elements",
            parameters=EXTRACT_PARAMS,
            category="browser"
        )
        def extract(selector: str, attribute: str = "text", all: bool = False, reason: str = ""):
            """提取元素內容"""
            if not self.browser:
                return {"success": False, "error": "Browser not started"}
            return asyncio.run(self.browser.extract(selector, attribute, all))
        
        @self.tools.register(
            name="browser_wait",
            description="Wait for specified seconds",
            parameters=WAIT_PARAMS,
            category="browser"
        )
        def wait(seconds: float, reason: str = ""):
            """等待"""
            if not self.browser:
                return {"success": False, "error": "Browser not started"}
            return asyncio.run(self.browser.wait(seconds))
    
    async def start(self):
        """啟動 OpenClaw-Lite"""
        logger.info("Starting OpenClaw-Lite...")
        
        # 初始化 LLM
        self.llm = create_llm_client(self.config)
        logger.info(f"LLM: {self.config.llm_provider}/{self.config.llm_model}")
        
        # 初始化瀏覽器
        self.browser = create_browser(self.config)
        await self.browser.start()
        logger.info("Browser started")
        
        # 初始化 Agent
        self.agent = create_agent(self.config, self.llm, self.browser, self.tools)
        logger.info("Agent initialized")
        
        return self
    
    async def run_task(self, task: str) -> dict:
        """運行任務"""
        if not self.agent:
            await self.start()
        
        result = self.agent.run(task)
        return result
    
    async def close(self):
        """關閉"""
        if self.browser:
            await self.browser.close()
        logger.info("OpenClaw-Lite closed")
    
    def run(self, task: str) -> dict:
        """同步運行任務"""
        return asyncio.run(self.run_task(task))


def main():
    """CLI 入口"""
    import argparse
    
    parser = argparse.ArgumentParser(description="OpenClaw-Lite - Lightweight AI Agent")
    parser.add_argument("task", nargs="?", help="Task to execute")
    parser.add_argument("--headless", action="store_true", help="Run browser in headless mode")
    parser.add_argument("--model", default="gpt-4o-mini", help="LLM model to use")
    parser.add_argument("--provider", default="openai", help="LLM provider (openai/anthropic/ollama)")
    parser.add_argument("--max-steps", type=int, default=20, help="Maximum steps")
    parser.add_argument("--verbose", action="store_true", help="Enable verbose logging")
    parser.add_argument("--list-tools", action="store_true", help="List available tools")
    
    args = parser.parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    if args.list_tools:
        tools = get_registry()
        print(tools.list_tools())
        return
    
    if not args.task:
        parser.print_help()
        return
    
    # 創建配置
    config = load_config(
        headless=args.headless,
        llm_model=args.model,
        llm_provider=args.provider,
        max_steps=args.max_steps,
        verbose=args.verbose
    )
    
    # 創建並運行
    client = OpenClawLite(config)
    
    print(f"\n[OpenClaw-Lite] > Task: {args.task}")
    print("[>] Starting...\n")
    
    result = client.run(args.task)
    
    # 輸出結果
    print(f"\n[{'✓' if result['success'] else '✗'}] Task {'completed' if result['success'] else 'failed'}")
    print(f"    Steps: {result['steps']}")
    print(f"    Elapsed: {result['elapsed_seconds']:.2f}s")
    print(f"    Tokens used: {result['total_tokens']}")
    
    if args.verbose:
        print("\n--- History ---")
        for step in result.get('history', []):
            print(f"  Step {step['step']}: {step['action']} -> {step['result'][:100]}")


if __name__ == "__main__":
    main()
