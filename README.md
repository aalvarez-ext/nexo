# NEXO — centro de mando personal

Tablero de tareas, wiki de conocimiento de proyectos y biblioteca de PDF, con el estilo ciberpunk de
`sysadmin-tools`. Frontend en **Astro** (estático), backend en **Python** (FastAPI + SQLite), corre como
servicio **systemd** y expone la wiki a **Claude** por MCP.

## Instalar como servicio

```bash
./deploy/instalar.sh
```

Compila el backend (`.venv`) y el frontend (`frontend/dist`), instala `/etc/systemd/system/nexo.service`
(pide `sudo` solo para eso) y lo deja activo en <http://localhost:8770>. Variables opcionales:
`NEXO_PORT`, `NEXO_HOST` (por defecto `127.0.0.1`: solo accesible desde tu equipo; en WSL Windows lo
ve igual en `localhost`), `NEXO_DATA` (por defecto `~/.local/share/nexo`).

```bash
systemctl status nexo        # estado
journalctl -u nexo -f        # logs
./deploy/actualizar.sh       # git pull + recompilar + reiniciar
./deploy/respaldar.sh        # respaldo de la base y los PDF en ~/respaldos-nexo
```

## Secciones

| Sección | Qué hace |
|---|---|
| **Panel** | Foco del día (vencidas, en curso, bloqueadas), próximos 7 días, lectura en curso, actividad de 14 días, wiki fijada y reciente |
| **Tareas** | Kanban de 5 columnas (Backlog, Por hacer, En curso, Bloqueada, Hecha) con arrastrar y soltar, límite WIP, carriles por proyecto, vista *Foco de hoy* y vista *Lista* ordenable. Panel lateral con descripción Markdown, checklist y **bitácora** con fecha |
| **Wiki** | Páginas por proyecto y tipo (guía, restricción, procedimiento, referencia, decisión, nota), plantillas, editor con vista previa, enlaces `[[Título]]` con autocompletado, páginas que citan, tareas relacionadas, historial de versiones y búsqueda de texto completo |
| **Libros** | Sube PDF (arrastrar y soltar), portada automática, lector continuo con zoom, modo nocturno, índice del PDF, marcadores con notas, texto seleccionable. Guarda la página en la que vas |

**Nueva tarea**: botón «Crear nueva tarea» (o tecla `n`) abre un formulario con todos los campos; los de proyecto y etiquetas sugieren los existentes.

**Atajos**: `Ctrl K` buscar/comandos · `g p|t|w|l` ir a Panel/Tareas/Wiki/Libros · Tareas: `n` nueva tarea, `/` filtrar ·
Wiki: `e` editar, `n` nueva, `Ctrl S` guardar · Lector: `←/→` página, `+/-/0` zoom, `b` marcador, `i` nocturno, `s` panel, `f` pantalla completa.

**Destacados en la wiki**: `> [!RESTRICCION] Título`, `> [!IMPORTANTE]`, `> [!TIP]`, `> [!NOTA]`.

## Claude y el centro de conocimiento

Tres vías, de más a menos integrada:

1. **MCP** (recomendado). Una vez:
   ```bash
   claude mcp add --transport http --scope user nexo http://localhost:8770/mcp/
   ```
   Herramientas: `buscar_conocimiento`, `contexto_proyecto` (restricciones + guías + tareas abiertas de un
   proyecto), `leer_pagina`, `listar_paginas`, `listar_proyectos`, `listar_tareas`, `leer_tarea`, y de escritura
   `crear_tarea`, `actualizar_tarea`, `guardar_pagina`. Recursos: `nexo://wiki` y `nexo://wiki/{slug}`.
   Sin el servicio HTTP: `.venv/bin/python -m nexo.mcp_server` (stdio, desde `backend/`).
2. **llms.txt**: <http://localhost:8770/llms.txt> (índice) y <http://localhost:8770/api/export.md> (toda la wiki en un archivo).
3. **Copiar para Claude** en cada página de la wiki (Markdown con metadatos al portapapeles).

Consejo: escribe un *resumen* de una línea en cada página; es lo que Claude ve en los índices.

## Desarrollo

```bash
cd backend && NEXO_DATA=/tmp/nexo ../.venv/bin/uvicorn nexo.main:app --reload --port 8770
cd frontend && npm run dev          # http://localhost:4321, proxy de /api al backend
```

API documentada en <http://localhost:8770/api/docs>. Datos: `nexo.db` (SQLite, WAL), `libros/` y `portadas/` dentro de `NEXO_DATA`.

## Ajedrez

`/ajedrez`: partidas contra Stockfish 19 (versión *lite* de un hilo, WebAssembly) que corre en el navegador.
Diez niveles, reloj opcional, barra de evaluación, pistas, deshacer, repaso de jugadas y exportación PGN.
En el repaso, cada jugada se compara con la mejor según el motor (flechas, calificación y línea sugerida);
«Analizar partida» marca imprecisiones (?!), errores (?) y errores graves (??) y calcula tu precisión.
Las partidas se guardan en SQLite (`chess_games`). El motor se copia de `node_modules/stockfish` a
`frontend/public/stockfish/` al compilar (`npm run build`); su licencia es GPL-3.0.
Atajos: `n` nueva partida, `h` pista, `u` deshacer, `f` girar, `←/→/Home/End` repaso.
