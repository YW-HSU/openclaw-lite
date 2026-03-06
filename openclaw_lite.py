#!/usr/bin/env python3
"""
OpenClaw-Lite CLI 入口點
"""

import sys
import os

# 確保可以從項目根目錄運行
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from openclaw_lite.cli import main

if __name__ == "__main__":
    main()
