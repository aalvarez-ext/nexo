// Comportamiento global: tema, atajos de navegación y paleta de comandos (Ctrl+K).
import { $, api, esc, ic, icons, store } from './ui';
import { initWidgets } from './widgets';

export function initShell() {
  icons();
  initWidgets();
  // tema
  const themeBtn = $('#theme');
  const applyTheme = (t: string) => {
    document.documentElement.dataset.theme = t;
    themeBtn.innerHTML = ic(t === 'light' ? 'moon' : 'sun');
  };
  applyTheme(store.get('theme', 'dark'));
  themeBtn.onclick = () => { const t = document.documentElement.dataset.theme === 'light' ? 'dark' : 'light'; store.set('theme', t); applyTheme(t); };

  $('#cmdk-btn').onclick = openPalette;
  let gPressed = 0;
  document.addEventListener('keydown', (e) => {
    const typing = /^(INPUT|TEXTAREA|SELECT)$/.test((e.target as HTMLElement).tagName) || (e.target as HTMLElement).isContentEditable;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); openPalette(); return; }
    if (typing || e.ctrlKey || e.metaKey || e.altKey || document.querySelector('.modal')) return;
    if (e.key === 'g') { gPressed = Date.now(); return; }
    if (Date.now() - gPressed < 900) {
      const to = { p: '/', t: '/tareas', w: '/wiki', l: '/libros', a: '/ajedrez' }[e.key];
      if (to) { e.preventDefault(); location.href = to; }
      gPressed = 0;
    }
  });
}

type Item = { kind: string; title: string; sub?: string; href?: string; run?: () => void };

const ACTIONS: Item[] = [
  { kind: 'ir', title: 'Panel', sub: 'g p', href: '/' },
  { kind: 'ir', title: 'Tablero de tareas', sub: 'g t', href: '/tareas' },
  { kind: 'ir', title: 'Wiki', sub: 'g w', href: '/wiki' },
  { kind: 'ir', title: 'Biblioteca', sub: 'g l', href: '/libros' },
  { kind: 'ir', title: 'Ajedrez', sub: 'g a', href: '/ajedrez' },
  { kind: 'crear', title: 'Nueva tarea', href: '/tareas?nueva=1' },
  { kind: 'crear', title: 'Nueva página de wiki', href: '/wiki?nueva=1' },
  { kind: 'crear', title: 'Subir libro PDF', href: '/libros?subir=1' },
  { kind: 'crear', title: 'Nueva partida de ajedrez', href: '/ajedrez?nueva=1' },
  { kind: 'claude', title: 'Copiar comando para conectar Claude (MCP)', sub: 'claude mcp add …', run: () => {
    navigator.clipboard.writeText(`claude mcp add --transport http --scope user nexo ${location.origin}/mcp/`);
  } },
  { kind: 'claude', title: 'Abrir llms.txt', sub: 'índice para LLMs', href: '/llms.txt' },
];

function openPalette() {
  if ($('#cmdk')) return;
  const m = document.createElement('div');
  m.className = 'modal'; m.id = 'cmdk';
  m.innerHTML = `<div class="dlg"><input type="search" placeholder="Buscar en tareas, wiki y libros… o escribe un comando" autocomplete="off"><ul></ul>
    <div class="hint"><span><kbd>↑</kbd><kbd>↓</kbd> moverse</span><span><kbd>Enter</kbd> abrir</span><span><kbd>Esc</kbd> cerrar</span></div></div>`;
  document.body.append(m);
  const input = $<HTMLInputElement>('input', m), ul = $('ul', m);
  let items: Item[] = [], sel = 0, seq = 0;
  const close = () => m.remove();
  const hl = (t: string, q: string) => {
    if (!q) return esc(t);
    const i = t.toLowerCase().indexOf(q.toLowerCase());
    return i < 0 ? esc(t) : esc(t.slice(0, i)) + '<b>' + esc(t.slice(i, i + q.length)) + '</b>' + esc(t.slice(i + q.length));
  };
  const draw = (q: string) => {
    ul.innerHTML = items.map((it, i) => `<li class="${i === sel ? 'sel' : ''}" data-i="${i}"><span class="k">${esc(it.kind)}</span><span>${hl(it.title, q)}</span><span class="s">${esc(it.sub || '')}</span></li>`).join('')
      || '<li class="muted">Sin resultados</li>';
    ul.querySelector('.sel')?.scrollIntoView({ block: 'nearest' });
  };
  const go = (it?: Item) => {
    if (!it) return;
    close();
    if (it.run) { it.run(); return; }
    if (it.href) location.href = it.href;
  };
  const update = async () => {
    const q = input.value.trim(), my = ++seq;
    const acts = ACTIONS.filter((a) => !q || a.title.toLowerCase().includes(q.toLowerCase()));
    items = acts; sel = 0; draw(q);
    if (q.length < 2) return;
    try {
      const r = await api(`/api/search?q=${encodeURIComponent(q)}`);
      if (my !== seq) return;
      items = [
        ...r.tasks.map((t: any) => ({ kind: 'tarea', title: t.title, sub: `#${t.id} · ${t.project || ''}`, href: `/tareas?t=${t.id}` })),
        ...r.wiki.map((p: any) => ({ kind: p.kind, title: p.title, sub: (p.snippet || p.summary || '').replace(/[«»]/g, ''), href: `/wiki?p=${p.slug}` })),
        ...r.books.map((b: any) => ({ kind: 'libro', title: b.title, sub: `pág. ${b.current_page}/${b.pages || '?'}`, href: `/leer?id=${b.id}` })),
        ...acts,
      ];
      draw(q);
    } catch { /* */ }
  };
  input.addEventListener('input', update);
  input.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); sel = Math.min(items.length - 1, sel + 1); draw(input.value.trim()); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); sel = Math.max(0, sel - 1); draw(input.value.trim()); }
    else if (e.key === 'Enter') { e.preventDefault(); go(items[sel]); }
    else if (e.key === 'Escape') close();
  });
  ul.addEventListener('click', (e) => { const li = (e.target as HTMLElement).closest('li[data-i]') as HTMLElement; if (li) go(items[+li.dataset.i!]); });
  m.addEventListener('mousedown', (e) => { if (e.target === m) close(); });
  update();
  input.focus();
}
