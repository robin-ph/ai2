"""
Telegram Sync - 双向 Telegram 同步
"""

import json
import threading
import time
import urllib.request
import urllib.error
from typing import Callable, Optional


class TelegramSync:
    """Telegram 双向同步服务"""
    
    def __init__(self, token: str, chat_id: str, on_message: Callable[[str, str], None]):
        self.token = token
        self.chat_id = chat_id
        self.on_message = on_message
        self.last_update_id = 0
        self.running = False
        self.thread: Optional[threading.Thread] = None
        
    def start(self):
        """开始轮询"""
        if self.running:
            return
            
        self.running = True
        self.thread = threading.Thread(target=self._poll_loop, daemon=True)
        self.thread.start()
        
        # 发送上线通知 (Moved to HeadlessAgent to allow custom welcome message)
        # self.send("🟢 AI² 桌面客户端已上线")
        
    def stop(self):
        """停止轮询"""
        self.running = False
        self.send("🔴 AI² 桌面客户端已离线")
        
    def send(self, text: str):
        """发送消息到 Telegram"""
        if not self.token or not self.chat_id:
            return
            
        try:
            # 限制消息长度
            if len(text) > 4000:
                text = text[:4000] + "..."
                
            data = json.dumps({
                'chat_id': self.chat_id,
                'text': text,
                'parse_mode': 'Markdown'
            }).encode('utf-8')
            
            req = urllib.request.Request(
                f'https://api.telegram.org/bot{self.token}/sendMessage',
                data=data,
                headers={'Content-Type': 'application/json'}
            )
            
            try:
                urllib.request.urlopen(req, timeout=10)
            except urllib.error.HTTPError as e:
                # If Markdown parsing fails (400), retry without parse_mode
                if e.code == 400:
                    print("⚠️ Telegram Markdown failed, retrying as plain text...")
                    data_plain = json.dumps({
                        'chat_id': self.chat_id,
                        'text': text
                        # No parse_mode
                    }).encode('utf-8')
                    
                    req_plain = urllib.request.Request(
                        f'https://api.telegram.org/bot{self.token}/sendMessage',
                        data=data_plain,
                        headers={'Content-Type': 'application/json'}
                    )
                    urllib.request.urlopen(req_plain, timeout=10)
                else:
                    raise e
        except Exception as e:
            print(f"Telegram send error: {e}")
    
    def send_typing(self):
        """发送正在输入状态"""
        if not self.token or not self.chat_id:
            return
            
        try:
            data = json.dumps({
                'chat_id': self.chat_id,
                'action': 'typing'
            }).encode('utf-8')
            
            req = urllib.request.Request(
                f'https://api.telegram.org/bot{self.token}/sendChatAction',
                data=data,
                headers={'Content-Type': 'application/json'}
            )
            urllib.request.urlopen(req, timeout=5)
        except Exception:
            pass  # Ignore errors for typing status

    def _poll_loop(self):
        """轮询循环"""
        while self.running:
            try:
                self._get_updates()
            except Exception as e:
                print(f"Telegram poll error: {e}")
            time.sleep(2)
    
    def _get_updates(self):
        """获取新消息"""
        try:
            url = f'https://api.telegram.org/bot{self.token}/getUpdates?offset={self.last_update_id + 1}&timeout=1'
            
            req = urllib.request.Request(url)
            with urllib.request.urlopen(req, timeout=10) as response:
                result = json.loads(response.read().decode('utf-8'))
                
            if not result.get('ok'):
                return
                
            for update in result.get('result', []):
                update_id = update.get('update_id', 0)
                if update_id > self.last_update_id:
                    self.last_update_id = update_id
                    
                    message = update.get('message', {})
                    text = message.get('text', '')
                    chat_id = str(message.get('chat', {}).get('id', ''))
                    
                    # 只处理指定聊天的消息 (或者如果未配置chat_id，允许第一次绑定)
                    if text:
                        if not self.chat_id or str(chat_id) == str(self.chat_id):
                            # Pass chat_id to callback
                            try:
                                self.on_message(text, str(chat_id))
                            except TypeError:
                                # Fallback for old signature
                                self.on_message(text)
                        
        except urllib.error.URLError:
            pass  # 网络错误，忽略
        except Exception as e:
            print(f"Telegram update error: {e}")
