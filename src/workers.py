import os
import requests
from PyQt5.QtCore import QThread, pyqtSignal
from google import genai

# 以 api_key 為 key 快取 Gemini client，不同 key 才新建，避免每次對話都重建連線
_genai_clients = {}


def _get_genai_client(api_key):
    client = _genai_clients.get(api_key)
    if client is None:
        client = genai.Client(api_key=api_key, http_options={"api_version": "v1beta"})
        _genai_clients[api_key] = client
    return client


class AIWorker(QThread):
    finished = pyqtSignal(str)

    def __init__(self, prompt):
        super().__init__()
        self.prompt = prompt

    def run(self):
        try:
            # 每次執行時才讀取 API key，.env 後載入也讀得到
            api_key = os.getenv("GEMINI_API_KEY")
            if not api_key:
                self.finished.emit("哎呀，你還沒在 .env 中填入 GEMINI_API_KEY 金鑰喔！")
                return

            client = _get_genai_client(api_key)
            system_instruction = "你是一個可愛的桌面小桌寵，講話語氣要溫柔、俏皮，每次回答請控制在 30 個字以內。"
            
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=self.prompt,
                config={
                    'system_instruction': system_instruction,
                }
            )
            reply = getattr(response, "text", None)
            if not reply:
                self.finished.emit("哎呀，AI 沒有回傳內容，再試一次看看？")
                return
            self.finished.emit(reply)
        except Exception as e:
            self.finished.emit(f"哎呀，連線失敗：{str(e)}")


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
