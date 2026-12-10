import json
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from .engine import Engine
from .validation import Invalid

engine = Engine()


@asynccontextmanager
async def lifespan(app):
    yield
    await engine.close()


app = FastAPI(title="NightWatch", lifespan=lifespan)


def reject_constant(value):
    raise ValueError("non-JSON numeric constant")


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/decide")
async def decide(request: Request):
    try:
        try:
            e = json.loads(await request.body(), parse_constant=reject_constant)
        except (ValueError, UnicodeError):
            raise Invalid("MALFORMED_JSON")
        status, body = await engine.decide(e)
        return JSONResponse(body, status_code=status)
    except Invalid as ex:
        return JSONResponse({"error": ex.code}, status_code=ex.status)
