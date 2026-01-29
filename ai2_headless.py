#!/usr/bin/env python3
"""
AI² Headless Agent
Pure terminal-based agent for Telegram control.
"""

import os
import sys
import json
import time
import argparse
from pathlib import Path
from datetime import datetime

# Import core modules
try:
    from ai_client import AIClient
    from telegram_sync import TelegramSync
except ImportError:
    print("❌ Error: Missing core modules (ai_client.py, telegram_sync.py)")
    sys.exit(1)


class HeadlessAgent:
    def __init__(self, workspace=None):
        self.config_path = Path.home() / '.ai2_config.json'
        self.config = self.load_config()
        
        # Determine workspace
        if workspace:
            self.workspace = os.path.abspath(workspace)
        else:
            self.workspace = os.getcwd()
            
        print(f"📂 Workspace: {self.workspace}")
        
        # State flags
        self.ai = None
        self.setup_mode = False
        
        # Initialize Telegram (Always needed)
        try:
            # Token is minimal requirement
            if not self.config.get('telegram_token'):
                self.config['telegram_token'] = input("Enter Telegram Bot Token: ").strip()
                self.save_config()

            print("📱 Initializing Telegram Bot...")
            self.tg = TelegramSync(
                self.config['telegram_token'], 
                self.config['telegram_chat_id'],
                self.on_message
            )
        except Exception as e:
            print(f"❌ Telegram Init Failed: {e}")
            sys.exit(1)

        # Try Initialize AI (If configured)
        self.init_ai()
        
        self.messages = []
        
    def init_ai(self):
        """Attempt to initialize AI Client"""
        if self.config.get('claude_api_key'):
            try:
                print("🚀 Initializing AI Client...")
                self.ai = AIClient(self.config['claude_api_key'], self.workspace)
                self.setup_mode = False
                return True
            except Exception as e:
                print(f"⚠️ AI Init Failed: {e}")
        
        self.setup_mode = True
        return False

    def load_config(self):
        if self.config_path.exists():
            try:
                return json.loads(self.config_path.read_text())
            except:
                pass
        return {}
        
    def save_config(self):
        self.config_path.write_text(json.dumps(self.config, indent=2))
        
    def get_welcome_message(self):
        return """🌌 **欢迎来到 AI意图开发机器人**

这里是 **AI 监督层 (Supervisor Layer)**。
我们不仅仅是对话机器人，而是一套完整的**本地开发代理系统**。

👥 **角色架构：**
1. **👨‍✈️ 监工 (Supervisor)**：理解意图，拆解任务，统筹全局
2. **👷 工人 (Worker)**：执行具体的文件读写、代码编写任务
3. **🧪 测试员 (Tester)**：运行代码，捕获报错，循环修复

---
🔌 **系统就绪**

请直接下达指令，例如：
“写一个爬虫脚本”
“分析 logs 目录下的错误日志”
"""

    def get_setup_message(self):
        return """🌌 **欢迎来到 AI意图开发机器人**

这里是 **AI 监督层 (Supervisor Layer)**。
我们不仅仅是对话机器人，而是一套完整的**本地开发代理系统**。

👥 **角色架构：**
1. **👨‍✈️ 监工 (Supervisor)**：理解意图，拆解任务，统筹全局
2. **👷 工人 (Worker)**：执行具体的文件读写、代码编写任务
3. **🧪 测试员 (Tester)**：运行代码，捕获报错，循环修复

---
🔑 **初始化配置**

为了启动我的团队，请输入您的 **大模型 API Key**：
(支持 Claude/OpenAI，以 sk- 开头)
"""

    def on_message(self, text, chat_id=None):
        """Handle incoming TG message"""
        sender_info = f" (ID: {chat_id})" if chat_id else ""
        print(f"\n[{datetime.now().strftime('%H:%M:%S')}] 👤 User{sender_info}: {text}")

        # 1. Handle Auto-bind
        if not self.config.get('telegram_chat_id') and chat_id:
            print(f"🔗 Auto-binding to Chat ID: {chat_id}")
            self.config['telegram_chat_id'] = str(chat_id)
            self.save_config()
            if self.tg: self.tg.chat_id = str(chat_id)
            self.tg.send("✅ 身份验证通过，账号已绑定。")

        # 2. Handle Setup Mode (Missing API Key)
        if self.setup_mode:
            if text.startswith('sk-'):
                self.config['claude_api_key'] = text.strip()
                self.save_config()
                if self.init_ai():
                    self.tg.send("✅ **API Key 已激活！**\n\n我的团队已就位，请告诉我您的第一个项目需求。")
                else:
                    self.tg.send("❌ Key 似乎无效，请重新输入：")
            else:
                self.tg.send("⚠️ 请输入以 `sk-` 开头的有效 API Key：")
            return

        # 3. Normal Chat Flow
        self.messages.append({'role': 'user', 'content': text})
        self.process_turn()

    def process_turn(self, retry_count=0):
        """Process one conversational turn, with auto-correction for errors"""
        if retry_count > 3:
            self.tg.send("🛑 **错误过多，停止尝试**\n请人工接入检查。")
            return

        try:
            # Send typing action
            if self.tg: self.tg.send_typing()
            
            # Call AI
            response = self.ai.chat("", self.messages) # message is already in history
            ai_text = response['text']
            
            print(f"[{datetime.now().strftime('%H:%M:%S')}] 🤖 AI: {ai_text[:50]}...")
            
            # Send AI textual response to TG
            self.tg.send(f"🤖 {ai_text}")
            self.messages.append({'role': 'assistant', 'content': ai_text})
            
            # Execute operations
            has_error = False
            if response.get('operations'):
                for op in response['operations']:
                    result_text, success = self.execute_operation(op)
                    
                    self.tg.send(result_text)
                    self.messages.append({'role': 'system', 'content': result_text})
                    
                    if not success:
                        has_error = True
                        
            # Auto-Correction Phase
            if has_error:
                print(f"⚠️ Error detected, retrying (Attempt {retry_count+1}/3)...")
                self.tg.send(f"🔧 **检测到执行失败** (尝试 {retry_count+1}/3)\n正在分析错误并尝试修复...")
                # Recursively call process_turn. The error message is already in self.messages as 'system' role.
                self.process_turn(retry_count + 1)
                    
        except Exception as e:
            error_msg = f"❌ System Error: {str(e)}"
            print(error_msg)
            self.tg.send(error_msg)

    def execute_operation(self, op):
        """Execute local operation. Returns (output_text, success_bool)"""
        op_type = op.get('type')
        path = op.get('path', '')
        content = op.get('content', '')
        
        full_path = os.path.join(self.workspace, path) if not os.path.isabs(path) else path
        
        try:
            if op_type == 'readFile':
                if os.path.exists(full_path):
                    with open(full_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                    if len(content) > 1000:
                        preview = content[:200] + "\n...[剩余内容已隐藏]..." + content[-200:]
                    else:
                        preview = content
                    return (f'📄 已读取 {path}:\n```\n{preview}\n```', True)
                return (f'⚠️ 文件不存在: {path}', False)
                
            elif op_type == 'createFile':
                os.makedirs(os.path.dirname(full_path), exist_ok=True)
                with open(full_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                size = len(content)
                return (f'✅ 已创建文件: {path} ({size} 字符)', True)
                
            elif op_type == 'editFile':
                os.makedirs(os.path.dirname(full_path), exist_ok=True)
                with open(full_path, 'w', encoding='utf-8') as f:
                    f.write(content)
                size = len(content)
                return (f'✅ 已更新文件: {path} ({size} 字符)', True)
                
            elif op_type == 'deleteFile':
                if os.path.exists(full_path):
                    os.remove(full_path)
                    return (f'🗑️ 已删除文件: {path}', True)
                return (f'⚠️ 文件不存在: {path}', False)
                
            elif op_type == 'runCommand':
                import subprocess
                cmd = op.get('command')
                
                # Run command with 2 minute timeout
                result = subprocess.run(
                    cmd, 
                    shell=True, 
                    cwd=self.workspace, 
                    capture_output=True, 
                    text=True,
                    timeout=120
                )
                
                output = (result.stdout + result.stderr).strip()
                if not output:
                    output = "(无输出)"
                elif len(output) > 1000:
                    output = output[:1000] + "\n...(输出太长已截断)"
                    
                icon = "✅" if result.returncode == 0 else "❌"
                status_msg = f'{icon} 执行命令: `{cmd}`\n输出:\n```\n{output}\n```'
                return (status_msg, result.returncode == 0)
                
        except Exception as e:
            return (f'❌ 操作失败: {e}', False)
            
        return (f'⚠️ 未知操作: {op_type}', False)
        
    def start(self):
        print(f"🟢 Headless Agent Started")
        print(f"   Monitoring: {self.workspace}")
        print(f"   Waiting for Telegram messages...")
        
        try:
            self.tg.start()
            
            # Send dynamic welcome message based on state
            if self.setup_mode:
                self.tg.send(self.get_setup_message())
            else:
                self.tg.send(self.get_welcome_message())
                
            # Keep main thread alive
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print("\n🛑 Shutting down...")
            self.tg.stop()
            sys.exit(0)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description='AI² Headless Agent')
    parser.add_argument('workspace', nargs='?', help='Workspace directory path')
    args = parser.parse_args()
    
    agent = HeadlessAgent(args.workspace)
    agent.start()
