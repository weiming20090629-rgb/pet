import os
import requests
from PyQt5.QtCore import QThread, pyqtSignal
from google import genai

from .preset_replies import get_preset_reply

# 以 api_key 為 key 快取 Gemini client，不同 key 才新建，避免每次對話都重建連線
_genai_clients = {}


def _get_genai_client(api_key):
    client = _genai_clients.get(api_key)
    if client is None:
        client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
        _genai_clients[api_key] = client
    return client

def _get_ollama_reply(prompt, system_instruction):
    """用本機 Ollama 回覆；連不上、逾時、非 200 或內容為空都回傳 None，改走預設回覆。"""
    try:
        url = os.getenv("OLLAMA_URL", "http://localhost:11434/api/chat")
        model = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
        response = requests.post(
            url,
            json={
                "model": model,
                "messages": [
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": prompt},
                ],
                "stream": False,
            },
            timeout=30,
        )
        if response.status_code != 200:
            print(f"Ollama 回傳狀態碼: {response.status_code}")
            return None
        content = response.json().get("message", {}).get("content", "")
        reply = (content or "").strip()
        if not reply:
            return None
        if len(reply) > 30:
            reply = reply[:30]
        return reply
    except Exception as e:
        print(f"Ollama 連線錯誤: {e}")
        return None


class AIWorker(QThread):
    finished = pyqtSignal(str)

    def __init__(self, prompt):
        super().__init__()
        self.prompt = prompt

    def run(self):
        system_instruction = "你是一個可愛的桌面小桌寵，講話語氣要溫柔、俏皮，每次回答請控制在 30 個字以內。"
        # 聊天優先順序：Gemini > Ollama 本地模型 > 預設回覆
        # 1) 有 Gemini 金鑰就用 Gemini（沿用 PR #3 的 client 快取）
        try:
            # 每次執行時才讀取 API key，.env 後載入也讀得到
            api_key = os.getenv("GEMINI_API_KEY")
            if api_key:
                client = _get_genai_client(api_key)
                response = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=self.prompt,
                    config={
                        'system_instruction': system_instruction,
                    }
                )
                reply = getattr(response, "text", None)
                if reply:
                    self.finished.emit(reply)
                    return
        except Exception as e:
            print(f"Gemini 連線錯誤: {e}")
        # 2) 沒金鑰或 Gemini 失敗，改用本機 Ollama（沒開或連不上就回傳 None）
        reply = _get_ollama_reply(self.prompt, system_instruction)
        if reply:
            self.finished.emit(reply)
            return
        # 3) 都沒有就用內建預設回覆，不用金鑰、不用連網也能聊天
        try:
            self.finished.emit(get_preset_reply(self.prompt))
        except Exception:
            self.finished.emit("哎呀，我現在有點累，晚點再陪你聊天喔！")


class WeatherWorker(QThread):
    finished = pyqtSignal(str)

    def run(self):
        headers = {"User-Agent": "curl/7.68.0"}
        # 失敗時重試一次（最多兩次請求），兩次都失敗才回傳空字串
        for _attempt in range(2):
            try:
                response = requests.get("https://wttr.in/?format=%C+%t", headers=headers, timeout=8)
            
                if response.status_code == 200:
                    text = response.text.strip()
                    if "<html" in text.lower() or "<div" in text.lower():
                        self.finished.emit("")
                    else:
                        self.finished.emit(text)
                    return
            except Exception as e:
                print(f"天氣連線錯誤: {e}")
                continue
        self.finished.emit("")
