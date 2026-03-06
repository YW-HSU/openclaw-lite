"""
OpenClaw-Lite DOM 蒸餾模組
將 HTML 轉換為精煉的文本表示，大幅減少 token 消耗
"""

import re
import json
import logging
from typing import Dict, Any, List, Optional
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


class DOMDistiller:
    """DOM 蒸餾器 - 將 HTML 轉換為 LLM 可讀的精煉格式"""
    
    def __init__(self, max_length: int = 8000, include_images: bool = False,
                 block_ads: bool = True):
        self.max_length = max_length
        self.include_images = include_images
        self.block_ads = block_ads
        
        # 廣告和跟蹤選擇器
        self.ad_selectors = [
            'script', 'style', 'iframe', 'noscript',
            '[class*="ad-"]', '[class*="ads-"]', '[class*="advertisement"]',
            '[id*="ad-"]', '[id*="ads-"]', '[id*="advertisement"]',
            '[class*="social"]', '[class*="share"]',
            '[class*="sidebar"]', '[class*="footer"]', '[class*="header"]',
            '[aria-hidden="true"]'
        ]
        
    def distill(self, html: str) -> str:
        """將 HTML 蒸餾為精煉文本"""
        try:
            # 解析 HTML
            soup = BeautifulSoup(html, 'html.parser')
            
            # 移除不需要的元素
            if self.block_ads:
                for selector in self.ad_selectors:
                    for elem in soup.select(selector):
                        elem.decompose()
            
            # 移除 script 和 style
            for elem in soup(['script', 'style', 'noscript']):
                elem.decompose()
            
            # 提取主要內容
            content = self._extract_content(soup)
            
            # 壓縮空白
            content = self._compress_whitespace(content)
            
            # 截斷到最大長度
            if len(content) > self.max_length * 4:  # rough char to token conversion
                content = content[:self.max_length * 4] + "\n\n[... Content truncated ...]"
            
            return content
            
        except Exception as e:
            logger.error(f"DOM distillation failed: {e}")
            return html[:self.max_length * 4]  # Fallback to truncated HTML
    
    def _extract_content(self, soup: BeautifulSoup) -> str:
        """提取頁面主要內容"""
        lines = []
        
        # 優先提取主要內容區域
        main_content = (
            soup.select_one('main') or 
            soup.select_one('article') or 
            soup.select_one('[role="main"]') or
            soup.select_one('.content') or
            soup.select_one('#content') or
            soup.body
        )
        
        if not main_content:
            main_content = soup
        
        # 遍歷 DOM 樹
        self._process_element(main_content, lines, depth=0)
        
        return "\n".join(lines)
    
    def _process_element(self, element, lines: List[str], depth: int, max_depth: int = 6):
        """遞歸處理元素"""
        if depth > max_depth:
            return
            
        # 處理文本節點
        if element.name is None:  # Text node
            text = str(element).strip()
            if text and len(text) > 1:
                # 避免重複內容
                if not lines or lines[-1] != text:
                    indent = "  " * depth
                    lines.append(f"{indent}{text}")
            return
        
        # 跳過某些標籤
        skip_tags = ['script', 'style', 'nav', 'footer', 'header', 'aside']
        if element.name in skip_tags:
            return
        
        # 處理表單元素
        if element.name in ['input', 'button', 'select', 'textarea']:
            self._process_form_element(element, lines, depth)
            return
        
        # 處理鏈接
        if element.name == 'a':
            self._process_link(element, lines, depth)
        
        # 處理圖片
        if element.name == 'img' and self.include_images:
            self._process_image(element, lines, depth)
        
        # 處理標題
        if element.name in ['h1', 'h2', 'h3', 'h4', 'h5', 'h6']:
            text = element.get_text(strip=True)
            if text:
                indent = "  " * depth
                lines.append(f"{indent}## {text}")
        
        # 遞歸處理子元素
        for child in element.children:
            if hasattr(child, 'name'):
                self._process_element(child, lines, depth + 1, max_depth)
    
    def _process_form_element(self, element, lines: List[str], depth: int):
        """處理表單元素"""
        indent = "  " * depth
        
        elem_type = element.get('type', 'text')
        name = element.get('name', element.get('id', ''))
        placeholder = element.get('placeholder', '')
        text = element.get_text(strip=True)
        
        if element.name == 'button':
            btn_text = text or element.get('value', '') or 'Button'
            lines.append(f"{indent}[BUTTON: {btn_text}]")
            
        elif element.name == 'select':
            options = [opt.get_text(strip=True) for opt in element.find_all('option')]
            if options:
                lines.append(f"{indent}[SELECT: {name} | Options: {', '.join(options[:5])}]")
                
        elif element.name == 'textarea':
            lines.append(f"{indent}[TEXTAREA: {name} | Placeholder: {placeholder}]")
            
        elif elem_type in ['text', 'email', 'password', 'search', 'number']:
            lines.append(f"{indent}[INPUT: {name} | Type: {elem_type} | Placeholder: {placeholder}]")
            
        elif elem_type in ['checkbox', 'radio']:
            checked = "checked" if element.has_attr('checked') else ""
            lines.append(f"{indent}[CHECKBOX: {name} {checked}]")
    
    def _process_link(self, element, lines: List[str], depth: int):
        """處理鏈接"""
        text = element.get_text(strip=True)
        href = element.get('href', '')
        
        if text and href:
            indent = "  " * depth
            # 截斷過長的文本
            if len(text) > 50:
                text = text[:50] + "..."
            lines.append(f"{indent}[LINK: {text} -> {href}]")
    
    def _process_image(self, element, lines: List[str], depth: int):
        """處理圖片"""
        alt = element.get('alt', '')
        src = element.get('src', '')
        
        if alt or src:
            indent = "  " * depth
            lines.append(f"{indent}[IMAGE: {alt or src}]")
    
    def _compress_whitespace(self, text: str) -> str:
        """壓縮空白字符"""
        # 將多個空白替換為單個空格
        text = re.sub(r'\s+', ' ', text)
        # 移除過短的行
        lines = [line.strip() for line in text.split('\n') if line.strip()]
        return '\n'.join(lines)
    
    def to_markdown(self, html: str) -> str:
        """將 HTML 轉換為 Markdown 格式"""
        soup = BeautifulSoup(html, 'html.parser')
        
        md_lines = []
        
        # 標題
        for i in range(1, 7):
            for h in soup.find_all(f'h{i}'):
                text = h.get_text(strip=True)
                if text:
                    md_lines.append(f"{'#' * i} {text}")
        
        # 段落
        for p in soup.find_all('p'):
            text = p.get_text(strip=True)
            if text:
                md_lines.append(f"\n{text}\n")
        
        # 鏈接
        for a in soup.find_all('a'):
            text = a.get_text(strip=True)
            href = a.get('href', '')
            if text and href:
                md_lines.append(f"- [{text}]({href})")
        
        # 列表
        for ul in soup.find_all('ul'):
            for li in ul.find_all('li'):
                text = li.get_text(strip=True)
                if text:
                    md_lines.append(f"  - {text}")
        
        # 表格
        for table in soup.find_all('table'):
            md_lines.append("\n| " + " | ".join(["Column"] * 3) + " |")
            md_lines.append("|" + "|".join(["---"] * 3) + "|")
        
        return '\n'.join(md_lines) if md_lines else self.distill(html)


class ElementExtractor:
    """元素提取器 - 從蒸餾後的 DOM 中提取特定元素"""
    
    def __init__(self, distilled_content: str):
        self.content = distilled_content
        self._build_index()
    
    def _build_index(self):
        """構建索引"""
        self.index = {
            'buttons': [],
            'inputs': [],
            'links': [],
            'selects': [],
            'headings': []
        }
        
        # 提取按鈕
        for match in re.finditer(r'\[BUTTON: ([^\]]+)\]', self.content):
            self.index['buttons'].append({
                'text': match.group(1),
                'position': match.start()
            })
        
        # 提取輸入框
        for match in re.finditer(r'\[INPUT: ([^\]]+)\]', self.content):
            self.index['inputs'].append({
                'text': match.group(1),
                'position': match.start()
            })
        
        # 提取鏈接
        for match in re.finditer(r'\[LINK: ([^\]]+) -> ([^\]]+)\]', self.content):
            self.index['links'].append({
                'text': match.group(1),
                'url': match.group(2),
                'position': match.start()
            })
        
        # 提取選擇框
        for match in re.finditer(r'\[SELECT: ([^\]]+)\]', self.content):
            self.index['selects'].append({
                'text': match.group(1),
                'position': match.start()
            })
        
        # 提取標題
        for match in re.finditer(r'## (.+)', self.content):
            self.index['headings'].append({
                'text': match.group(1),
                'position': match.start()
            })
    
    def find_by_text(self, text: str, element_type: str = 'all') -> List[Dict]:
        """根據文本查找元素"""
        text_lower = text.lower()
        results = []
        
        for etype in [element_type] if element_type != 'all' else self.index.keys():
            for item in self.index.get(etype, []):
                if text_lower in item.get('text', '').lower():
                    results.append({**item, 'type': etype})
        
        return results
    
    def get_clickable_elements(self) -> List[Dict]:
        """獲取所有可點擊的元素"""
        elements = []
        
        for btn in self.index['buttons']:
            elements.append({
                'type': 'button',
                'selector': f'text={btn["text"]}',
                'description': btn['text']
            })
        
        for link in self.index['links']:
            elements.append({
                'type': 'link',
                'selector': f'link={link["text"]}',
                'description': f'{link["text"]} -> {link["url"]}'
            })
        
        return elements
    
    def get_input_elements(self) -> List[Dict]:
        """獲取所有輸入元素"""
        elements = []
        
        for inp in self.index['inputs']:
            elements.append({
                'type': 'input',
                'selector': inp['text'].split('|')[0].strip(),
                'description': inp['text']
            })
        
        for sel in self.index['selects']:
            elements.append({
                'type': 'select',
                'selector': sel['text'].split('|')[0].strip(),
                'description': sel['text']
            })
        
        return elements


# 工廠函數
def create_distiller(config) -> DOMDistiller:
    """創建 DOM 蒸餾器"""
    return DOMDistiller(
        max_length=config.dom_max_length,
        include_images=config.dom_include_images,
        block_ads=config.dom_block_ads
    )
