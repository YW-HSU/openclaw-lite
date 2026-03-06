# OpenClaw-Lite

超輕量化 AI Agent 框架 - 為資源受限環境設計的智能代理

[![Python Version](https://img.shields.io/badge/python-3.8%2B-blue)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

## 概述

OpenClaw-Lite 是一個超輕量化的 AI Agent 框架，專為資源受限環境設計。相較於完整的 OpenClaw，它去除了 Docker、Kubernetes、LangChain 等重型依賴，保留了核心的瀏覽器自動化和 Agent 執行能力。

## 特性

- 🌟 **輕量化**：依賴少、啟動快、佔用資源低
- 🔧 **模組化**：可自由組合的工具系統
- 🧠 **靈活的 LLM 支持**：OpenAI、Anthropic、Ollama、本地模型
- 🌐 **瀏覽器自動化**：基於 Playwright 的網頁交互
- 💾 **狀態保存**：支持任務中斷後恢復
- 📝 **DOM 蒸餾**：減少 token 消耗高達 60%

## 系統需求

- Python 3.8+
- 內存：建議 4GB+（活動狀態下 < 2GB）
- 磁盤：< 100MB（不含 Python 環境）
- 瀏覽器：Chromium（通過 Playwright 安裝）

## 快速開始

### 1. 安裝依賴

```bash
# 克隆項目
git clone https://github.com/your-repo/openclaw-lite.git
cd openclaw-lite

# 安裝 Python 依賴
pip install -r requirements.txt

# 安裝 Playwright 瀏覽器
playwright install chromium
```

### 2. 配置環境變量

```bash
# 設置 OpenAI API Key
export OPENAI_API_KEY="your-api-key"

# 或者使用 Anthropic
export ANTHROPIC_API_KEY="your-api-key"

# 或者使用 Ollama（本地）
export OLLAMA_BASE_URL="http://localhost:11434"
```

### 3. 運行任務

```bash
# 使用 CLI 運行任務
python -m openclaw_lite.cli "搜索天氣並告訴我北京的情況"

# 或者使用命令行工具
openclaw-lite "在維基百科上搜索 Transformer 架構"
```

## 使用示例

### Python API

```python
from openclaw_lite import OpenClawLite, load_config

# 創建配置
config = load_config(
    llm_provider="openai",
    llm_model="gpt-4o-mini",
    headless=True,
    max_steps=20
)

# 創建客戶端
client = OpenClawLite(config)

# 運行任務
result = client.run_task("搜索最新的 AI 論文並總結")

print(f"完成狀態: {result['success']}")
print(f"執行步驟: {result['steps']}")
print(f"耗時: {result['elapsed_seconds']:.2f}秒")
```

### 高级用法

```python
import asyncio
from openclaw_lite import OpenClawLite, load_config

async def main():
    config = load_config(headless=False)  # 顯示瀏覽器
    
    client = await OpenClawLite(config).start()
    
    # 運行複雜任務
    result = await client.run_task(
        "1. 打開 Google\n"
        "2. 搜索 'Python tutorials'\n"
        "3. 點擊第一個結果\n"
        "4. 提取頁面標題"
    )
    
    await client.close()

asyncio.run(main())
```

## 架構說明

```
openclaw-lite/
├── core/               # 核心模組
│   ├── config.py       # 配置管理
│   ├── llm_client.py   # LLM 客戶端
│   └── tools.py        # 工具註冊系統
├── tools/              # 工具實現
│   ├── browser.py      # 瀏覽器控制
│   └── dom_distiller.py # DOM 蒸餾
├── agent/              # Agent 邏輯
│   └── loop.py         # OODA 執行循環
└── cli/                # 命令行界面
    └── __init__.py     # CLI 入口
```

## 工具列表

| 工具名稱 | 功能 |
|---------|------|
| `browser_navigate` | 導航到指定 URL |
| `browser_click` | 點擊頁面元素 |
| `browser_type` | 輸入文字 |
| `browser_scroll` | 滾動頁面 |
| `browser_extract` | 提取頁面內容 |
| `browser_wait` | 等待指定秒數 |
| `done` | 標記任務完成 |

## 配置選項

| 參數 | 默認值 | 說明 |
|------|--------|------|
| `llm_provider` | `openai` | LLM 提供商 |
| `llm_model` | `gpt-4o-mini` | 使用的模型 |
| `headless` | `True` | 無頭模式運行瀏覽器 |
| `max_steps` | `20` | 最大執行步數 |
| `dom_max_length` | `8000` | DOM 蒸餾最大長度 |
| `save_state` | `True` | 保存執行狀態 |

## 雲端運行建議

### 成本優化

- **Colab Pro** ($10/月): 初步實驗和調試
- **RunPod/Lambda** (~$0.5/小時): 正式運行
- **推薦配置**: RTX 3060/4060 + 16GB RAM

### 資源優化技巧

1. 使用 `gpt-4o-mini` 或 `claude-3-haiku` 降低 API 成本
2. 啟用 DOM 蒸餾減少 token 消耗
3. 使用梯度累積和混合精度訓練（如需本地模型）

## 論文研究價值

OpenClaw-Lite 可用於以下研究方向的論文：

1. **效率分析**: 對比標準 Agent 與輕量化 Agent 的資源消耗
2. **延遲優化**: 測量去除中間件後的響應時間
3. **可訪問性**: 在低端硬件上運行複雜工作流
4. **Green AI**: 低資源消耗的 Agent 設計

## 貢獻指南

歡迎提交 Issue 和 Pull Request！

1. Fork 本項目
2. 創建特性分支 (`git checkout -b feature/amazing-feature`)
3. 提交更改 (`git commit -m 'Add amazing feature'`)
4. 推送分支 (`git push origin feature/amazing-feature`)
5. 開啟 Pull Request

## 許可證

MIT License - 詳見 [LICENSE](LICENSE) 文件

## 致謝

- [OpenClaw](https://github.com/openclaw/openclaw) - 原始項目
- [Playwright](https://playwright.dev/) - 瀏覽器自動化
- [Hugging Face](https://huggingface.co/) - LLM 模型

---

⭐️ 如果對你有幫助，請給個 Star！
