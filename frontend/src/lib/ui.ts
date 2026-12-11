// Utilidades comunes del frontend: iconos, API, toasts, diálogos, markdown.
import { marked } from 'marked';
import DOMPurify from 'dompurify';

/* ───────── iconos (mismo trazo que wsbench / dirdiff) ───────── */
const P: Record<string, string> = {
  logo: '<path d="M12 2l8.5 5v10L12 22l-8.5-5V7z"/><path d="M8 15V9l8 6V9"/>',
  home: '<path d="M3 11l9-8 9 8"/><path d="M5 10v10h14V10"/><path d="M10 20v-6h4v6"/>',
  kanban: '<rect x="3" y="3" width="18" height="18" rx="1"/><path d="M9 3v18M15 3v18"/><path d="M5.5 7h1.5M11.5 7h1.5M11.5 11h1.5M17.5 7h1"/>',
  book: '<path d="M4 4.5A2.5 2.5 0 0 1 6.5 2H20v17H6.5A2.5 2.5 0 0 0 4 21.5z"/><path d="M4 19.5V21.5M8 7h8M8 11h6"/>',
  wiki: '<path d="M4 4h10l6 6v10H4z"/><path d="M14 4v6h6M8 13h8M8 17h5"/>',
  moon: '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  x: '<path d="M18 6L6 18M6 6l12 12"/>',
  check: '<path d="M20 6L9 17l-5-5"/>',
  trash: '<path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3"/>',
  edit: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M13.5 6.5l4 4"/>',
  save: '<path d="M5 3h11l3 3v15H5z"/><path d="M8 3v5h7M8 21v-7h8v7"/>',
  eye: '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  alert: '<path d="M12 3l10 18H2z"/><path d="M12 10v4M12 17.5h.01"/>',
  ban: '<circle cx="12" cy="12" r="9"/><path d="M5.6 5.6l12.8 12.8"/>',
  flag: '<path d="M5 21V4h11l-2 4 2 4H5"/>',
  tag: '<path d="M3 12V3h9l9 9-9 9z"/><circle cx="7.5" cy="7.5" r="1.2"/>',
  folder: '<path d="M3 6h7l2 2h9v11H3z"/>',
  link: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
  pin: '<path d="M9 3h6l-1 6 4 4H6l4-4z"/><path d="M12 13v8"/>',
  history: '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5M12 7v5l3 2"/>',
  upload: '<path d="M12 21V9M7 14l5-5 5 5M5 3h14"/>',
  bookmark: '<path d="M6 3h12v18l-6-4-6 4z"/>',
  chevL: '<path d="M15 6l-6 6 6 6"/>',
  chevR: '<path d="M9 6l6 6-6 6"/>',
  zoomIn: '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3M11 8v6M8 11h6"/>',
  zoomOut: '<circle cx="11" cy="11" r="7"/><path d="M21 21l-4.3-4.3M8 11h6"/>',
  expand: '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
  list: '<path d="M8 6h13M8 12h13M8 18h13M3 6h.01M3 12h.01M3 18h.01"/>',
  layers: '<path d="M12 3l9 5-9 5-9-5z"/><path d="M3 13l9 5 9-5"/>',
  target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/>',
  activity: '<path d="M3 12h4l3-8 4 16 3-8h4"/>',
  archive: '<path d="M3 4h18v4H3z"/><path d="M5 8v12h14V8M10 12h4"/>',
  copy: '<rect x="8" y="8" width="13" height="13" rx="1"/><path d="M16 8V3H3v13h5"/>',
  bot: '<rect x="4" y="8" width="16" height="12" rx="2"/><path d="M12 4v4M9 14h.01M15 14h.01M2 13v3M22 13v3"/>',
  msg: '<path d="M4 4h16v12H8l-4 4z"/>',
  play: '<path d="M6 4l14 8-14 8z"/>',
  chess: '<path d="M8 20h8M9 20l1-6h4l1 6M10 14c-2-1-3-3-2-5l2-2-1-3 3 1c3 0 5 2 5 5 0 2-1 3-1 4"/>',
  refresh: '<path d="M20 11a8 8 0 0 0-14.9-3.5L4 9M4 4v5h5M4 13a8 8 0 0 0 14.9 3.5L20 15M20 20v-5h-5"/>',
  filter: '<path d="M3 4h18l-7 9v6l-4 2v-8z"/>',
  calendar: '<rect x="3" y="5" width="18" height="16" rx="1"/><path d="M3 10h18M8 3v4M16 3v4"/>',
  sidebar: '<rect x="3" y="4" width="18" height="16" rx="1"/><path d="M9 4v16"/>',
};
export const ic = (n: string, cls = '') =>
  `<svg class="ic ${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${P[n] || ''}</svg>`;
export function icons(root: ParentNode = document) {
  root.querySelectorAll<HTMLElement>('[data-ic]').forEach((e) => { e.innerHTML = ic(e.dataset.ic!); e.removeAttribute('data-ic'); });
}

/* ───────── utilidades ───────── */
export const $ = <T extends Element = HTMLElement>(s: string, r: ParentNode = document) => r.querySelector(s) as T;
export const $$ = <T extends Element = HTMLElement>(s: string, r: ParentNode = document) => [...r.querySelectorAll(s)] as T[];
export const esc = (s: unknown) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]!));
export const slugify = (t: string) => t.normalize('NFKD').replace(/[̀-ͯ]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'pagina';
export const store = {
  get<T>(k: string, d: T): T { try { const v = localStorage.getItem('nexo.' + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set(k: string, v: unknown) { try { localStorage.setItem('nexo.' + k, JSON.stringify(v)); } catch { /* */ } },
};
export const todayISO = () => { const d = new Date(); d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); return d.toISOString().slice(0, 10); };
export function relTime(iso?: string | null) {
  if (!iso) return '';
  const s = (Date.now() - new Date(iso).getTime()) / 1000;
  if (s < 60) return 'ahora';
  if (s < 3600) return `hace ${Math.floor(s / 60)} min`;
  if (s < 86400) return `hace ${Math.floor(s / 3600)} h`;
  if (s < 86400 * 30) return `hace ${Math.floor(s / 86400)} d`;
  return new Date(iso).toLocaleDateString('es-CL');
}
export function dueInfo(due?: string | null) {
  if (!due) return null;
  const t = todayISO();
  const days = Math.round((new Date(due + 'T00:00').getTime() - new Date(t + 'T00:00').getTime()) / 86400000);
  const label = days === 0 ? 'hoy' : days === 1 ? 'mañana' : days === -1 ? 'ayer' : days < 0 ? `hace ${-days} d` : days < 7 ? `en ${days} d` :
    new Date(due + 'T00:00').toLocaleDateString('es-CL', { day: '2-digit', month: 'short' });
  return { days, label, cls: days < 0 ? 't-bad' : days <= 1 ? 't-warn' : '' };
}
export const fmtSize = (b: number) => b > 1 << 20 ? (b / (1 << 20)).toFixed(1) + ' MB' : Math.max(1, Math.round(b / 1024)) + ' KB';

/* ───────── API ───────── */
export async function api<T = any>(path: string, opts: RequestInit & { json?: unknown } = {}): Promise<T> {
  const { json, ...rest } = opts;
  const init: RequestInit = { ...rest };
  if (json !== undefined) { init.body = JSON.stringify(json); init.headers = { 'Content-Type': 'application/json', ...(rest.headers || {}) }; }
  document.body.classList.add('busy');
  try {
    const r = await fetch(path, init);
    if (!r.ok) {
      let msg = r.statusText;
      try { const j = await r.json(); msg = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail); } catch { /* */ }
      throw new Error(msg);
    }
    const ct = r.headers.get('content-type') || '';
    return (ct.includes('json') ? r.json() : r.text()) as Promise<T>;
  } finally { document.body.classList.remove('busy'); }
}

/* ───────── toasts y diálogos ───────── */
export function toast(msg: string, kind: '' | 'bad' | 'ok' = '') {
  let box = $('#toasts');
  if (!box) { box = document.createElement('div'); box.id = 'toasts'; document.body.append(box); }
  const t = document.createElement('div'); t.className = 'toast ' + kind; t.textContent = msg; box.append(t);
  setTimeout(() => t.remove(), kind === 'bad' ? 7000 : 3000);
}
export const fail = (e: unknown) => toast(e instanceof Error ? e.message : String(e), 'bad');

export function dialog(opts: { title: string; icon?: string; body: string; ok?: string; danger?: boolean; width?: string;
  onOpen?: (root: HTMLElement) => void; onOk?: (root: HTMLElement) => unknown | Promise<unknown> }) {
  return new Promise<unknown>((resolve) => {
    const m = document.createElement('div');
    m.className = 'modal';
    m.innerHTML = `<div class="dlg" ${opts.width ? `style="width:${opts.width}"` : ''}><header>${ic(opts.icon || 'edit')}<span>${esc(opts.title)}</span><span class="sp"></span><button class="ghost mini" data-x>${ic('x')}</button></header>
      <form class="body">${opts.body}</form>
      <footer><button type="button" data-x>Cancelar</button><button type="button" class="${opts.danger ? 'danger' : 'primary'}" data-ok>${esc(opts.ok || 'Guardar')}</button></footer></div>`;
    document.body.append(m);
    icons(m);
    const close = (v: unknown) => { m.remove(); document.removeEventListener('keydown', onKey, true); resolve(v); };
    const ok = async () => {
      try { const v = opts.onOk ? await opts.onOk(m) : true; if (v !== false) close(v ?? true); } catch (e) { fail(e); }
    };
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { e.stopPropagation(); close(null); }
      // data-own-enter: el campo maneja su propio Enter (no envía el diálogo)
      if (e.key === 'Enter' && !(e.target as HTMLElement).closest?.('[data-own-enter]') &&
          (e.ctrlKey || e.metaKey || (e.target as HTMLElement).tagName === 'INPUT')) { e.preventDefault(); ok(); }
    };
    document.addEventListener('keydown', onKey, true);
    m.addEventListener('mousedown', (e) => { if (e.target === m) close(null); });
    $$('[data-x]', m).forEach((b) => b.addEventListener('click', () => close(null)));
    $('[data-ok]', m).addEventListener('click', ok);
    $('form', m).addEventListener('submit', (e) => { e.preventDefault(); ok(); });
    opts.onOpen?.(m);
    ($('input,textarea,select', m) as HTMLInputElement | null)?.focus();
  });
}
export const confirmDlg = (title: string, text: string, ok = 'Eliminar') =>
  dialog({ title, icon: 'alert', body: `<p style="margin:0">${esc(text)}</p>`, ok, danger: true });

/* ───────── markdown con [[wikilinks]] y callouts ───────── */
const CALLOUTS: Record<string, string> = { restriccion: 'ban', peligro: 'alert', importante: 'flag', advertencia: 'alert', nota: 'msg', info: 'msg', tip: 'check', ok: 'check' };
export function renderMd(src: string, known?: Set<string>) {
  const withLinks = (src || '').replace(/\[\[([^\]|]+)(?:\|([^\]]+))?\]\]/g, (_m, target: string, label?: string) => {
    const slug = slugify(target);
    const missing = known && !known.has(slug) ? ' missing' : '';
    return `<a class="wl${missing}" href="/wiki?p=${slug}">${esc((label || target).trim())}</a>`;
  });
  let html = marked.parse(withLinks, { gfm: true, breaks: false, async: false }) as string;
  // > [!RESTRICCION] Título opcional  →  bloque destacado
  html = html.replace(/<blockquote>\s*<p>\[!([A-Za-zÁÉÍÓÚáéíóúñ]+)\][ \t]*([^<\n]*)(?:\n|<br>)?/g, (_m, kind: string, title: string) => {
    const k = kind.toLowerCase().normalize('NFKD').replace(/[̀-ͯ]/g, '');
    return `<blockquote class="callout ${k}"><div class="ct">${ic(CALLOUTS[k] || 'msg')}${esc(title.trim() || kind)}</div><p>`;
  });
  return DOMPurify.sanitize(html, { ADD_ATTR: ['target'] });
}
export function enhanceMd(root: HTMLElement) {
  root.querySelectorAll('pre').forEach((pre) => {
    const b = document.createElement('button'); b.className = 'mini copy'; b.innerHTML = ic('copy'); b.title = 'Copiar';
    b.onclick = () => { navigator.clipboard.writeText(pre.querySelector('code')?.textContent || pre.textContent || ''); toast('Copiado', 'ok'); };
    pre.append(b);
  });
}
