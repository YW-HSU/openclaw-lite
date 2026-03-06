"""
OpenClaw-Lite Agent 執行循環
實現 OODA (Observe-Orient-Decide-Act) 循環
"""

import json
import logging
import time
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from datetime import datetime

from ..core.llm_client import LLMClient, Message
from ..core.config import Config
from ..core.tools import get_registry
from ..tools.dom_distiller import DOMDistiller

logger = logging.getLogger(__name__)


@dataclass
class AgentState:
    """Agent 狀態"""
    task: str = ""
    current_step: int = 0
    history: List[Dict] = field(default_factory=list)
    url: str = ""
    last_action: str = ""
    last_result: str = ""
    error_count: int = 0
    start_time: float = 0
    
    def add_step(self, action: str, result: str, observation: str = ""):
        """記錄一步"""
        self.history.append({
            "step": self.current_step,
            "action": action,
            "result": result,
            "observation": observation,
            "timestamp": datetime.now().isoformat()
        })
        self.current_step += 1
        self.last_action = action
        self.last_result = result


class AgentLoop:
    """Agent 執行循環"""
    
    def __init__(self, config: Config, llm_client: LLMClient, 
                 browser_controller, tool_registry):
        self.config = config
        self.llm = llm_client
        self.browser = browser_controller
        self.tools = tool_registry
        self.state = AgentState()
        self.distiller = DOMDistiller(
            max_length=config.dom_max_length,
            block_ads=config.dom_block_ads
        )
        
    def run(self, task: str) -> Dict[str, Any]:
        """執行任務"""
        self.state = AgentState(task=task, start_time=time.time())
        
        logger.info(f"Starting task: {task}")
        
        # 初始化消息歷史
        messages = self._build_system_message(task)
        
        for step in range(self.config.max_steps):
            self.state.current_step = step
            
            try:
                # OODA 循環
                
                # 1. Observe - 觀察（獲取頁面狀態）
                observation = self._observe()
                
                # 2. Orient - 定向（理解當前狀態）
                context = self._orient(observation)
                
                # 3. Decide - 決策（決定下一步行動）
                action = self._decide(messages, context)
                
                if not action:
                    break
                    
                # 4. Act - 行動（執行操作）
                result = self._act(action)
                
                # 記錄結果
                self.state.add_step(
                    action=action.get('name', 'unknown'),
                    result=str(result)[:200],
                    observation=observation[:200] if observation else ""
                )
                
                # 添加到消息歷史
                messages.append({
                    "role": "user",
                    "content": f"Result of {action.get('name')}: {json.dumps(result)}"
                })
                
                # 檢查是否完成
                if result.get("success") and action.get("name") == "done":
                    break
                    
                # 檢查錯誤
                if not result.get("success"):
                    self.state.error_count += 1
                    if self.state.error_count >= self.config.max_retries:
                        logger.error("Max retries exceeded")
                        break
                
                # 保存狀態
                if self.config.save_state:
                    self._save_state()
                    
            except Exception as e:
                logger.error(f"Step {step} failed: {e}")
                self.state.error_count += 1
                
                if self.state.error_count >= self.config.max_retries:
                    break
        
        # 任務完成
        elapsed = time.time() - self.state.start_time
        
        return {
            "success": self.state.error_count < self.config.max_retries,
            "steps": self.state.current_step,
            "history": self.state.history,
            "elapsed_seconds": elapsed,
            "total_tokens": self.llm.get_total_tokens()
        }
    
    def _build_system_message(self, task: str) -> List[Dict]:
        """構建系統消息"""
        tools_schema = self.tools.get_tools_schema()
        
        system_prompt = f"""You are OpenClaw-Lite, a lightweight AI agent that can browse the web and interact with web pages.

## Your Capabilities
You have access to the following tools:
{json.dumps(tools_schema, indent=2)}

## How to Work
1. First, observe the current page state
2. Then decide what action to take
3. Execute the action and observe the result
4. Repeat until the task is complete

## Important Rules
- Always provide a 'reason' parameter explaining your reasoning
- When you need to continue browsing, use browser tools
- When the task is complete, use the 'done' tool to finish
- If something goes wrong, explain what happened and try a different approach

## Current Task
{task}

## Output Format
When you want to take an action, respond with a JSON object containing the tool name and arguments:
```json
{{"name": "tool_name", "arguments": {{"param1": "value1"}}}}
```

If you want to provide an update or explanation without taking an action, just respond with text (not JSON).
"""
        
        return [
            {"role": "system", "content": system_prompt}
        ]
    
    def _observe(self) -> str:
        """觀察：獲取當前頁面狀態"""
        try:
            # 獲取頁面內容
            page_content = self.browser.get_page_content()
            
            if not page_content.get("success"):
                return f"Error: {page_content.get('error')}"
            
            # 蒸餾 DOM
            distilled = self.distiller.distill(page_content.get("html", ""))
            
            # 更新 URL
            self.state.url = page_content.get("url", "")
            
            return f"""Current Page:
URL: {self.state.url}
Title: {page_content.get('title', '')}

Content:
{distilled}"""
            
        except Exception as e:
            logger.error(f"Observation failed: {e}")
            return f"Error observing: {str(e)}"
    
    def _orient(self, observation: str) -> str:
        """定向：理解當前狀態"""
        # 這裡可以添加額外的上下文處理
        # 例如：檢測登錄狀態、錯誤消息等
        
        context = f"""Step {self.state.current_step + 1} of max {self.config.max_steps}

Last action: {self.state.last_action}
Last result: {self.state.last_result[:100]}...

Current observation:
{observation[:1000]}"""
        
        return context
    
    def _decide(self, messages: List[Dict], context: str) -> Optional[Dict]:
        """決策：決定下一步行動"""
        # 添加上下文
        messages.append({
            "role": "user", 
            "content": context + "\n\nWhat action do you want to take? (Use a JSON tool call)"
        })
        
        # 調用 LLM
        response = self.llm.chat(
            messages=messages,
            tools=self.tools.get_tools_schema()
        )
        
        # 解析工具調用
        if response.tool_calls:
            tool_call = response.tool_calls[0]
            
            try:
                arguments = json.loads(tool_call["function"]["arguments"])
            except json.JSONDecodeError:
                arguments = {"reason": tool_call["function"]["arguments"]}
            
            return {
                "name": tool_call["function"]["name"],
                "arguments": arguments
            }
        
        # 沒有工具調用，可能是對話
        content = response.content.strip()
        
        # 檢查是否明確完成
        if "done" in content.lower() or "complete" in content.lower():
            return {"name": "done", "arguments": {"reason": "Task appears to be complete"}}
        
        # 嘗試從文本中提取行動
        # 這是一個簡化的 fallback
        return None
    
    def _act(self, action: Dict) -> Dict[str, Any]:
        """行動：執行操作"""
        tool_name = action.get("name")
        arguments = action.get("arguments", {})
        
        logger.info(f"Executing: {tool_name} with {arguments}")
        
        # 處理特殊動作
        if tool_name == "done":
            return {"success": True, "message": "Task marked as done"}
        
        if tool_name == "browser_navigate":
            url = arguments.get("url", "")
            return self.browser.navigate(url)
        
        if tool_name == "browser_click":
            selector = arguments.get("selector", "")
            index = arguments.get("index", 0)
            return self.browser.click(selector, index)
        
        if tool_name == "browser_type":
            selector = arguments.get("selector", "")
            text = arguments.get("text", "")
            clear = arguments.get("clear", True)
            return self.browser.type_text(selector, text, clear)
        
        if tool_name == "browser_scroll":
            direction = arguments.get("direction", "down")
            amount = arguments.get("amount", 500)
            return self.browser.scroll(direction, amount)
        
        if tool_name == "browser_extract":
            selector = arguments.get("selector", "")
            attribute = arguments.get("attribute", "text")
            all_results = arguments.get("all", False)
            return self.browser.extract(selector, attribute, all_results)
        
        if tool_name == "browser_wait":
            seconds = arguments.get("seconds", 1)
            return self.browser.wait(seconds)
        
        # 其他工具通過工具註冊表執行
        if tool_name in self.tools.get_all_tools():
            # 移除 reason 參數（不需要傳給工具）
            tool_args = {k: v for k, v in arguments.items() if k != "reason"}
            return self.tools.execute_tool(tool_name, tool_args)
        
        return {"success": False, "error": f"Unknown tool: {tool_name}"}
    
    def _save_state(self):
        """保存狀態"""
        import os
        
        state_data = {
            "task": self.state.task,
            "current_step": self.state.current_step,
            "url": self.state.url,
            "history": self.state.history,
            "timestamp": datetime.now().isoformat()
        }
        
        try:
            with open(self.config.state_file, 'w') as f:
                json.dump(state_data, f, indent=2)
        except Exception as e:
            logger.error(f"Failed to save state: {e}")
    
    def load_state(self) -> bool:
        """加載狀態"""
        if not os.path.exists(self.config.state_file):
            return False
        
        try:
            with open(self.config.state_file, 'r') as f:
                state_data = json.load(f)
            
            self.state.task = state_data.get("task", "")
            self.state.current_step = state_data.get("current_step", 0)
            self.state.url = state_data.get("url", "")
            self.state.history = state_data.get("history", [])
            
            return True
            
        except Exception as e:
            logger.error(f"Failed to load state: {e}")
            return False


def create_agent(config, llm_client, browser, tools) -> AgentLoop:
    """工廠函數：創建 Agent"""
    return AgentLoop(config, llm_client, browser, tools)
