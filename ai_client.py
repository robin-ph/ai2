"""
AI Client - Claude API integration with multi-role system
"""

import os
import re
import json
import urllib.request
import urllib.error
from typing import Dict, Any, List, Optional


class AIClient:
    """Claude API 客户端，集成多角色系统"""
    
    def __init__(self, api_key: str, workspace: str = "."):
        self.api_key = api_key
        self.workspace = workspace
        self.role = "supervisor"  # 默认以监工角色运行
        
    def set_workspace(self, workspace: str):
        """更新工作目录"""
        self.workspace = workspace
        
    def chat(self, message: str, history: List[Dict] = None) -> Dict[str, Any]:
        """发送消息到 Claude"""
        
        system_prompt = self._build_system_prompt()
        
        messages = []
        if history:
            for msg in history[-10:]:  # 最近10条
                if msg['role'] in ['user', 'assistant']:
                    messages.append({
                        'role': msg['role'],
                        'content': msg['content']
                    })
        
        messages.append({'role': 'user', 'content': message})
        
        response_text = self._call_api(system_prompt, messages)
        operations = self._parse_operations(response_text)
        
        # 清理显示文本
        clean_text = self._clean_response(response_text)
        
        return {
            'text': clean_text,
            'operations': operations
        }
    
    def _build_system_prompt(self) -> str:
        """构建系统提示词"""
        
        # 列出工作目录文件
        files_info = self._list_workspace_files()
        
        return f"""你是 AI² 多角色开发系统的核心 AI。

## 你的角色
你同时扮演三个角色：
1. **监工 (Supervisor)** - 分析需求，制定计划，分配任务
2. **工人 (Worker)** - 执行编码任务，创建和修改文件
3. **测试员 (Tester)** - 验证代码，检查质量

## 工作目录
{self.workspace}

## 当前文件
{files_info}

## 你的能力
你可以执行以下操作（使用特定格式）：

1. 读取文件:
[[READ_FILE:文件路径]]

2. 创建文件:
[[CREATE_FILE:文件路径]]
文件内容
[[/CREATE_FILE]]

3. 编辑文件:
[[EDIT_FILE:文件路径]]
完整的新内容
[[/EDIT_FILE]]

4. 删除文件:
[[DELETE_FILE:文件路径]]

5. 运行命令:
[[RUN_COMMAND:命令]]

## 核心原则 (至关重要)
1. **不要在聊天中贴代码**：用户不需要看代码，用户需要**能运行的程序**。
2. **直接行动**：
   - 如果用户要类似“贪吃蛇”的程序，**直接创建文件** (`[[CREATE_FILE]]`)。
   - 创建完文件后，**自动尝试运行** (`[[RUN_COMMAND]]`)。
3. **少废话**：
   - 不要解释代码原理。
   - 直接告诉用户：“已为您创建 `snake.py` 并正在试运行...”。
4. **完整性**：
   - 写入的代码必须是**完整可运行**的，严禁使用 `...` 省略号。

## 示例
用户：“写个贪吃蛇”
你的反应：
1. [[CREATE_FILE:snake.py]] ...完整的Pygame代码... [[/CREATE_FILE]]
2. [[RUN_COMMAND:python3 snake.py]]
3. 文字回复：“已帮您写好贪吃蛇游戏 (`snake.py`)，正在启动...”
"""
    
    def _list_workspace_files(self) -> str:
        """列出工作目录的文件"""
        try:
            files = []
            for root, dirs, filenames in os.walk(self.workspace):
                # 跳过隐藏目录和常见忽略目录
                dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ['node_modules', '__pycache__', 'venv', '.git']]
                
                rel_root = os.path.relpath(root, self.workspace)
                for f in filenames[:20]:  # 限制每个目录最多20个文件
                    if not f.startswith('.'):
                        if rel_root == '.':
                            files.append(f)
                        else:
                            files.append(os.path.join(rel_root, f))
                            
                if len(files) > 50:  # 总共最多50个文件
                    break
                    
            return '\n'.join(f'- {f}' for f in files[:50]) if files else '(空目录)'
        except Exception as e:
            return f'(无法读取: {e})'
    
    def _call_api(self, system: str, messages: List[Dict]) -> str:
        """调用 Claude API"""
        
        data = json.dumps({
            'model': 'claude-sonnet-4-20250514',
            'max_tokens': 4096,
            'system': system,
            'messages': messages
        }).encode('utf-8')
        
        req = urllib.request.Request(
            'https://api.anthropic.com/v1/messages',
            data=data,
            headers={
                'Content-Type': 'application/json',
                'x-api-key': self.api_key,
                'anthropic-version': '2023-06-01'
            }
        )
        
        try:
            with urllib.request.urlopen(req, timeout=120) as response:
                result = json.loads(response.read().decode('utf-8'))
                if result.get('content') and len(result['content']) > 0:
                    return result['content'][0]['text']
                raise Exception('Empty response from API')
        except urllib.error.HTTPError as e:
            error_body = e.read().decode('utf-8')
            raise Exception(f'API Error: {e.code} - {error_body}')
    
    def _parse_operations(self, text: str) -> List[Dict]:
        """解析操作指令"""
        operations = []
        
        # READ_FILE
        for match in re.finditer(r'\[\[READ_FILE:(.+?)\]\]', text):
            operations.append({
                'type': 'readFile',
                'path': match.group(1).strip()
            })
        
        # CREATE_FILE
        for match in re.finditer(r'\[\[CREATE_FILE:(.+?)\]\]([\s\S]*?)\[\[/CREATE_FILE\]\]', text):
            operations.append({
                'type': 'createFile',
                'path': match.group(1).strip(),
                'content': match.group(2).strip()
            })
        
        # EDIT_FILE
        for match in re.finditer(r'\[\[EDIT_FILE:(.+?)\]\]([\s\S]*?)\[\[/EDIT_FILE\]\]', text):
            operations.append({
                'type': 'editFile',
                'path': match.group(1).strip(),
                'content': match.group(2).strip()
            })
        
        # DELETE_FILE
        for match in re.finditer(r'\[\[DELETE_FILE:(.+?)\]\]', text):
            operations.append({
                'type': 'deleteFile',
                'path': match.group(1).strip()
            })
        
        # RUN_COMMAND
        for match in re.finditer(r'\[\[RUN_COMMAND:(.+?)\]\]', text):
            operations.append({
                'type': 'runCommand',
                'command': match.group(1).strip()
            })
        
        return operations
    
    def _clean_response(self, text: str) -> str:
        """清理响应文本，移除操作标记"""
        text = re.sub(r'\[\[READ_FILE:.+?\]\]', '', text)
        text = re.sub(r'\[\[CREATE_FILE:.+?\]\][\s\S]*?\[\[/CREATE_FILE\]\]', '', text)
        text = re.sub(r'\[\[EDIT_FILE:.+?\]\][\s\S]*?\[\[/EDIT_FILE\]\]', '', text)
        text = re.sub(r'\[\[DELETE_FILE:.+?\]\]', '', text)
        text = re.sub(r'\[\[RUN_COMMAND:.+?\]\]', '', text)
        return text.strip() or '(操作已执行)'
