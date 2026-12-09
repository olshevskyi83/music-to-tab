import asyncio
import secrets
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import MAX_UPLOAD_BYTES
from .fingering import FingeringError, assign_positions
from .importer import ImportErrorUser, extract_events, list_parts, parse_score, reject_unsafe_xml

ROOT = Path(__file__).parent
app = FastAPI(title="music-to-tab", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
uploads: dict[str, bytes] = {}


class ConvertRequest(BaseModel):
    upload_id: str
    part_index: int = Field(ge=0)
    max_fret: int = Field(ge=1, le=24)
    transpose: int = Field(default=0)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/", response_class=HTMLResponse)
def index():
    return FileResponse(ROOT / "static" / "index.html")


@app.post("/api/upload")
async def upload(file: UploadFile = File(...)):
    name = file.filename or ""
    suffix = Path(name).suffix.lower()
    if suffix == ".mxl":
        raise HTTPException(415, "Стиснений .mxl поки не підтримується. Завантажте незжатий .musicxml або .xml.")
    if suffix not in {".xml", ".musicxml"}:
        raise HTTPException(415, "Підтримуються лише файли .musicxml та .xml.")
    data = await file.read(MAX_UPLOAD_BYTES + 1)
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Файл перевищує ліміт 10 MiB.")
    try:
        reject_unsafe_xml(data)
        score = await asyncio.to_thread(parse_score, data)
        parts = await asyncio.to_thread(list_parts, score)
    except ImportErrorUser as exc:
        raise HTTPException(400, str(exc)) from exc
    upload_id = secrets.token_urlsafe(24)
    uploads[upload_id] = data
    return {"upload_id": upload_id, "parts": [{"index": p.index, "name": p.name} for p in parts]}


@app.post("/api/convert")
async def convert(request: ConvertRequest):
    if request.transpose not in (-12, 0, 12):
        raise HTTPException(422, "Транспозиція може бути лише −12, 0 або +12 півтонів.")
    data = uploads.get(request.upload_id)
    if data is None:
        raise HTTPException(404, "Завантаження не знайдено; завантажте файл ще раз.")
    try:
        score = await asyncio.to_thread(parse_score, data)
        events, interpretation = await asyncio.to_thread(extract_events, score, request.part_index, request.transpose)
        tab_events = await asyncio.to_thread(assign_positions, events, request.max_fret)
    except (ImportErrorUser, FingeringError) as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"events": [event.json() for event in tab_events], "pitch_interpretation": interpretation,
            "max_fret": request.max_fret, "transpose": request.transpose,
            "notice": "Повторні секції не розгортаються. Це простий SVG-запис табулатури, а не повна нотна гравіровка."}
