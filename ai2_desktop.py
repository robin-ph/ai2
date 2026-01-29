#!/usr/bin/env python3
"""
AI² Desktop Client - Project Context Aware
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import threading
import os
import json
from pathlib import Path

# Import from existing project
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from ai_client import AIClient
    from telegram_sync import TelegramSync
except ImportError:
    AIClient = None
    TelegramSync = None


class AI2Desktop:
    """AI² 桌面客户端 - 支持严格项目上下文管理"""
    
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("AI²")
        self.root.geometry("600x800")
        self.root.configure(bg='#1e1e1e')
        
        # 配置路径
        self.config_path = Path.home() / '.ai2_config.json'
        self.config = self.load_config()
        
        # 初始化状态
        self.workspace = self.config.get('workspace', '')
        self.messages = []
        self.ai_client = None
        self.telegram = None
        
        # 构建 UI
        self.setup_ui()
        
        # 初始化服务
        self.setup_services()
        
        # 如果没有项目，提示选择
        if not self.workspace or not os.path.exists(self.workspace):
            self.root.after(500, self.change_project)
        else:
            self.add_message('system', f'📂 当前项目: {self.workspace}\n上下文已加载。')
        
    def load_config(self):
        if self.config_path.exists():
            try:
                return json.loads(self.config_path.read_text())
            except:
                pass
        return {}
    
    def save_config(self):
        self.config['workspace'] = self.workspace
        self.config_path.write_text(json.dumps(self.config, indent=2))
        
    def setup_ui(self):
        """设置 UI"""
        style = ttk.Style()
        style.theme_use('clam')
        
        bg = '#1e1e1e'
        fg = '#d4d4d4'
        accent = '#007acc'
        panel_bg = '#252526'
        
        # --- 顶部项目栏 (新增) ---
        project_frame = tk.Frame(self.root, bg=panel_bg, height=45)
        project_frame.pack(fill='x', padx=0, pady=0)
        project_frame.pack_propagate(False)
        
        # 项目图标
        tk.Label(
            project_frame, 
            text="📁", 
            bg=panel_bg, 
            fg='#d4d4d4',
            font=('Segoe UI Emoji', 12)
        ).pack(side='left', padx=(15, 5))
        
        # 项目路径显示
        self.project_label = tk.Label(
            project_frame, 
            text="未选择项目", 
            bg=panel_bg, 
            fg='#ffffff',
            font=('SF Pro', 12, 'bold')
        )
        self.project_label.pack(side='left', padx=5)
        
        # 切换按钮
        tk.Button(
            project_frame,
            text="切换项目",
            command=self.change_project,
            bg='#3c3c3c',
            fg='white',
            relief='flat',
            font=('SF Pro', 10),
            padx=10,
            pady=2
        ).pack(side='right', padx=10, pady=8)
        
        # --- 状态栏 ---
        status_frame = tk.Frame(self.root, bg=bg)
        status_frame.pack(fill='x', padx=10, pady=(5,0))
        
        self.status_label = tk.Label(
            status_frame, 
            text="● 系统就绪", 
            bg=bg, 
            fg='#808080',
            font=('SF Pro', 10)
        )
        self.status_label.pack(side='left')
        
        settings_btn = tk.Label(
            status_frame,
            text="⚙ 设置",
            bg=bg,
            fg='#808080',
            font=('SF Pro', 10),
            cursor='hand2'
        )
        settings_btn.pack(side='right')
        settings_btn.bind('<Button-1>', lambda e: self.show_settings())
        
        # --- 聊天区域 ---
        self.chat_display = scrolledtext.ScrolledText(
            self.root,
            wrap='word',
            bg=bg,
            fg=fg,
            font=('SF Pro', 13),
            relief='flat',
            insertbackground=fg,
            selectbackground=accent,
            padx=15,
            pady=15
        )
        self.chat_display.pack(fill='both', expand=True, padx=0, pady=10)
        self.chat_display.config(state='disabled')
        
        # 标签颜色
        self.chat_display.tag_config('user', foreground='#9cdcfe', spacing1=10)
        self.chat_display.tag_config('assistant', foreground='#d4d4d4', spacing1=5)
        self.chat_display.tag_config('system', foreground='#6a9955', spacing1=10, font=('SF Pro', 11, 'italic'))
        self.chat_display.tag_config('error', foreground='#f48771', spacing1=5)
        self.chat_display.tag_config('path', foreground='#ce9178', underline=True)
        
        # --- 输入区域 ---
        input_frame = tk.Frame(self.root, bg=panel_bg)
        input_frame.pack(fill='x', side='bottom')
        
        self.input_text = tk.Text(
            input_frame,
            height=4,
            bg=panel_bg,
            fg=fg,
            font=('SF Pro', 13),
            relief='flat',
            insertbackground=fg,
            padx=15,
            pady=10
        )
        self.input_text.pack(fill='x', side='left', expand=True)
        self.input_text.bind('<Return>', self.on_enter)
        self.input_text.bind('<Shift-Return>', lambda e: None)
        
        send_btn = tk.Label(
            input_frame,
            text="发送",
            bg=accent,
            fg='white',
            font=('SF Pro', 12, 'bold'),
            width=8,
            cursor='hand2'
        )
        send_btn.pack(side='right', fill='y')
        send_btn.bind('<Button-1>', lambda e: self.send_message())

    def update_project_display(self):
        """更新项目显示"""
        name = os.path.basename(self.workspace) if self.workspace else "未选择"
        self.project_label.config(text=name)
        self.root.title(f"AI² - {name}" if name else "AI²")
        
    def change_project(self):
        """切换项目目录"""
        path = filedialog.askdirectory(title="选择项目文件夹 (上下文根目录)")
        if path:
            self.workspace = path
            self.save_config()
            self.update_project_display()
            
            # 重置 AI 客户端上下文
            if self.ai_client:
                self.ai_client.set_workspace(path)
                
            # 清空聊天历史（严格上下文管理）
            self.messages = []
            self.chat_display.config(state='normal')
            self.chat_display.delete('1.0', 'end')
            self.chat_display.config(state='disabled')
            
            self.add_message('system', f'✨ 已切换到项目: {path}\n上下文已重置。AI 现在将专注于此目录下的文件。')
            
    def setup_services(self):
        api_key = self.config.get('claude_api_key')
        if api_key:
            try:
                self.ai_client = AIClient(api_key, self.workspace)
                self.status_label.config(text="● AI 就绪", fg='#4ec9b0')
            except Exception as e:
                self.add_message('error', f'AI 初始化失败: {e}')
        
        # Telegram setup... (Keep existing logic)
        tg_token = self.config.get('telegram_token')
        tg_chat_id = self.config.get('telegram_chat_id')
        if tg_token and tg_chat_id:
            try:
                self.telegram = TelegramSync(tg_token, tg_chat_id, self.on_telegram_message)
                self.telegram.start()
            except Exception as e:
                print(f"TG Error: {e}")
                
        self.update_project_display()

    # ... (Keep existing message handling methods) ...
    def add_message(self, role, content):
        self.chat_display.config(state='normal')
        
        role_map = {'user': '👤 你', 'assistant': '🤖 AI', 'system': '📌 系统', 'error': '❌ 错误'}
        prefix = role_map.get(role, role)
        
        self.chat_display.insert('end', f'\n{prefix}:\n', role)
        self.chat_display.insert('end', f'{content}\n', role)
        
        self.chat_display.see('end')
        self.chat_display.config(state='disabled')
        self.messages.append({'role': role, 'content': content})

    def on_enter(self, event):
        if not event.state & 1:
            self.send_message()
            return 'break'

    def send_message(self):
        message = self.input_text.get('1.0', 'end').strip()
        if not message: return
        self.input_text.delete('1.0', 'end')
        self.add_message('user', message)
        threading.Thread(target=self.process_message, args=(message,), daemon=True).start()

    def process_message(self, message):
        if not self.ai_client:
            self.root.after(0, lambda: self.add_message('error', '请先配置 API Key'))
            return
            
        try:
            # 确保 workspace 正确
            if not self.workspace:
                self.root.after(0, lambda: self.add_message('error', '请先选择项目文件夹'))
                return

            response = self.ai_client.chat(message, self.messages)
            self.root.after(0, lambda: self.add_message('assistant', response['text']))
            
            if response.get('operations'):
                for op in response['operations']:
                    result = self.execute_operation(op)
                    self.root.after(0, lambda r=result: self.add_message('system', r))
                    
            if self.telegram:
                self.telegram.send(f"👤 {message}\n\n🤖 {response['text'][:500]}")
                
        except Exception as e:
            self.root.after(0, lambda: self.add_message('error', str(e)))

    def execute_operation(self, op):
        # ... (Keep existing operation logic) ...
        op_type = op.get('type')
        path = op.get('path', '')
        content = op.get('content', '')
        full_path = os.path.join(self.workspace, path)
        
        try:
            if op_type == 'createFile':
                os.makedirs(os.path.dirname(full_path), exist_ok=True)
                with open(full_path, 'w') as f: f.write(content)
                return f'✅ 已创建: {path}'
            elif op_type == 'editFile':
                os.makedirs(os.path.dirname(full_path), exist_ok=True)
                with open(full_path, 'w') as f: f.write(content)
                return f'✅ 已更新: {path}'
            elif op_type == 'deleteFile':
                if os.path.exists(full_path):
                    os.remove(full_path)
                    return f'✅ 已删除: {path}'
                return f'⚠️ 文件不存在: {path}'
            elif op_type == 'runCommand':
                import subprocess
                res = subprocess.run(op.get('command'), shell=True, cwd=self.workspace, capture_output=True, text=True)
                return f'📟 命令输出:\n{res.stdout}{res.stderr}'
        except Exception as e:
            return f'❌ 失败: {e}'
        return '未知操作'

    def on_telegram_message(self, message):
        self.root.after(0, lambda: self.add_message('user', f'[TG] {message}'))
        self.process_message(message)

    def show_settings(self):
        # ... (Keep settings logic, same as before) ...
        win = tk.Toplevel(self.root)
        win.title("设置")
        win.geometry("400x250")
        
        tk.Label(win, text="Claude API Key:").pack()
        api_entry = tk.Entry(win, width=40)
        api_entry.pack()
        api_entry.insert(0, self.config.get('claude_api_key', ''))
        
        tk.Label(win, text="Telegram Token:").pack()
        tg_entry = tk.Entry(win, width=40)
        tg_entry.pack()
        tg_entry.insert(0, self.config.get('telegram_token', ''))
        
        tk.Label(win, text="Telegram Chat ID:").pack()
        cid_entry = tk.Entry(win, width=40)
        cid_entry.pack()
        cid_entry.insert(0, self.config.get('telegram_chat_id', ''))
        
        def save():
            self.config['claude_api_key'] = api_entry.get()
            self.config['telegram_token'] = tg_entry.get()
            self.config['telegram_chat_id'] = cid_entry.get()
            self.save_config()
            self.setup_services()
            win.destroy()
            
        tk.Button(win, text="保存", command=save).pack(pady=20)


if __name__ == '__main__':
    app = AI2Desktop()
    app.root.mainloop()
