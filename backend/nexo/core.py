"""Lógica de negocio compartida por la API web y el servidor MCP."""
from __future__ import annotations

import json
import re

from . import db

WIKILINK = re.compile(r"\[\[([^\]|]+)(?:\|([^\]]+))?\]\]")


PALETTE = ['#a35cff', '#3ee8c4', '#8dff3a', '#ffb000', '#ff4f6d', '#7cc4ff', '#ff7ae0', '#f5f06e']


class NotFound(Exception):
    pass


class Invalid(Exception):
    pass


# ───────────── proyectos ─────────────

def list_projects(con, include_archived: bool = False) -> list[dict]:
    q = """SELECT p.*,
        (SELECT COUNT(*) FROM tasks t WHERE t.project_id = p.id AND t.archived = 0 AND t.status != 'done') AS open_tasks,
        (SELECT COUNT(*) FROM wiki_pages w WHERE w.project_id = p.id) AS pages
      FROM projects p"""
    if not include_archived:
        q += " WHERE p.archived = 0"
    return db.rows(con.execute(q + " ORDER BY p.name COLLATE NOCASE"))


def project_id_by_name(con, name: str | None, create: bool = False) -> int | None:
    if not name:
        return None
    r = con.execute("SELECT id FROM projects WHERE name = ? COLLATE NOCASE", (name.strip(),)).fetchone()
    if r:
        return r["id"]
    if not create:
        raise Invalid(f"proyecto desconocido: {name}")
    n = con.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
    cur = con.execute("INSERT INTO projects(name, color, created_at) VALUES (?, ?, ?)",
                      (name.strip(), PALETTE[n % len(PALETTE)], db.now()))
    return cur.lastrowid


# ───────────── tareas ─────────────

TASK_SELECT = """SELECT t.*, p.name AS project, p.color AS project_color,
  (SELECT COUNT(*) FROM task_log l WHERE l.task_id = t.id) AS log_count
  FROM tasks t LEFT JOIN projects p ON p.id = t.project_id"""


def list_tasks(con, archived: bool = False, status: str | None = None, project: str | None = None,
               q: str | None = None) -> list[dict]:
    where, args = ["t.archived = ?"], [1 if archived else 0]
    if status:
        where.append("t.status = ?"); args.append(status)
    if project:
        where.append("p.name = ? COLLATE NOCASE"); args.append(project)
    if q:
        where.append("(t.title LIKE ? OR t.description LIKE ? OR t.tags LIKE ?)"); args += [f"%{q}%"] * 3
    sql = f"{TASK_SELECT} WHERE {' AND '.join(where)} ORDER BY t.status, t.position, t.id"
    return db.rows(con.execute(sql, args))


def get_task(con, task_id: int) -> dict:
    t = db.row(con.execute(f"{TASK_SELECT} WHERE t.id = ?", (task_id,)).fetchone())
    if not t:
        raise NotFound("tarea no encontrada")
    t["log"] = db.rows(con.execute("SELECT * FROM task_log WHERE task_id = ? ORDER BY ts DESC, id DESC", (task_id,)))
    t["wiki_links"] = resolve_links(con, t["description"])
    return t


def _next_position(con, status: str) -> float:
    r = con.execute("SELECT MAX(position) AS m FROM tasks WHERE status = ? AND archived = 0", (status,)).fetchone()
    return (r["m"] or 0) + 1024


def _status_stamps(old: str | None, new: str) -> dict:
    s = {}
    if new == "doing" and old != "doing":
        s["started_at"] = db.now()
    if new == "done" and old != "done":
        s["done_at"] = db.now()
    if new != "done" and old == "done":
        s["done_at"] = None
    return s


TASK_FIELDS = {"title", "description", "status", "priority", "project_id", "due_date", "tags", "checklist", "position", "archived"}


def _validate_task(data: dict) -> None:
    if "status" in data and data["status"] not in db.STATUSES:
        raise Invalid(f"estado inválido; usa uno de {db.STATUSES}")
    if "priority" in data and data["priority"] not in db.PRIORITIES:
        raise Invalid(f"prioridad inválida; usa una de {db.PRIORITIES}")
    if "title" in data and not str(data["title"]).strip():
        raise Invalid("el título no puede estar vacío")


def create_task(con, data: dict) -> dict:
    data = {k: v for k, v in data.items() if k in TASK_FIELDS or k == "project"}
    if "project" in data:
        data["project_id"] = project_id_by_name(con, data.pop("project"), create=True)
    data.setdefault("status", "todo")
    data.setdefault("priority", "media")
    _validate_task(data)
    ts = db.now()
    data.setdefault("position", _next_position(con, data["status"]))
    data.update(_status_stamps(None, data["status"]), created_at=ts, updated_at=ts)
    for k in ("tags", "checklist"):
        data[k] = json.dumps(data.get(k) or [], ensure_ascii=False)
    cols = ",".join(data)
    cur = con.execute(f"INSERT INTO tasks({cols}) VALUES ({','.join('?' * len(data))})", list(data.values()))
    con.execute("INSERT INTO task_log(task_id, ts, kind, text) VALUES (?,?,?,?)", (cur.lastrowid, ts, "sistema", "Tarea creada"))
    return get_task(con, cur.lastrowid)


STATUS_LABEL = {"backlog": "Backlog", "todo": "Por hacer", "doing": "En curso", "blocked": "Bloqueada", "done": "Hecha"}


def update_task(con, task_id: int, data: dict) -> dict:
    old = con.execute("SELECT * FROM tasks WHERE id = ?", (task_id,)).fetchone()
    if not old:
        raise NotFound("tarea no encontrada")
    data = {k: v for k, v in data.items() if k in TASK_FIELDS or k == "project"}
    if "project" in data:
        data["project_id"] = project_id_by_name(con, data.pop("project"), create=True)
    _validate_task(data)
    if "status" in data:
        data.update(_status_stamps(old["status"], data["status"]))
        if data["status"] != old["status"]:
            if "position" not in data:
                data["position"] = _next_position(con, data["status"])
            con.execute("INSERT INTO task_log(task_id, ts, kind, text) VALUES (?,?,?,?)",
                        (task_id, db.now(), "estado", f"{STATUS_LABEL[old['status']]} → {STATUS_LABEL[data['status']]}"))
    for k in ("tags", "checklist"):
        if k in data:
            data[k] = json.dumps(data[k] or [], ensure_ascii=False)
    if data:
        data["updated_at"] = db.now()
        sets = ",".join(f"{k} = ?" for k in data)
        con.execute(f"UPDATE tasks SET {sets} WHERE id = ?", [*data.values(), task_id])
    return get_task(con, task_id)


def add_task_log(con, task_id: int, text: str, kind: str = "nota") -> dict:
    if not con.execute("SELECT 1 FROM tasks WHERE id = ?", (task_id,)).fetchone():
        raise NotFound("tarea no encontrada")
    cur = con.execute("INSERT INTO task_log(task_id, ts, kind, text) VALUES (?,?,?,?)", (task_id, db.now(), kind, text))
    con.execute("UPDATE tasks SET updated_at = ? WHERE id = ?", (db.now(), task_id))
    return db.row(con.execute("SELECT * FROM task_log WHERE id = ?", (cur.lastrowid,)).fetchone())


# ───────────── etiquetas de tareas ─────────────

def list_tags(con) -> list[dict]:
    """Etiquetas usadas en tareas (incluye archivadas) con su conteo."""
    return db.rows(con.execute(
        """SELECT j.value AS name, COUNT(*) AS total, SUM(t.archived = 0) AS active
           FROM tasks t, json_each(t.tags) j GROUP BY j.value ORDER BY lower(j.value), j.value"""))


def _clean_tag(tag: str) -> str:
    return (tag or "").strip().lstrip("+#").strip()


def _retag(con, old: str, fn) -> int:
    """Aplica fn(lista) a las tareas que tienen `old` (sin distinguir mayúsculas)."""
    rows = con.execute(
        "SELECT id, tags FROM tasks WHERE EXISTS (SELECT 1 FROM json_each(tasks.tags) j WHERE lower(j.value) = lower(?))",
        (old,)).fetchall()
    ts = db.now()
    for r in rows:
        tags = fn(json.loads(r["tags"] or "[]"))
        seen, out = set(), []
        for g in tags:
            if g.lower() not in seen:
                seen.add(g.lower()); out.append(g)
        con.execute("UPDATE tasks SET tags = ?, updated_at = ? WHERE id = ?", (json.dumps(out, ensure_ascii=False), ts, r["id"]))
    return len(rows)


def rename_tag(con, old: str, new: str) -> int:
    """Renombra una etiqueta en todas las tareas; si `new` ya existe, las fusiona."""
    old, new = _clean_tag(old), _clean_tag(new)
    if not old or not new:
        raise Invalid("la etiqueta no puede quedar vacía")
    if "," in new:
        raise Invalid("la etiqueta no puede contener comas")
    return _retag(con, old, lambda tags: [new if g.lower() == old.lower() else g for g in tags])


def delete_tag(con, tag: str) -> int:
    tag = _clean_tag(tag)
    if not tag:
        raise Invalid("etiqueta vacía")
    return _retag(con, tag, lambda tags: [g for g in tags if g.lower() != tag.lower()])


# ───────────── wiki ─────────────

PAGE_LIST = """SELECT w.id, w.slug, w.title, w.kind, w.tags, w.summary, w.pinned, w.created_at, w.updated_at,
  w.project_id, p.name AS project, p.color AS project_color, length(w.content) AS size
  FROM wiki_pages w LEFT JOIN projects p ON p.id = w.project_id"""


def list_pages(con, project: str | None = None, kind: str | None = None, tag: str | None = None) -> list[dict]:
    where, args = [], []
    if project:
        where.append("p.name = ? COLLATE NOCASE"); args.append(project)
    if kind:
        where.append("w.kind = ?"); args.append(kind)
    if tag:
        where.append("EXISTS (SELECT 1 FROM json_each(w.tags) j WHERE j.value = ? COLLATE NOCASE)"); args.append(tag)
    sql = PAGE_LIST + (f" WHERE {' AND '.join(where)}" if where else "")
    return db.rows(con.execute(sql + " ORDER BY w.pinned DESC, p.name, w.title COLLATE NOCASE", args))


def resolve_links(con, text: str) -> list[dict]:
    out, seen = [], set()
    for m in WIKILINK.finditer(text or ""):
        slug = db.slugify(m.group(1))
        if slug in seen:
            continue
        seen.add(slug)
        r = con.execute("SELECT slug, title FROM wiki_pages WHERE slug = ?", (slug,)).fetchone()
        out.append({"slug": slug, "title": r["title"] if r else m.group(1).strip(), "exists": bool(r)})
    return out


def get_page(con, slug: str) -> dict:
    p = db.row(con.execute(PAGE_LIST.replace("length(w.content) AS size", "w.content") + " WHERE w.slug = ?", (slug,)).fetchone())
    if not p:
        raise NotFound(f"página no encontrada: {slug}")
    p["links"] = resolve_links(con, p["content"])
    like = f"%[[{p['title']}%"
    like_slug = f"%[[{slug}%"
    p["backlinks"] = db.rows(con.execute(
        "SELECT slug, title FROM wiki_pages WHERE id != ? AND (content LIKE ? OR content LIKE ?) ORDER BY title",
        (p["id"], like, like_slug)))
    p["tasks"] = db.rows(con.execute(
        "SELECT id, title, status, priority FROM tasks WHERE archived = 0 AND (description LIKE ? OR description LIKE ?) ORDER BY status, id",
        (like, like_slug)))
    p["revisions"] = con.execute("SELECT COUNT(*) FROM wiki_revisions WHERE page_id = ?", (p["id"],)).fetchone()[0]
    return p


def save_page(con, data: dict, slug: str | None = None) -> dict:
    title = (data.get("title") or "").strip()
    if slug is None and not title:
        raise Invalid("la página necesita título")
    if "kind" in data and data["kind"] not in db.WIKI_KINDS:
        raise Invalid(f"tipo inválido; usa uno de {db.WIKI_KINDS}")
    fields = {k: data[k] for k in ("title", "kind", "summary", "content", "pinned", "tags", "project_id") if k in data}
    if "project" in data:
        fields["project_id"] = project_id_by_name(con, data["project"], create=True)
    if "tags" in fields:
        fields["tags"] = json.dumps(fields["tags"] or [], ensure_ascii=False)
    ts = db.now()
    if slug is None:
        new_slug = db.slugify(title)
        base, n = new_slug, 2
        while con.execute("SELECT 1 FROM wiki_pages WHERE slug = ?", (new_slug,)).fetchone():
            new_slug, n = f"{base}-{n}", n + 1
        fields.update(slug=new_slug, created_at=ts, updated_at=ts)
        cur = con.execute(f"INSERT INTO wiki_pages({','.join(fields)}) VALUES ({','.join('?' * len(fields))})",
                          list(fields.values()))
        page_id = cur.lastrowid
        slug = new_slug
    else:
        old = con.execute("SELECT * FROM wiki_pages WHERE slug = ?", (slug,)).fetchone()
        if not old:
            raise NotFound(f"página no encontrada: {slug}")
        page_id = old["id"]
        if ("content" in fields and fields["content"] != old["content"]) or ("title" in fields and fields["title"] != old["title"]):
            con.execute("INSERT INTO wiki_revisions(page_id, title, content, ts) VALUES (?,?,?,?)",
                        (page_id, old["title"], old["content"], old["updated_at"]))
        if fields:
            fields["updated_at"] = ts
            con.execute(f"UPDATE wiki_pages SET {','.join(f'{k} = ?' for k in fields)} WHERE id = ?", [*fields.values(), page_id])
    db.fts_index(con, page_id)
    return get_page(con, slug)


def search(con, q: str, limit: int = 20) -> dict:
    q = (q or "").strip()
    if not q:
        return {"wiki": [], "tasks": [], "books": []}
    fq = db.fts_query(q)
    wiki = []
    if fq:
        wiki = db.rows(con.execute(
            """SELECT w.slug, w.title, w.kind, p.name AS project, w.summary,
                 snippet(wiki_fts, 3, '«', '»', ' … ', 18) AS snippet
               FROM wiki_fts f JOIN wiki_pages w ON w.id = f.rowid LEFT JOIN projects p ON p.id = w.project_id
               WHERE wiki_fts MATCH ? ORDER BY bm25(wiki_fts, 8.0, 4.0, 4.0, 1.0) LIMIT ?""", (fq, limit)))
    like = f"%{q}%"
    tasks = db.rows(con.execute(
        f"{TASK_SELECT} WHERE t.archived = 0 AND (t.title LIKE ? OR t.description LIKE ? OR t.tags LIKE ?) ORDER BY t.updated_at DESC LIMIT ?",
        (like, like, like, limit)))
    books = db.rows(con.execute(
        "SELECT id, title, author, current_page, pages FROM books WHERE title LIKE ? OR author LIKE ? OR tags LIKE ? LIMIT ?",
        (like, like, like, limit)))
    return {"wiki": wiki, "tasks": tasks, "books": books}


KIND_LABEL = {"guia": "Guía", "restriccion": "Restricción", "procedimiento": "Procedimiento",
              "referencia": "Referencia", "decision": "Decisión", "nota": "Nota"}


def page_markdown(p: dict) -> str:
    head = [f"# {p['title']}", ""]
    meta = [f"tipo: {KIND_LABEL.get(p['kind'], p['kind'])}"]
    if p.get("project"):
        meta.append(f"proyecto: {p['project']}")
    if p.get("tags"):
        meta.append("etiquetas: " + ", ".join(p["tags"]))
    meta.append(f"actualizada: {p['updated_at']}")
    head.append("> " + " · ".join(meta))
    if p.get("summary"):
        head += ["", f"_{p['summary']}_"]
    return "\n".join(head) + "\n\n" + (p.get("content") or "").strip() + "\n"


def export_markdown(con, project: str | None = None) -> str:
    """Toda la base de conocimiento como un único documento Markdown (para LLMs)."""
    pages = list_pages(con, project=project)
    parts = ["# Centro de conocimiento NEXO", ""]
    order = sorted(pages, key=lambda p: (p["project"] or "~", 0 if p["kind"] == "restriccion" else 1, p["title"].lower()))
    for p in order:
        parts.append(page_markdown(get_page(con, p["slug"])))
        parts.append("---\n")
    return "\n".join(parts)
