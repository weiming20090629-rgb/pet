#  桌面寵物專案 (Desktop Pet)

一個基於 Python PyQt5 開發的高自由度互動式桌面寵物專案。支援 AI 對話、打工賺錢、模擬股票交易、金幣商店餵食、好感度與飽食度養成，以及動態視窗安全防護機制。

---

##  核心特色

- **動態視覺動畫**：支援多幀走路、閒置、拖曳以及專屬打工狀態動畫，自動處理方向翻轉與滾輪縮放。
- **AI 智慧對話**：整合 Google Gemini API，雙擊即可開啟視窗進行自然語言互動。
- **打工與模擬股市**：提供多種打工型態，並內建支援即時報價（台股/美股）、5MA/20MA 均線與成交量 K 線圖的專業股票交易室。
- **養成與金幣商店**：具備好感度與隨時間消耗的飽食度系統，可至金幣商店購買珍珠奶茶、甜點或功能道具（如黑化免死金牌、投資幸運符）。
- **好感度與黑化制裁**：根據互動增減好感度；好感度歸零時觸發安全的視窗清理機制（持有免死金牌可自動抵銷）。
- **系統監控與語音**：內建 CPU/RAM 資源監控、即時天氣查詢、Discord 狀態連動與可調音量的語音朗讀 (gTTS + miniaudio)。
- **多套皮膚切換**：支援透過 `assets/skins/<皮膚名稱>/` 子資料夾動態載入整套動畫與造型，缺圖時自動回退至預設素材，並可在右鍵選單「更換皮膚」即時切換。

---

## 📂 專案檔案結構

```text
你的桌寵專案資料夾/
│
├── src/
│   ├── pet_window.py
│   ├── pet_animation.py
│   ├── pet_mouse_handler.py
│   ├── pet_menu.py
│   ├── pet_actions.py
│   ├── pet_shop.py
│   ├── pet_stock.py
│   ├── pet_monitors.py
│   ├── pet_voice.py
│   ├── punishment.py
│   ├── workers.py
│   ├── preset_replies.py
│   ├── styles.py
│   ├── path_utils.py
│   ├── startup_utils.py
│   ├── stockfish_engine.py
│   ├── chess_dialog.py
│   └── chess_style.py
│
├── assets/
├── main.py
├── .env
├── pet_save.json
├── .gitignore
├── .github/workflows/build-exe.yml
└── README.md
```

---

## 🛠️ Environment Setup

### 系統與 Python 版本
- **OS**: Windows 10 / 11
- **Python**: 3.9+ (建議 3.12+)

### 安裝依賴套件
在終端機執行以下指令安裝所有必要套件：
```bash
pip install -r requirements.txt
```

---

##  環境變數設定 (.env)

### PowerShell 快速建立指令：
```powershell
"GEMINI_API_KEY=你的Gemini金鑰" | Set-Content .env
"DISCORD_CLIENT_ID=你的Discord應用程式ID" | Add-Content .env
```

### `.env` 檔案內容格式：
```env
GEMINI_API_KEY=你的Gemini金鑰
DISCORD_CLIENT_ID=你的Discord應用程式ID
```

---

## 💬 不用 Gemini 金鑰也能聊天

Gemini 金鑰現在是選填的，聊天優先順序是：Gemini > Ollama 本地模型 > 預設回覆。

- 有填 `GEMINI_API_KEY`：照原本用 Gemini 回覆。
- 沒填金鑰、但有裝 Ollama：請先安裝 Ollama，執行 `ollama pull qwen2.5:3b`，並確認 Ollama 有在執行，桌寵就會改用本機模型回覆。
- 沒填金鑰、也沒開 Ollama：桌寵會用內建的預設回覆聊天，不用金鑰、不用連網也能聊天。

---

##  執行程式 (Run)

在專案目錄下執行：

```bash
python main.py
```

---
