"""
OpenClaw-Lite 瀏覽器自動化模組
基於 Playwright 的輕量級瀏覽器控制
"""

import asyncio
import logging
from typing import Optional, Dict, Any, List
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class BrowserState:
    """瀏覽器狀態"""
    url: str = ""
    title: str = ""
    screenshot_path: Optional[str] = None
    html: str = ""


class BrowserController:
    """瀏覽器控制器"""
    
    def __init__(self, headless: bool = True, stealth: bool = True,
                 width: int = 1280, height: int = 720):
        self.headless = headless
        self.stealth = stealth
        self.width = width
        self.height = height
        self._browser = None
        self._context = None
        self._page = None
        self._state = BrowserState()
        
    async def start(self):
        """啟動瀏覽器"""
        try:
            from playwright.async_api import async_playwright
            
            pw = await async_playwright().start()
            
            # 選擇瀏覽器
            if self.stealth:
                # 使用 stealth 模式（更難被檢測）
                browser = await pw.chromium.launch(
                    headless=self.headless,
                    args=[
                        '--disable-blink-features=AutomationControlled',
                        '--no-sandbox',
                        '--disable-setuid-sandbox',
                        '--disable-dev-shm-usage',
                    ]
                )
            else:
                browser = await pw.chromium.launch(
                    headless=self.headless,
                    args=['--no-sandbox']
                )
            
            # 創建 context
            context = await browser.new_context(
                viewport={'width': self.width, 'height': self.height},
                user_agent='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36'
            )
            
            # 阻止廣告和跟踪
            if self.stealth:
                await context.route('**/*', self._block_resources)
            
            page = await context.new_page()
            
            self._browser = browser
            self._context = context
            self._page = page
            
            logger.info("Browser started successfully")
            
        except ImportError:
            logger.error("Playwright not installed. Run: pip install playwright && playwright install chromium")
            raise
            
    async def _block_resources(self, route):
        """阻止廣告和資源"""
        url = route.request.url
        
        # 阻止常見的廣告和跟蹤域名
        blocked = any(domain in url for domain in [
            'google-analytics', 'googletagmanager', 'facebook.net',
            'doubleclick', 'adservice', 'adsystem', 'adnxs',
            'criteo', 'taboola', 'outbrain'
        ])
        
        if blocked:
            await route.abort()
        else:
            await route.continue_()
    
    async def navigate(self, url: str) -> Dict[str, Any]:
        """導航到 URL"""
        if not self._page:
            return {"success": False, "error": "Browser not started"}
        
        try:
            response = await self._page.goto(url, wait_until="domcontentloaded", timeout=30000)
            
            self._state.url = self._page.url
            self._state.title = await self._page.title()
            
            return {
                "success": True,
                "url": self._state.url,
                "title": self._state.title,
                "status": response.status if response else None
            }
        except Exception as e:
logger.error(f"Navigation failed: {e}")
            return {"success": False, "error": str(e)}
    
    async def click(self, selector: str, index: int = 0) -> Dict[str, Any]:
        """點擊元素"""
        if not self._page:
            return {"success": False, "error": "Browser not started"}
        
        try:
            # 支持 CSS 選擇器和 XPath
            if selector.startswith('//') or selector.startswith('('):
                elements = await self._page.query_selector_all(f'xpath={selector}')
            else:
                elements = await self._page.query_selector_all(selector)
            
            if not elements:
                return {"success": False, "error": f"No element found: {selector}"}
            
            if index >= len(elements):
                return {"success": False, "error": f"Index {index} out of range"}
            
            await elements[index].click()
            
            return {
                "success": True,
                "action": "click",
                "selector": selector,
                "index": index
            }
        except Exception as e:
            logger.error(f"Click failed: {e}")
            return {"success": False, "error": str(e)}
    
    async def type_text(self, selector: str, text: str, clear: bool = True) -> Dict[str, Any]:
        """輸入文字"""
        if not self._page:
            return {"success": False, "error": "Browser not started"}
        
        try:
            element = await self._page.query_selector(selector)
            if not element:
                return {"success": False, "error": f"Element not found: {selector}"}
            
            if clear:
                await element.fill("")
            
            await element.fill(text)
            
            return {
                "success": True,
                "action": "type",
                "selector": selector,
                "text": text[:50] + "..." if len(text) > 50 else text
            }
        except Exception as e:
            logger.error(f"Type failed: {e}")
            return {"success": False, "error": str(e)}
    
    async def scroll(self, direction: str = "down", amount: int = 500) -> Dict[str, Any]:
        """滾動頁面"""
        if not self._page:
            return {"success": False, "error": "Browser not started"}
        
        try:
            if direction == "up":
                await self._page.evaluate(f"window.scrollBy(0, -{amount})")
            elif direction == "down":
                await self._page.evaluate(f"window.scrollBy(0, {amount})")
            elif direction == "top":
                await self._page.evaluate("window.scrollTo(0, 0)")
            elif direction == "bottom":
                await self._page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            
            return {
                "success": True,
                "action": "scroll",
                "direction": direction,
                "amount": amount
            }
        except Exception as e:
            logger.error(f"Scroll failed: {e}")
            return {"success": False, "error": str(e)}
    
    async def extract(self, selector: str, attribute: str = "text", 
                     all: bool = False) -> Dict[str, Any]:
        """提取元素內容"""
        if not self._page:
            return {"success": False, "error": "Browser not started"}
        
        try:
            if selector.startswith('//') or selector.startswith('('):
                elements = await self._page.query_selector_all(f'xpath={selector}')
            else:
                elements = await self._page.query_selector_all(selector)
            
            if not elements:
                return {"success": False, "error": f"No element found: {selector}"}
            
            results = []
            for elem in elements:
                if attribute == "text":
                    text = await elem.inner_text()
                    results.append(text)
                elif attribute == "html":
                    html = await elem.inner_html()
                    results.append(html)
                elif attribute == "href":
                    href = await elem.get_attribute("href")
                    results.append(href)
                elif attribute == "src":
                    src = await elem.get_attribute("src")
                    results.append(src)
                else:
                    attr = await elem.get_attribute(attribute)
                    results.append(attr)
            
            if not all:
                results = results[0] if results else None
            
            return {
                "success": True,
                "results": results,
                "count": len(results) if isinstance(results, list) else 1
            }
        except Exception as e:
            logger.error(f"Extract failed: {e}")
            return {"success": False, "error": str(e)}
    
    async def get_page_content(self, include_screenshot: bool = False) -> Dict[str, Any]:
        """獲取頁面內容"""
        if not self._page:
            return {"success": False, "error": "Browser not started"}
        
        try:
            # 獲取 HTML（DOM 蒸餾後的版本）
            html = await self._page.content()
            
            # 獲取標題和 URL
            title = await self._page.title()
            url = self._page.url
            
            result = {
                "success": True,
                "url": url,
                "title": title,
                "html": html,
                "html_length": len(html)
            }
            
            if include_screenshot:
                # 截圖
                import base64
                screenshot_bytes = await self._page.screenshot()
                screenshot_b64 = base64.b64encode(screenshot_bytes).decode()
                result["screenshot"] = f"data:image/png;base64,{screenshot_b64}"
            
            return result
            
        except Exception as e:
            logger.error(f"Get content failed: {e}")
            return {"success": False, "error": str(e)}
    
    async def wait(self, seconds: float) -> Dict[str, Any]:
        """等待"""
        if not self._page:
            return {"success": False, "error": "Browser not started"}
        
        try:
            await asyncio.sleep(seconds)
            return {"success": True, "waited": seconds}
        except Exception as e:
            return {"success": False, "error": str(e)}
    
    async def close(self):
        """關閉瀏覽器"""
        try:
            if self._page:
                await self._page.close()
            if self._context:
                await self._context.close()
            if self._browser:
                await self._browser.close()
            
            logger.info("Browser closed")
            
        except Exception as e:
            logger.error(f"Close failed: {e}")
    
    def get_state(self) -> BrowserState:
        """獲取當前狀態"""
        return self._state


# 同步包裝器（更易使用）
class SyncBrowser:
    """同步瀏覽器包裝器"""
    
    def __init__(self, headless: bool = True, stealth: bool = True,
                 width: int = 1280, height: int = 720):
        self._async_browser = BrowserController(headless, stealth, width, height)
        self._loop = None
        
    def start(self):
        """啟動瀏覽器（同步）"""
        import nest_asyncio
        nest_asyncio.apply()
        
        self._loop = asyncio.get_event_loop()
        return self._loop.run_until_complete(self._async_browser.start())
    
    def navigate(self, url: str) -> Dict[str, Any]:
        return self._loop.run_until_complete(self._async_browser.navigate(url))
    
    def click(self, selector: str, index: int = 0) -> Dict[str, Any]:
        return self._loop.run_until_complete(self._async_browser.click(selector, index))
    
    def type_text(self, selector: str, text: str, clear: bool = True) -> Dict[str, Any]:
        return self._loop.run_until_complete(
            self._async_browser.type_text(selector, text, clear)
        )
    
    def scroll(self, direction: str = "down", amount: int = 500) -> Dict[str, Any]:
        return self._loop.run_until_complete(
            self._async_browser.scroll(direction, amount)
        )
    
    def extract(self, selector: str, attribute: str = "text", 
                all: bool = False) -> Dict[str, Any]:
        return self._loop.run_until_complete(
            self._async_browser.extract(selector, attribute, all)
        )
    
    def get_page_content(self, include_screenshot: bool = False) -> Dict[str, Any]:
        return self._loop.run_until_complete(
            self._async_browser.get_page_content(include_screenshot)
        )
    
    def wait(self, seconds: float) -> Dict[str, Any]:
        return self._loop.run_until_complete(self._async_browser.wait(seconds))
    
    def close(self):
        return self._loop.run_until_complete(self._async_browser.close())


# 工廠函數
def create_browser(config) -> BrowserController:
    """創建瀏覽器控制器"""
    return BrowserController(
        headless=config.headless,
        stealth=config.stealth,
        width=config.browser_width,
        height=config.browser_height
    )
