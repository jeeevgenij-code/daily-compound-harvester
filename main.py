
import os
from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

app = FastAPI(title="Daily Compound Harvester CMS", version="2.0.0")

# Подключаем папку со статикой, если она есть
if os.path.exists("frontend"):
    app.mount("/static", StaticFiles(directory="frontend"), name="static")

@app.get("/", response_class=HTMLResponse)
def read_root():
    index_path = os.path.join("frontend", "index.html")
    if os.path.exists(index_path):
        with open(index_path, "r", encoding="utf-8") as f:
            return f.read()
    return {"message": "Welcome to Daily Compound Harvester CMS"}

@app.get("/api/status")
def system_status():
    return {
        "status": "online",
        "project": "Daily Compound Harvester",
        "database": "connected"
    }

@app.get("/api/ai/analyze/{symbol}")
def analyze_symbol(symbol: str):
    return {
        "symbol": symbol.upper(),
        "trend": "bullish",
        "confidence": 0.88,
        "recommended_compound_pct": 35.5,
        "status": "active"
    }
