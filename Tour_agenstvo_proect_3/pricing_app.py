from fastapi import FastAPI

app = FastAPI()

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/quote")
def quote(places: int = 1, base_price: float = 100.0):
    return {"service_fee": round(places * base_price * 0.1, 2)}