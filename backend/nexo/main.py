"""NEXO — servidor HTTP: API REST, MCP, llms.txt y el frontend compilado de Astro."""
from __future__ import annotations

import contextlib
import json
import os
import shutil
import uuid
from datetime import date, timedelta
from pathlib import Path

from fastapi import Body, FastAPI, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response

from . import chess, core, db
from .mcp_server import mcp

FRONT = Path(os.environ.get("NEXO_FRONT", Path(__file__).resolve().parents[2] / "frontend" / "dist"))
MAX_PDF = int(os.environ.get("NEXO_MAX_PDF_MB", "300")) * 1024 * 1024

mcp_app = mcp.streamable_http_app(streamable_http_path="/", stateless_http=True, json_response=True)


@contextlib.asynccontextmanager
async def lifespan(_app):
    db.init()
    chess.init()
    async with mcp.session_manager.run():
        yield


app = FastAPI(title="NEXO", lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")
app.include_router(chess.router)


@app.exception_handler(core.NotFound)
async def _nf(_r, e):
    return JSONResponse({"detail": str(e)}, status_code=404)


@app.exception_handler(core.Invalid)
async def _inv(_r, e):
    return JSONResponse({"detail": str(e)}, status_code=400)


@app.get("/api/health")
def health():
    return {"ok": True, "data": str(db.DATA_DIR)}


@app.get("/api/meta")
def meta():
    return {"statuses": db.STATUSES, "priorities": db.PRIORITIES, "kinds": db.WIKI_KINDS,
            "status_labels": core.STATUS_LABEL, "kind_labels": core.KIND_LABEL}


# ───────────── proyectos ─────────────

@app.get("/api/projects")
def projects(all: bool = False):
    with db.tx() as con:
        return core.list_projects(con, include_archived=all)


@app.post("/api/projects")
def project_create(data: dict = Body(...)):
    name = (data.get("name") or "").strip()
    if not name:
        raise HTTPException(400, "nombre requerido")
    with db.tx() as con:
        if con.execute("SELECT 1 FROM projects WHERE name = ? COLLATE NOCASE", (name,)).fetchone():
            raise HTTPException(409, "ya existe un proyecto con ese nombre")
        cur = con.execute("INSERT INTO projects(name, color, description, created_at) VALUES (?,?,?,?)",
                          (name, data.get("color") or "#a35cff", data.get("description") or "", db.now()))
        return db.row(con.execute("SELECT * FROM projects WHERE id = ?", (cur.lastrowid,)).fetchone())


@app.patch("/api/projects/{pid}")
def project_update(pid: int, data: dict = Body(...)):
    fields = {k: data[k] for k in ("name", "color", "description", "archived") if k in data}
    with db.tx() as con:
        if fields:
            con.execute(f"UPDATE projects SET {','.join(f'{k} = ?' for k in fields)} WHERE id = ?", [*fields.values(), pid])
        r = db.row(con.execute("SELECT * FROM projects WHERE id = ?", (pid,)).fetchone())
        if not r:
            raise HTTPException(404, "proyecto no encontrado")
        return r


@app.delete("/api/projects/{pid}")
def project_delete(pid: int):
    with db.tx() as con:
        con.execute("DELETE FROM projects WHERE id = ?", (pid,))
    return {"ok": True}


# ───────────── tareas ─────────────

@app.get("/api/tasks")
def tasks(archived: bool = False, status: str | None = None, project: str | None = None, q: str | None = None):
    with db.tx() as con:
        return core.list_tasks(con, archived, status, project, q)


@app.post("/api/tasks")
def task_create(data: dict = Body(...)):
    with db.tx() as con:
        return core.create_task(con, data)


@app.get("/api/tasks/{tid}")
def task_get(tid: int):
    with db.tx() as con:
        return core.get_task(con, tid)


@app.patch("/api/tasks/{tid}")
def task_update(tid: int, data: dict = Body(...)):
    with db.tx() as con:
        return core.update_task(con, tid, data)


@app.delete("/api/tasks/{tid}")
def task_delete(tid: int):
    with db.tx() as con:
        con.execute("DELETE FROM tasks WHERE id = ?", (tid,))
    return {"ok": True}


@app.post("/api/tasks/{tid}/log")
def task_log_add(tid: int, data: dict = Body(...)):
    text = (data.get("text") or "").strip()
    if not text:
        raise HTTPException(400, "texto requerido")
    with db.tx() as con:
        return core.add_task_log(con, tid, text, data.get("kind") or "nota")


@app.delete("/api/tasks/log/{lid}")
def task_log_delete(lid: int):
    with db.tx() as con:
        con.execute("DELETE FROM task_log WHERE id = ?", (lid,))
    return {"ok": True}


@app.post("/api/tasks/archive-done")
def tasks_archive_done(days: int = 0):
    with db.tx() as con:
        cur = con.execute("UPDATE tasks SET archived = 1, updated_at = ? WHERE status = 'done' AND archived = 0 AND "
                          "(done_at IS NULL OR done_at <= ?)", (db.now(), (date.today() - timedelta(days=days)).isoformat() + "T23:59:59"))
        return {"archived": cur.rowcount}


@app.get("/api/tags")
def tags_list():
    with db.tx() as con:
        return core.list_tags(con)


@app.post("/api/tags/rename")
def tags_rename(data: dict = Body(...)):
    with db.tx() as con:
        return {"tasks": core.rename_tag(con, data.get("from", ""), data.get("to", ""))}


@app.post("/api/tags/delete")
def tags_delete(data: dict = Body(...)):
    with db.tx() as con:
        return {"tasks": core.delete_tag(con, data.get("name", ""))}


# ───────────── wiki ─────────────

@app.get("/api/wiki")
def wiki_list(project: str | None = None, kind: str | None = None, tag: str | None = None):
    with db.tx() as con:
        return core.list_pages(con, project, kind, tag)


@app.post("/api/wiki")
def wiki_create(data: dict = Body(...)):
    with db.tx() as con:
        return core.save_page(con, data)


@app.get("/api/wiki/revisions/{rid}")
def wiki_revision(rid: int):
    with db.tx() as con:
        r = db.row(con.execute("SELECT * FROM wiki_revisions WHERE id = ?", (rid,)).fetchone())
    if not r:
        raise HTTPException(404, "revisión no encontrada")
    return r


@app.get("/api/wiki/{slug}")
def wiki_get(slug: str):
    with db.tx() as con:
        return core.get_page(con, slug)


@app.get("/api/wiki/{slug}/raw", response_class=PlainTextResponse)
def wiki_raw(slug: str):
    with db.tx() as con:
        return PlainTextResponse(core.page_markdown(core.get_page(con, slug)), media_type="text/markdown; charset=utf-8")


@app.put("/api/wiki/{slug}")
def wiki_update(slug: str, data: dict = Body(...)):
    with db.tx() as con:
        return core.save_page(con, data, slug)


@app.delete("/api/wiki/{slug}")
def wiki_delete(slug: str):
    with db.tx() as con:
        r = con.execute("SELECT id FROM wiki_pages WHERE slug = ?", (slug,)).fetchone()
        if r:
            con.execute("DELETE FROM wiki_fts WHERE rowid = ?", (r["id"],))
            con.execute("DELETE FROM wiki_pages WHERE id = ?", (r["id"],))
    return {"ok": True}


@app.get("/api/wiki/{slug}/revisions")
def wiki_revisions(slug: str):
    with db.tx() as con:
        return db.rows(con.execute(
            "SELECT r.id, r.title, r.ts, length(r.content) AS size FROM wiki_revisions r JOIN wiki_pages w ON w.id = r.page_id "
            "WHERE w.slug = ? ORDER BY r.id DESC", (slug,)))


@app.get("/api/search")
def search(q: str = Query("")):
    with db.tx() as con:
        return core.search(con, q)


@app.get("/api/export.md", response_class=PlainTextResponse)
def export_md(project: str | None = None):
    with db.tx() as con:
        return PlainTextResponse(core.export_markdown(con, project), media_type="text/markdown; charset=utf-8")


@app.get("/llms.txt", response_class=PlainTextResponse)
def llms_txt(request: Request):
    base = str(request.base_url).rstrip("/")
    with db.tx() as con:
        pages = core.list_pages(con)
        projects = core.list_projects(con)
    lines = ["# NEXO", "", "> Centro de conocimiento personal: guías, restricciones, procedimientos y decisiones de proyectos.", "",
             f"Todo en un solo archivo: {base}/api/export.md", f"Servidor MCP (streamable HTTP): {base}/mcp/", ""]
    by_proj: dict[str, list] = {}
    for p in pages:
        by_proj.setdefault(p["project"] or "General", []).append(p)
    desc = {p["name"]: p["description"] for p in projects}
    for proj, ps in sorted(by_proj.items()):
        lines.append(f"## {proj}")
        if desc.get(proj):
            lines.append(f"{desc[proj]}")
        lines.append("")
        for p in ps:
            extra = f": {p['summary']}" if p["summary"] else ""
            lines.append(f"- [{p['title']}]({base}/api/wiki/{p['slug']}/raw) ({core.KIND_LABEL.get(p['kind'], p['kind'])}){extra}")
        lines.append("")
    return PlainTextResponse("\n".join(lines), media_type="text/plain; charset=utf-8")


# ───────────── libros ─────────────

def _book(con, bid: int) -> dict:
    b = db.row(con.execute("SELECT * FROM books WHERE id = ?", (bid,)).fetchone())
    if not b:
        raise HTTPException(404, "libro no encontrado")
    return b


@app.get("/api/books")
def books():
    with db.tx() as con:
        return db.rows(con.execute(
            "SELECT * FROM books ORDER BY CASE status WHEN 'leyendo' THEN 0 WHEN 'pendiente' THEN 1 ELSE 2 END, "
            "COALESCE(last_read_at, added_at) DESC"))


@app.post("/api/books")
async def book_upload(file: UploadFile = File(...), title: str = Form(""), author: str = Form("")):
    name = file.filename or "libro.pdf"
    if not name.lower().endswith(".pdf") and file.content_type != "application/pdf":
        raise HTTPException(400, "solo se aceptan archivos PDF")
    stored = f"{uuid.uuid4().hex}.pdf"
    dest = db.BOOKS_DIR / stored
    size = 0
    with dest.open("wb") as fh:
        head = await file.read(5)
        if head != b"%PDF-":
            fh.close(); dest.unlink(missing_ok=True)
            raise HTTPException(400, "el archivo no parece un PDF")
        fh.write(head); size += len(head)
        while chunk := await file.read(1 << 20):
            size += len(chunk)
            if size > MAX_PDF:
                fh.close(); dest.unlink(missing_ok=True)
                raise HTTPException(413, "PDF demasiado grande")
            fh.write(chunk)
    title = title.strip() or Path(name).stem.replace("_", " ").replace("-", " ").strip()
    with db.tx() as con:
        cur = con.execute("INSERT INTO books(title, author, filename, size, added_at) VALUES (?,?,?,?,?)",
                          (title, author.strip(), stored, size, db.now()))
        return _book(con, cur.lastrowid)


@app.get("/api/books/{bid}")
def book_get(bid: int):
    with db.tx() as con:
        b = _book(con, bid)
        b["marks"] = db.rows(con.execute("SELECT * FROM book_marks WHERE book_id = ? ORDER BY page", (bid,)))
        return b


@app.patch("/api/books/{bid}")
def book_update(bid: int, data: dict = Body(...)):
    fields = {k: data[k] for k in ("title", "author", "status", "tags", "pages", "zoom") if k in data}
    if "tags" in fields:
        fields["tags"] = json.dumps(fields["tags"] or [], ensure_ascii=False)
    if fields.get("status") == "terminado":
        fields["finished_at"] = db.now()
    with db.tx() as con:
        _book(con, bid)
        if fields:
            con.execute(f"UPDATE books SET {','.join(f'{k} = ?' for k in fields)} WHERE id = ?", [*fields.values(), bid])
        return _book(con, bid)


@app.put("/api/books/{bid}/progress")
def book_progress(bid: int, data: dict = Body(...)):
    page = max(1, int(data.get("page") or 1))
    with db.tx() as con:
        b = _book(con, bid)
        pages = int(data.get("pages") or b["pages"] or 0)
        page = min(page, pages) if pages else page
        fields = {"current_page": page, "pages": pages, "last_read_at": db.now()}
        if "zoom" in data:
            fields["zoom"] = float(data["zoom"])
        if b["status"] == "pendiente":
            fields["status"] = "leyendo"
        if pages and page >= pages and b["status"] != "terminado":
            fields["status"], fields["finished_at"] = "terminado", db.now()
        con.execute(f"UPDATE books SET {','.join(f'{k} = ?' for k in fields)} WHERE id = ?", [*fields.values(), bid])
        delta = page - b["current_page"]
        if delta > 0:
            con.execute("INSERT INTO reading_log(day, book_id, pages) VALUES (?,?,?) "
                        "ON CONFLICT(day, book_id) DO UPDATE SET pages = pages + excluded.pages", (db.today(), bid, delta))
        return _book(con, bid)


@app.delete("/api/books/{bid}")
def book_delete(bid: int):
    with db.tx() as con:
        b = _book(con, bid)
        con.execute("DELETE FROM books WHERE id = ?", (bid,))
    (db.BOOKS_DIR / b["filename"]).unlink(missing_ok=True)
    (db.COVERS_DIR / f"{bid}.png").unlink(missing_ok=True)
    return {"ok": True}


@app.get("/api/books/{bid}/file")
def book_file(bid: int):
    with db.tx() as con:
        b = _book(con, bid)
    path = db.BOOKS_DIR / b["filename"]
    if not path.exists():
        raise HTTPException(404, "archivo no encontrado en disco")
    return FileResponse(path, media_type="application/pdf", filename=f"{b['title']}.pdf", content_disposition_type="inline")


@app.post("/api/books/{bid}/cover")
async def book_cover_set(bid: int, request: Request):
    body = await request.body()
    if not body.startswith(b"\x89PNG") or len(body) > 3 * 1024 * 1024:
        raise HTTPException(400, "portada inválida")
    with db.tx() as con:
        _book(con, bid)
        (db.COVERS_DIR / f"{bid}.png").write_bytes(body)
        con.execute("UPDATE books SET has_cover = 1 WHERE id = ?", (bid,))
    return {"ok": True}


@app.get("/api/books/{bid}/cover")
def book_cover(bid: int):
    path = db.COVERS_DIR / f"{bid}.png"
    if not path.exists():
        raise HTTPException(404, "sin portada")
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "max-age=86400"})


@app.post("/api/books/{bid}/marks")
def mark_add(bid: int, data: dict = Body(...)):
    with db.tx() as con:
        _book(con, bid)
        cur = con.execute("INSERT INTO book_marks(book_id, page, note, ts) VALUES (?,?,?,?)",
                          (bid, int(data.get("page") or 1), (data.get("note") or "").strip(), db.now()))
        return db.row(con.execute("SELECT * FROM book_marks WHERE id = ?", (cur.lastrowid,)).fetchone())


@app.delete("/api/books/marks/{mid}")
def mark_delete(mid: int):
    with db.tx() as con:
        con.execute("DELETE FROM book_marks WHERE id = ?", (mid,))
    return {"ok": True}


# ───────────── panel ─────────────

@app.get("/api/dashboard")
def dashboard():
    today = db.today()
    week = (date.today() + timedelta(days=7)).isoformat()
    with db.tx() as con:
        counts = {r["status"]: r["n"] for r in con.execute(
            "SELECT status, COUNT(*) AS n FROM tasks WHERE archived = 0 GROUP BY status")}
        sel = core.TASK_SELECT + " WHERE t.archived = 0 AND t.status != 'done' "
        overdue = db.rows(con.execute(sel + "AND t.due_date < ? ORDER BY t.due_date", (today,)))
        upcoming = db.rows(con.execute(sel + "AND t.due_date >= ? AND t.due_date <= ? ORDER BY t.due_date", (today, week)))
        doing = db.rows(con.execute(sel + "AND t.status IN ('doing','blocked') ORDER BY t.status, t.position"))
        done_week = con.execute("SELECT COUNT(*) FROM tasks WHERE done_at >= ?",
                                ((date.today() - timedelta(days=7)).isoformat(),)).fetchone()[0]
        reading = db.rows(con.execute("SELECT * FROM books WHERE status = 'leyendo' ORDER BY last_read_at DESC LIMIT 4"))
        pinned = db.rows(con.execute(core.PAGE_LIST + " WHERE w.pinned = 1 ORDER BY w.title LIMIT 12"))
        recent = db.rows(con.execute(core.PAGE_LIST + " ORDER BY w.updated_at DESC LIMIT 8"))
        start = (date.today() - timedelta(days=13)).isoformat()
        pages_by_day = {r["day"]: r["n"] for r in con.execute(
            "SELECT day, SUM(pages) AS n FROM reading_log WHERE day >= ? GROUP BY day", (start,))}
        done_by_day = {r["d"]: r["n"] for r in con.execute(
            "SELECT substr(done_at, 1, 10) AS d, COUNT(*) AS n FROM tasks WHERE done_at >= ? GROUP BY d", (start,))}
        days = [(date.today() - timedelta(days=i)).isoformat() for i in range(13, -1, -1)]
        projects = core.list_projects(con)
        chess_summary = chess.summary(con)
    return {"chess": chess_summary, "counts": counts, "overdue": overdue, "upcoming": upcoming, "doing": doing, "done_week": done_week,
            "reading": reading, "pinned": pinned, "recent": recent, "projects": projects,
            "activity": [{"day": d, "pages": pages_by_day.get(d, 0), "done": done_by_day.get(d, 0)} for d in days]}


# ───────────── MCP y frontend ─────────────

@app.api_route("/mcp", methods=["GET", "POST", "DELETE"], include_in_schema=False)
async def mcp_noslash(request: Request):
    # Reenvía /mcp a /mcp/ sin redirección (algunos clientes no siguen 307 en POST).
    scope = dict(request.scope, path="/", raw_path=b"/", root_path=request.scope.get("root_path", "") + "/mcp")
    send_buf: list = []

    async def send(msg):
        send_buf.append(msg)

    await mcp_app(scope, request.receive, send)
    start = next(m for m in send_buf if m["type"] == "http.response.start")
    body = b"".join(m.get("body", b"") for m in send_buf if m["type"] == "http.response.body")
    headers = {k.decode(): v.decode() for k, v in start.get("headers", []) if k.lower() != b"content-length"}
    return Response(body, status_code=start["status"], headers=headers)


app.mount("/mcp", mcp_app)


@app.get("/{path:path}", include_in_schema=False)
def front(path: str):
    if path.startswith("api/"):
        raise HTTPException(404)
    if not FRONT.exists():
        return PlainTextResponse("Frontend no compilado: ejecuta `npm run build` en frontend/", status_code=503)
    target = (FRONT / path).resolve()
    if FRONT.resolve() not in target.parents and target != FRONT.resolve():
        raise HTTPException(404)
    for cand in (target, target / "index.html", target.with_suffix(".html")):
        if cand.is_file():
            cache = "public, max-age=31536000, immutable" if "/_astro/" in f"/{path}" else "no-cache"
            return FileResponse(cand, headers={"Cache-Control": cache})
    return FileResponse(FRONT / "404.html", status_code=404) if (FRONT / "404.html").exists() else PlainTextResponse("404", 404)
