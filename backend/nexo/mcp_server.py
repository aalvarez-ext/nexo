"""Servidor MCP: expone el centro de conocimiento y las tareas a Claude."""
from __future__ import annotations

from mcp.server.mcpserver import MCPServer

from . import core, db

mcp = MCPServer(
    name="nexo",
    title="NEXO — centro de conocimiento",
    instructions=(
        "NEXO es el centro de conocimiento y tablero de tareas personal del usuario (sysadmin). "
        "Antes de proponer cambios sobre un proyecto, consulta sus páginas de tipo 'restriccion' y 'guia' "
        "con buscar_conocimiento o listar_paginas(proyecto=...). Cita la página (slug) en la que te basas. "
        "Crea o edites páginas y tareas solo cuando el usuario lo pida."
    ),
)


def _fmt_task(t: dict) -> str:
    bits = [f"#{t['id']} [{core.STATUS_LABEL.get(t['status'], t['status'])}] {t['title']}", f"prioridad {t['priority']}"]
    if t.get("project"):
        bits.append(f"proyecto {t['project']}")
    if t.get("due_date"):
        bits.append(f"vence {t['due_date']}")
    if t.get("tags"):
        bits.append("etiquetas " + ",".join(t["tags"]))
    return " · ".join(bits)


@mcp.tool(description="Búsqueda de texto completo en la wiki (títulos, resúmenes, etiquetas y contenido), además de tareas y libros que coinciden.")
def buscar_conocimiento(consulta: str, limite: int = 10) -> str:
    with db.tx() as con:
        r = core.search(con, consulta, limit=limite)
    out = []
    if r["wiki"]:
        out.append("## Páginas de la wiki")
        for p in r["wiki"]:
            out.append(f"- {p['title']} (slug: {p['slug']}, tipo: {p['kind']}, proyecto: {p['project'] or '-'})\n  {p['snippet']}")
    if r["tasks"]:
        out.append("## Tareas")
        out += [f"- {_fmt_task(t)}" for t in r["tasks"]]
    if r["books"]:
        out.append("## Libros")
        out += [f"- {b['title']} — {b['author'] or 'autor desconocido'}" for b in r["books"]]
    return "\n".join(out) or f"Sin resultados para «{consulta}»."


@mcp.tool(description="Lista las páginas de la wiki con su resumen. Filtros opcionales: proyecto, tipo (guia, restriccion, procedimiento, referencia, decision, nota) y etiqueta.")
def listar_paginas(proyecto: str | None = None, tipo: str | None = None, etiqueta: str | None = None) -> str:
    with db.tx() as con:
        pages = core.list_pages(con, proyecto, tipo, etiqueta)
    if not pages:
        return "No hay páginas con esos filtros."
    return "\n".join(
        f"- {p['title']} (slug: {p['slug']}, tipo: {p['kind']}, proyecto: {p['project'] or '-'}"
        f"{', etiquetas: ' + ','.join(p['tags']) if p['tags'] else ''}){': ' + p['summary'] if p['summary'] else ''}"
        for p in pages)


@mcp.tool(description="Devuelve una página completa de la wiki en Markdown, con enlaces, páginas que la citan y tareas relacionadas.")
def leer_pagina(slug: str) -> str:
    with db.tx() as con:
        try:
            p = core.get_page(con, db.slugify(slug) if " " in slug else slug)
        except core.NotFound:
            return f"No existe la página «{slug}». Usa buscar_conocimiento para encontrarla."
    extra = []
    if p["backlinks"]:
        extra.append("Citada por: " + ", ".join(b["slug"] for b in p["backlinks"]))
    if p["tasks"]:
        extra.append("Tareas relacionadas: " + "; ".join(f"#{t['id']} {t['title']} ({t['status']})" for t in p["tasks"]))
    return core.page_markdown(p) + ("\n\n" + "\n".join(extra) if extra else "")


@mcp.tool(description="Contexto completo de un proyecto: descripción, todas sus restricciones y guías íntegras, y sus tareas abiertas. Úsalo antes de trabajar en ese proyecto.")
def contexto_proyecto(proyecto: str) -> str:
    with db.tx() as con:
        projs = {p["name"].lower(): p for p in core.list_projects(con, include_archived=True)}
        p = projs.get(proyecto.lower())
        if not p:
            return f"Proyecto desconocido. Disponibles: {', '.join(x['name'] for x in projs.values()) or 'ninguno'}"
        pages = core.list_pages(con, project=p["name"])
        full = [core.get_page(con, x["slug"]) for x in pages if x["kind"] in ("restriccion", "guia", "decision")]
        tasks = [t for t in core.list_tasks(con, project=p["name"]) if t["status"] != "done"]
    out = [f"# Proyecto {p['name']}", p["description"] or "", ""]
    order = {"restriccion": 0, "guia": 1, "decision": 2}
    for pg in sorted(full, key=lambda x: order[x["kind"]]):
        out.append(core.page_markdown(pg))
    others = [x for x in pages if x["kind"] not in order]
    if others:
        out.append("## Otras páginas (usa leer_pagina)")
        out += [f"- {x['title']} (slug: {x['slug']}, {x['kind']})" for x in others]
    if tasks:
        out.append("\n## Tareas abiertas")
        out += [f"- {_fmt_task(t)}" for t in tasks]
    return "\n".join(out)


@mcp.tool(description="Lista los proyectos con su descripción y número de tareas abiertas y páginas.")
def listar_proyectos() -> str:
    with db.tx() as con:
        ps = core.list_projects(con)
    return "\n".join(f"- {p['name']}: {p['description'] or '(sin descripción)'} — {p['open_tasks']} tareas abiertas, {p['pages']} páginas"
                     for p in ps) or "No hay proyectos."


@mcp.tool(description="Lista tareas no archivadas. Filtros: estado (backlog, todo, doing, blocked, done), proyecto, texto.")
def listar_tareas(estado: str | None = None, proyecto: str | None = None, texto: str | None = None) -> str:
    with db.tx() as con:
        ts = core.list_tasks(con, status=estado, project=proyecto, q=texto)
    return "\n".join(f"- {_fmt_task(t)}" for t in ts) or "No hay tareas con esos filtros."


@mcp.tool(description="Detalle de una tarea: descripción, checklist y bitácora.")
def leer_tarea(id: int) -> str:
    with db.tx() as con:
        try:
            t = core.get_task(con, id)
        except core.NotFound:
            return f"No existe la tarea #{id}."
    out = [_fmt_task(t), "", t["description"] or "(sin descripción)"]
    if t["checklist"]:
        out += ["", "Checklist:"] + [f"- [{'x' if c.get('done') else ' '}] {c.get('text', '')}" for c in t["checklist"]]
    if t["log"]:
        out += ["", "Bitácora:"] + [f"- {l['ts']} ({l['kind']}) {l['text']}" for l in t["log"]]
    return "\n".join(out)


@mcp.tool(description="Crea una tarea en el tablero. Solo cuando el usuario lo pida. prioridad: baja, media, alta, critica. estado: backlog, todo, doing, blocked, done. vence: AAAA-MM-DD.")
def crear_tarea(titulo: str, descripcion: str = "", proyecto: str | None = None, prioridad: str = "media",
                estado: str = "todo", vence: str | None = None, etiquetas: list[str] | None = None) -> str:
    data = {"title": titulo, "description": descripcion, "priority": prioridad, "status": estado,
            "due_date": vence, "tags": etiquetas or []}
    if proyecto:
        data["project"] = proyecto
    with db.tx() as con:
        try:
            t = core.create_task(con, data)
        except core.Invalid as e:
            return f"Error: {e}"
    return "Creada: " + _fmt_task(t)


@mcp.tool(description="Cambia el estado de una tarea y opcionalmente agrega una nota a su bitácora. Solo cuando el usuario lo pida.")
def actualizar_tarea(id: int, estado: str | None = None, nota: str | None = None) -> str:
    with db.tx() as con:
        try:
            if estado:
                core.update_task(con, id, {"status": estado})
            if nota:
                core.add_task_log(con, id, nota, "claude")
            t = core.get_task(con, id)
        except (core.NotFound, core.Invalid) as e:
            return f"Error: {e}"
    return "Actualizada: " + _fmt_task(t)


@mcp.tool(description="Crea una página nueva en la wiki o reemplaza el contenido de una existente (si se da slug). Solo cuando el usuario lo pida. Usa [[Título]] para enlazar otras páginas.")
def guardar_pagina(titulo: str, contenido: str, tipo: str = "nota", proyecto: str | None = None,
                   resumen: str = "", etiquetas: list[str] | None = None, slug: str | None = None) -> str:
    data = {"title": titulo, "content": contenido, "kind": tipo, "summary": resumen, "tags": etiquetas or []}
    if proyecto:
        data["project"] = proyecto
    with db.tx() as con:
        try:
            p = core.save_page(con, data, slug)
        except (core.NotFound, core.Invalid) as e:
            return f"Error: {e}"
    return f"Guardada: {p['title']} (slug: {p['slug']})"


@mcp.resource("nexo://wiki", name="wiki-completa", title="Wiki completa", mime_type="text/markdown",
              description="Toda la base de conocimiento en un único documento Markdown.")
def wiki_completa() -> str:
    with db.tx() as con:
        return core.export_markdown(con)


@mcp.resource("nexo://wiki/{slug}", name="pagina", title="Página de la wiki", mime_type="text/markdown")
def pagina(slug: str) -> str:
    with db.tx() as con:
        return core.page_markdown(core.get_page(con, slug))


if __name__ == "__main__":
    # Modo stdio (alternativa al endpoint HTTP /mcp/): python -m nexo.mcp_server
    db.init()
    mcp.run("stdio")
