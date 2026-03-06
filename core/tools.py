"""
OpenClaw-Lite 工具註冊系統
裝飾器風格的工具定義
"""

import json
import logging
from typing import Callable, Dict, Any, List, Optional
from dataclasses import dataclass, field
from functools import wraps

logger = logging.getLogger(__name__)


@dataclass
class Tool:
    """工具定義"""
    name: str
    description: str
    parameters: Dict[str, Any]
    function: Callable
    category: str = "general"


class ToolRegistry:
    """工具註冊中心"""
    
    def __init__(self):
        self._tools: Dict[str, Tool] = {}
        self._categories: Dict[str, List[str]] = {}
        
    def register(self, name: str, description: str, parameters: Dict[str, Any], 
                 category: str = "general") -> Callable:
        """裝飾器：註冊工具"""
        def decorator(func: Callable) -> Callable:
            tool = Tool(
                name=name,
                description=description,
                parameters=parameters,
                function=func,
                category=category
            )
            self._tools[name] = tool
            
            # 添加到分類
            if category not in self._categories:
                self._categories[category] = []
            if name not in self._categories[category]:
                self._categories[category].append(name)
                
            @wraps(func)
            def wrapper(*args, **kwargs):
                return func(*args, **kwargs)
                
            return wrapper
            
        return decorator
    
    def get_tool(self, name: str) -> Optional[Tool]:
        """獲取工具"""
        return self._tools.get(name)
    
    def get_all_tools(self) -> Dict[str, Tool]:
        """獲取所有工具"""
        return self._tools.copy()
    
    def get_tools_by_category(self, category: str) -> List[Tool]:
        """按分類獲取工具"""
        tool_names = self._categories.get(category, [])
        return [self._tools[name] for name in tool_names if name in self._tools]
    
    def get_categories(self) -> List[str]:
        """獲取所有分類"""
        return list(self._categories.keys())
    
    def get_tools_schema(self) -> List[Dict]:
        """獲取工具的 JSON Schema（用於 LLM）"""
        schema = []
        for tool in self._tools.values():
            schema.append({
                "type": "function",
                "function": {
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters
                }
            })
        return schema
    
    def execute_tool(self, name: str, arguments: Dict[str, Any]) -> Any:
        """執行工具"""
        tool = self._tools.get(name)
        if not tool:
            return {"error": f"Tool '{name}' not found"}
        
        try:
            result = tool.function(**arguments)
            return result
        except TypeError as e:
            # 參數錯誤
            return {"error": f"Invalid arguments: {str(e)}"}
        except Exception as e:
            logger.error(f"Tool execution failed: {e}")
            return {"error": str(e)}
    
    def list_tools(self) -> str:
        """列出所有工具（人類可讀）"""
        lines = ["Available Tools:"]
        for category in self._categories:
            lines.append(f"\n  [{category}]")
            for name in self._categories[category]:
                tool = self._tools[name]
                lines.append(f"    - {name}: {tool.description}")
        return "\n".join(lines)


# 全局工具註冊實例
_global_registry = ToolRegistry()


def get_registry() -> ToolRegistry:
    """獲取全局工具註冊"""
    return _global_registry


def tool(name: str, description: str, parameters: Dict[str, Any], 
         category: str = "general") -> Callable:
    """便捷裝飾器"""
    return _global_registry.register(name, description, parameters, category)


# ========== 內置工具參數模式 ==========

COMMON_PARAMS = {
    "type": "object",
    "properties": {
        "reason": {
            "type": "string", 
            "description": "Reason for the action"
        }
    },
    "required": ["reason"]
}

BROWSER_PARAMS = {
    "type": "object",
    "properties": {
        "url": {"type": "string", "description": "URL to navigate to"},
        "reason": {"type": "string", "description": "Reason for the action"}
    },
    "required": ["url", "reason"]
}

CLICK_PARAMS = {
    "type": "object",
    "properties": {
        "selector": {"type": "string", "description": "CSS selector or XPath"},
        "index": {"type": "integer", "description": "Index if multiple matches (default: 0)"},
        "reason": {"type": "string", "description": "Reason for clicking"}
    },
    "required": ["selector", "reason"]
}

TYPE_PARAMS = {
    "type": "object",
    "properties": {
        "selector": {"type": "string", "description": "CSS selector"},
        "text": {"type": "string", "description": "Text to type"},
        "clear": {"type": "boolean", "description": "Clear field before typing"},
        "reason": {"type": "string", "description": "Reason for typing"}
    },
    "required": ["selector", "text", "reason"]
}

SCROLL_PARAMS = {
    "type": "object",
    "properties": {
        "direction": {"type": "string", "enum": ["up", "down", "top", "bottom"]},
        "amount": {"type": "integer", "description": "Number of pixels or pages"},
        "reason": {"type": "string", "description": "Reason for scrolling"}
    },
    "required": ["direction", "reason"]
}

EXTRACT_PARAMS = {
    "type": "object",
    "properties": {
        "selector": {"type": "string", "description": "CSS selector to extract"},
        "attribute": {"type": "string", "description": "Attribute to extract (text, href, src, etc.)"},
        "all": {"type": "boolean", "description": "Extract all matches"},
        "reason": {"type": "string", "description": "Reason for extraction"}
    },
    "required": ["reason"]
}

WAIT_PARAMS = {
    "type": "object",
    "properties": {
        "seconds": {"type": "number", "description": "Seconds to wait"},
        "reason": {"type": "string", "description": "Reason for waiting"}
    },
    "required": ["seconds", "reason"]
}

SEARCH_PARAMS = {
    "type": "object",
    "properties": {
        "query": {"type": "string", "description": "Search query"},
        "engine": {"type": "string", "enum": ["google", "bing", "duckduckgo"], "description": "Search engine"},
        "reason": {"type": "string", "description": "Reason for search"}
    },
    "required": ["query", "reason"]
}

DOWNLOAD_PARAMS = {
    "type": "object",
    "properties": {
        "url": {"type": "string", "description": "URL to download"},
        "filename": {"type": "string", "description": "Output filename"},
        "reason": {"type": "string", "description": "Reason for download"}
    },
    "required": ["url", "reason"]
}

READ_FILE_PARAMS = {
    "type": "object",
    "properties": {
        "path": {"type": "string", "description": "File path to read"},
        "lines": {"type": "integer", "description": "Number of lines to read"},
        "reason": {"type": "string", "description": "Reason for reading"}
    },
    "required": ["path", "reason"]
}

WRITE_FILE_PARAMS = {
    "type": "object",
    "properties": {
        "path": {"type": "string", "description": "File path to write"},
        "content": {"type": "string", "description": "Content to write"},
        "reason": {"type": "string", "description": "Reason for writing"}
    },
    "required": ["path", "content", "reason"]
}

EXECUTE_CODE_PARAMS = {
    "type": "object",
    "properties": {
        "code": {"type": "string", "description": "Python code to execute"},
        "reason": {"type": "string", "description": "Reason for execution"}
    },
    "required": ["code", "reason"]
}
