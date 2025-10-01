from fastapi import FastAPI, Request
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
import time
import uvicorn
from pydantic import BaseModel

# Simple "model" function (replace with sentence-transformers or HF small model)
def simple_model(text: str):
    # pretend inference heavy work
    time.sleep(0.05)
    return {"length": len(text), "echo": text[::-1]}

app = FastAPI(title="ai-inference")

REQUEST_COUNT = Counter("http_requests_total", "Total HTTP requests", ["method", "endpoint", "status"])
REQUEST_LATENCY = Histogram("http_request_latency_seconds", "Latency of HTTP requests", ["endpoint"])

class InRequest(BaseModel):
    text: str

@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    latency = time.time() - start
    REQUEST_COUNT.labels(method=request.method, endpoint=request.url.path, status=response.status_code).inc()
    REQUEST_LATENCY.labels(endpoint=request.url.path).observe(latency)
    return response

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/predict")
def predict(req: InRequest):
    out = simple_model(req.text)
    return {"result": out}

@app.get("/metrics")
def metrics():
    data = generate_latest()
    return Response(content=data, media_type=CONTENT_TYPE_LATEST)

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8080)

