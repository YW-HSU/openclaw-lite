"""
OpenClaw-Lite LLM 客戶端
支持多種 LLM 提供商：OpenAI, Anthropic, Ollama, 本地模型
"""

import json
import os
import time
from typing import Optional, List, Dict, Any, Union
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class Message:
    """對話消息"""
    role: str  # system, user, assistant
    content: str
    tool_calls: Optional[List[Dict]] = None


@dataclass
class LLMResponse:
    """LLM 響應"""
    content: str
    tool_calls: Optional[List[Dict]] = None
    usage: Optional[Dict[str, int]] = None
    model: str = ""


class LLMClient:
    """輕量級 LLM 客戶端"""
    
    def __init__(self, provider: str = "openai", model: str = "gpt-4o-mini", 
                 api_key: Optional[str] = None, base_url: Optional[str] = None):
        self.provider = provider
        self.model = model
        self.api_key = api_key or os.getenv("OPENAI_API_KEY") or os.getenv("ANTHROPIC_API_KEY")
        self.base_url = base_url
        self._client = None
        self._total_tokens = 0
        
    def _get_client(self):
        """根據 provider 獲取客戶端"""
        if self._client is not None:
            return self._client
            
        if self.provider == "openai":
            try:
                from openai import OpenAI
                self._client = OpenAI(api_key=self.api_key, base_url=self.base_url)
            except ImportError:
                # Fallback to requests
                self._client = "openai_requests"
                
        elif self.provider == "anthropic":
            try:
                import anthropic
                self._client = anthropic.Anthropic(api_key=self.api_key)
            except ImportError:
                self._client = "anthropic_requests"
                
        elif self.provider == "ollama":
            self._client = "ollama"
            
        elif self.provider == "local":
            self._client = "local"
            
        return self._client
    
    def chat(self, messages: List[Dict[str, str]], 
             tools: Optional[List[Dict]] = None,
             temperature: float = 0.7,
             max_tokens: int = 2000) -> LLMResponse:
        """發送對話請求"""
        
        client = self._get_client()
        
        try:
            if self.provider == "openai" and client != "openai_requests":
                return self._chat_openai(client, messages, tools, temperature, max_tokens)
            elif self.provider == "anthropic" and client != "anthropic_requests":
                return self._chat_anthropic(client, messages, tools, temperature, max_tokens)
            elif self.provider == "ollama":
                return self._chat_ollama(messages, tools, temperature, max_tokens)
            elif self.provider == "local":
                return self._chat_local(messages, tools, temperature, max_tokens)
            else:
                # Fallback to API calls
                return self._chat_api(messages, tools, temperature, max_tokens)
                
        except Exception as e:
            logger.error(f"LLM request failed: {e}")
            return LLMResponse(content=f"Error: {str(e)}", model=self.model)
    
    def _chat_openai(self, client, messages, tools, temperature, max_tokens) -> LLMResponse:
        """OpenAI API 調用"""
        import openai
        
        params = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        
        if tools:
            params["tools"] = tools
            params["tool_choice"] = "auto"
        
        response = client.chat.completions.create(**params)
        
        msg = response.choices[0].message
        tool_calls = None
        
        if msg.tool_calls:
            tool_calls = [
                {
                    "id": tc.id,
                    "type": tc.type,
                    "function": {
                        "name": tc.function.name,
                        "arguments": tc.function.arguments
                    }
                }
                for tc in msg.tool_calls
            ]
        
        usage = {
            "prompt_tokens": response.usage.prompt_tokens,
            "completion_tokens": response.usage.completion_tokens,
            "total_tokens": response.usage.total_tokens
        }
        
        self._total_tokens += response.usage.total_tokens
        
        return LLMResponse(
            content=msg.content or "",
            tool_calls=tool_calls,
            usage=usage,
            model=response.model
        )
    
    def _chat_anthropic(self, client, messages, tools, temperature, max_tokens) -> LLMResponse:
        """Anthropic API 調用"""
        # 轉換消息格式
        system_msg = ""
        anthropic_messages = []
        
        for msg in messages:
            if msg["role"] == "system":
                system_msg = msg["content"]
            else:
                anthropic_messages.append(msg)
        
        params = {
            "model": self.model,
            "messages": anthropic_messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        
        if system_msg:
            params["system"] = system_msg
            
        if tools:
            # Anthropic uses different tool format
            params["tools"] = tools
        
        response = client.messages.create(**params)
        
        # 處理響應
        content = ""
        tool_calls = None
        
        for block in response.content:
            if hasattr(block, 'text'):
                content += block.text
            elif hasattr(block, 'tool_use'):
                tool_calls = tool_calls or []
                tool_calls.append({
                    "id": block.id,
                    "type": "function",
                    "function": {
                        "name": block.name,
                        "arguments": json.dumps(block.input)
                    }
                })
        
        usage = {
            "prompt_tokens": response.usage.input_tokens,
            "completion_tokens": response.usage.output_tokens,
            "total_tokens": response.usage.input_tokens + response.usage.output_tokens
        }
        
        self._total_tokens += usage["total_tokens"]
        
        return LLMResponse(
            content=content,
            tool_calls=tool_calls,
            usage=usage,
            model=response.model
        )
    
    def _chat_ollama(self, messages, tools, temperature, max_tokens) -> LLMResponse:
        """Ollama 本地模型調用"""
        import requests
        
        base_url = self.base_url or "http://localhost:11434"
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "stream": False,
        }
        
        if tools:
            payload["tools"] = tools
            
        response = requests.post(f"{base_url}/api/chat", json=payload, timeout=120)
        response.raise_for_status()
        
        data = response.json()
        
        tool_calls = None
        if data.get("message", {}).get("tool_calls"):
            tool_calls = data["message"]["tool_calls"]
        
        return LLMResponse(
            content=data["message"].get("content", ""),
            tool_calls=tool_calls,
            usage=data.get("usage"),
            model=self.model
        )
    
    def _chat_local(self, messages, tools, temperature, max_tokens) -> LLMResponse:
        """本地模型（ llama.cpp ）調用"""
        # 這是一個簡化的實現
        # 實際使用時需要安裝 llama-cpp-python
        try:
            from llama_cpp import Llama
            
            if not hasattr(self, '_llama_model'):
                model_path = os.getenv("LOCAL_MODEL_PATH", "models/llama-7b-chat.Q4_K_M.gguf")
                self._llama_model = Llama(model_path=model_path, n_ctx=2048, n_threads=4)
            
            # 轉換消息格式
            llama_messages = [
                {"role": m["role"], "content": m["content"]} 
                for m in messages if m["role"] != "system"
            ]
            
            system_prompt = next((m["content"] for m in messages if m["role"] == "system"), "")
            
            response = self._llama_model.create_chat_completion(
                messages=llama_messages,
                temperature=temperature,
                max_tokens=max_tokens,
                tools=tools
            )
            
            msg = response["choices"][0]["message"]
            
            return LLMResponse(
                content=msg.get("content", ""),
                tool_calls=msg.get("tool_calls"),
                model=self.model
            )
            
        except ImportError:
            return LLMResponse(
                content="Error: llama-cpp-python not installed. Run: pip install llama-cpp-python",
                model=self.model
            )
    
    def _chat_api(self, messages, tools, temperature, max_tokens) -> LLMResponse:
        """通用 API 調用（使用 requests）"""
        import requests
        
        # 默認使用 OpenAI 兼容的 API
        base_url = self.base_url or "https://api.openai.com/v1"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
        
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        
        if tools:
            payload["tools"] = tools
            payload["tool_choice"] = "auto"
        
        response = requests.post(
            f"{base_url}/chat/completions",
            headers=headers,
            json=payload,
            timeout=120
        )
        response.raise_for_status()
        
        data = response.json()
        msg = data["choices"][0]["message"]
        
        return LLMResponse(
            content=msg.get("content", ""),
            tool_calls=msg.get("tool_calls"),
            usage=data.get("usage"),
            model=data.get("model", self.model)
        )
    
    def get_total_tokens(self) -> int:
        """獲取總使用 token 數"""
        return self._total_tokens
    
    def reset_usage(self):
        """重置 token 計數"""
        self._total_tokens = 0


def create_llm_client(config) -> LLMClient:
    """工廠函數：創建 LLM 客戶端"""
    return LLMClient(
        provider=config.llm_provider,
        model=config.llm_model,
        api_key=config.llm_api_key,
        base_url=config.llm_base_url
    )
