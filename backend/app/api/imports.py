"""Adding data from the UI or another system. This is the only part of the API that writes."""
import hmac
import logging
import os

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from fastapi.concurrency import run_in_threadpool

from app.agents.workflow import forget_records
from app.services import dataset
from app.services.dataset import TABLES
from app.services.importing import ImportProblem, parse, revision, run_import

log = logging.getLogger(__name__)
router = APIRouter()

MAX_BYTES = 10 * 1024 * 1024
KINDS = {
    "application/json": "json",
    "application/x-ndjson": "json",
    "text/csv": "csv",
    "text/tab-separated-values": "csv",
}


def require_key(x_import_key: str | None = Header(default=None)) -> None:
    expected = os.getenv("IMPORT_API_KEY", "")
    if expected and not hmac.compare_digest((x_import_key or "").encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="The import key is missing or wrong.")


@router.get("/import/tables")
def list_tables():
    """What can be imported, with its columns, for the form and the CSV templates."""
    return {
        "key_required": bool(os.getenv("IMPORT_API_KEY")),
        "tables": [
            {"name": name, "title": t.title, "required": [*t.key, *t.required], "columns": list(dataset.columns(name))}
            for name, t in TABLES.items()
        ],
    }


@router.get("/revision")
def get_revision():
    return {"revision": revision()}


@router.post("/import", dependencies=[Depends(require_key)])
async def import_records(request: Request, table: str | None = None, dry_run: bool = False):
    """
    The body is the file itself. With `dry_run` it is only checked. The content type must be one of KINDS:
    browsers ask permission before sending those across sites, so another website cannot post here unnoticed.
    """
    kind = KINDS.get(request.headers.get("content-type", "").split(";")[0].strip().lower())
    if kind is None:
        raise HTTPException(status_code=415, detail=f"Set Content-Type to one of: {', '.join(KINDS)}.")
    if table is not None and table not in TABLES:
        raise HTTPException(status_code=422, detail=f"Unknown table. Use one of: {', '.join(TABLES)}.")

    body = bytearray()
    async for chunk in request.stream():
        body += chunk
        if len(body) > MAX_BYTES:
            raise HTTPException(status_code=413, detail="The file is larger than 10 MB. Split it into parts.")
    try:
        result = await run_in_threadpool(lambda: run_import(parse(bytes(body), kind), table, dry_run))
    except ImportProblem as exc:
        raise HTTPException(status_code=422, detail={"message": str(exc), "problems": exc.problems})
    except Exception:
        log.exception("Import failed")
        raise HTTPException(status_code=500, detail="The import failed and nothing was added. See the backend log.")
    if result["imported"]:
        forget_records()
    return result
