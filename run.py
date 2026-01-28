#!/usr/bin/env python3
"""Quick start script for AI²"""

import asyncio
import sys
from pathlib import Path

# Ensure src is in path
sys.path.insert(0, str(Path(__file__).parent))

from src.main import main

if __name__ == "__main__":
    asyncio.run(main())
