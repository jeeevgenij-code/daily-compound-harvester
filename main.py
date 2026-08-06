from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
import ccxt

app = FastAPI(title="Daily Compound Harvester API", version="1.0.0")

class ExchangeConfig(BaseModel):
    exchange_name: str
    api_key: str
    api_secret: str

@app.get("/")
def read_root():
    return {"status": "online", "project": "Daily Compound Harvester"}

@app.post("/api/user/connect-exchange")
def connect_exchange(config: ExchangeConfig):
    try:
        exchange_class = getattr(ccxt, config.exchange_name.lower())
        exchange = exchange_class({
            'apiKey': config.api_key,
            'secret': config.api_secret,
            'enableRateLimit': True
        })
        exchange.load_markets()
        return {"status": "success", "message": f"Успешное подключение к {config.exchange_name}"}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Ошибка API: {str(e)}")
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/app")
def serve_frontend():
    return FileResponse("static/index.html")
