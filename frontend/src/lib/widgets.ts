// Componentes propios que reemplazan los controles nativos del navegador
// (<select>, <input list>, <input type=date>, <input type=color> y tooltips).
// Se aplican solos a todo elemento que aparezca en la página (MutationObserver):
// las páginas siguen usando el elemento original (value, name, eventos change/input).
import { esc, ic } from './ui';

const MONTHS = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];
const DOW = ['lu', 'ma', 'mi', 'ju', 'vi', 'sá', 'do'];
const PALETTE = ['#a35cff', '#3ee8c4', '#8dff3a', '#ffb000', '#ff4f6d', '#7cc4ff', '#ff7ae0', '#f5f06e', '#c792ff', '#5fffd7', '#ff9e64', '#9aa5ce'];

const fire = (el: HTMLElement, ...types: string[]) => types.forEach((t) => el.dispatchEvent(new Event(t, { bubbles: true })));
const iso = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
const parseIso = (s: string) => { const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s || ''); return m ? new Date(+m[1], +m[2] - 1, +m[3]) : null; };

/** Intercepta `el.value = x` para refrescar el componente visible. */
function hookValue(el: HTMLInputElement | HTMLSelectElement, onSet: () => void) {
  const proto = Object.getPrototypeOf(el);
  const desc = Object.getOwnPropertyDescriptor(proto, 'value')!;
  Object.defineProperty(el, 'value', {
    configurable: true,
    get() { return desc.get!.call(this); },
    set(v) { desc.set!.call(this, v); onSet(); },
  });
}

/* ───────── popover común ───────── */
type Pop = { el: HTMLDivElement; anchor: HTMLElement; onKey?: (e: KeyboardEvent) => boolean | void; onClose?: () => void };
let pop: Pop | null = null;

function openPop(anchor: HTMLElement, cls: string, html: string, opts: { onKey?: Pop['onKey']; onClose?: () => void; minWidth?: boolean } = {}) {
  closePop();
  const el = document.createElement('div');
  el.className = 'ui-pop ' + cls;
  el.innerHTML = html;
  document.body.append(el);
  pop = { el, anchor, onKey: opts.onKey, onClose: opts.onClose };
  anchor.classList.add('ui-open');
  place(el, anchor, opts.minWidth !== false);
  return el;
}
function place(el: HTMLElement, anchor: HTMLElement, minWidth: boolean) {
  const r = anchor.getBoundingClientRect();
  if (minWidth) el.style.minWidth = `${r.width}px`;
  const h = el.offsetHeight, w = el.offsetWidth;
  const below = window.innerHeight - r.bottom - 8;
  const top = below >= h || below >= r.top ? r.bottom + 4 : r.top - h - 4;
  el.style.top = `${Math.max(6, top)}px`;
  el.style.left = `${Math.max(6, Math.min(r.left, window.innerWidth - w - 8))}px`;
  el.classList.toggle('up', top < r.top);
}
export function closePop() {
  if (!pop) return;
  const p = pop; pop = null;
  p.el.remove(); p.anchor.classList.remove('ui-open'); p.onClose?.();
}
// Captura en window: corre antes que los manejadores de los diálogos (Esc/Enter).
window.addEventListener('keydown', (e) => {
  if (!pop) return;
  if (e.key === 'Escape') { e.preventDefault(); e.stopImmediatePropagation(); const a = pop.anchor; closePop(); a.focus(); return; }
  if (pop.onKey && pop.onKey(e) === true) { e.preventDefault(); e.stopImmediatePropagation(); }
}, true);
document.addEventListener('mousedown', (e) => {
  if (pop && !pop.el.contains(e.target as Node) && !pop.anchor.contains(e.target as Node)) closePop();
}, true);
window.addEventListener('resize', closePop);
document.addEventListener('scroll', (e) => { if (pop && !pop.el.contains(e.target as Node)) closePop(); }, true);

/** Navegación con flechas sobre una lista de opciones `.ui-opt`. */
function listNav(el: HTMLElement, pick: (o: HTMLElement) => void) {
  return (e: KeyboardEvent) => {
    const opts = [...el.querySelectorAll<HTMLElement>('.ui-opt:not(.dis)')];
    if (!opts.length) return;
    let i = opts.findIndex((o) => o.classList.contains('hl'));
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      i = e.key === 'ArrowDown' ? (i + 1) % opts.length : (i <= 0 ? opts.length - 1 : i - 1);
      opts.forEach((o, k) => o.classList.toggle('hl', k === i)); opts[i].scrollIntoView({ block: 'nearest' }); return true;
    }
    if ((e.key === 'Enter' || e.key === 'Tab') && i >= 0) { pick(opts[i]); return e.key === 'Enter'; }
  };
}

/* ───────── <select> ───────── */
function upgradeSelect(sel: HTMLSelectElement) {
  sel.dataset.ui = '1';
  const btn = document.createElement('button');
  btn.type = 'button'; btn.className = 'ui-select';
  if (sel.id) btn.dataset.for = sel.id;
  sel.after(btn); sel.classList.add('ui-hidden'); sel.tabIndex = -1;
  const label = () => {
    const o = sel.options[sel.selectedIndex];
    btn.innerHTML = `<span class="v">${esc(o?.text ?? '')}</span>${ic('chevR', 'chev')}`;
    btn.dataset.value = sel.value;
  };
  label();
  hookValue(sel, label);
  sel.addEventListener('change', label);
  const open = () => {
    const html = [...sel.options].map((o, i) => `<div class="ui-opt ${o.selected ? 'sel hl' : ''} ${o.disabled ? 'dis' : ''}" data-i="${i}" data-v="${esc(o.value)}">${ic('check', 'tick')}<span>${esc(o.text)}</span></div>`).join('');
    const el = openPop(btn, 'ui-list', html);
    const pick = (o: HTMLElement) => { sel.selectedIndex = +o.dataset.i!; label(); closePop(); fire(sel, 'input', 'change'); btn.focus(); };
    el.addEventListener('mousedown', (e) => { const o = (e.target as HTMLElement).closest('.ui-opt:not(.dis)') as HTMLElement; if (o) { e.preventDefault(); pick(o); } });
    pop!.onKey = listNav(el, pick);
    el.querySelector('.sel')?.scrollIntoView({ block: 'nearest' });
  };
  btn.addEventListener('click', () => (pop?.anchor === btn ? closePop() : open()));
  btn.addEventListener('keydown', (e) => {
    if (pop?.anchor === btn) return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp' || e.key === ' ') { e.preventDefault(); open(); }
  });
}

/* ───────── <input list> → combobox ───────── */
function upgradeCombo(inp: HTMLInputElement) {
  inp.dataset.ui = '1';
  const listId = inp.getAttribute('list')!;
  // data-multi: varios valores separados por coma (etiquetas); sugiere sobre el último.
  const multi = inp.hasAttribute('data-multi');
  inp.removeAttribute('list');
  inp.setAttribute('autocomplete', 'off');
  inp.classList.add('ui-combo');
  const options = () => [...(document.getElementById(listId)?.querySelectorAll('option') || [])].map((o) => ({ v: o.value, n: o.label && o.label !== o.value ? o.label : '' }));
  const parts = () => inp.value.split(',').map((s) => s.trim());
  const query = () => (multi ? parts().pop() || '' : inp.value.trim()).toLowerCase().replace(/^[+#]/, '');
  const show = (all: boolean) => {
    const q = query();
    const taken = multi ? new Set(parts().slice(0, -1).map((s) => s.toLowerCase().replace(/^[+#]/, ''))) : new Set<string>();
    const items = options().filter(({ v }) => !taken.has(v.toLowerCase()) && (all && !multi || !q || v.toLowerCase().includes(q)));
    if (!items.length || (multi && items.length === 1 && items[0].v.toLowerCase() === q)) { if (pop?.anchor === inp) closePop(); return; }
    const hl = (v: string) => { const i = q ? v.toLowerCase().indexOf(q) : -1; return i < 0 ? esc(v) : esc(v.slice(0, i)) + '<b>' + esc(v.slice(i, i + q.length)) + '</b>' + esc(v.slice(i + q.length)); };
    const html = (multi ? `<div class="ui-hint">${q ? 'Etiquetas que coinciden' : 'Etiquetas existentes'} · <kbd>↓</kbd> <kbd>Enter</kbd></div>` : '') +
      items.map(({ v, n }, i) => `<div class="ui-opt ${!multi && v === inp.value ? 'sel' : ''} ${multi && q && i === 0 ? 'hl' : ''}" data-v="${esc(v)}">${ic(multi ? 'tag' : 'folder', multi ? 'tick on' : 'tick')}<span>${hl(v)}</span>${n ? `<span class="cnt">${esc(n)}</span>` : ''}</div>`).join('');
    const el = pop?.anchor === inp ? (pop.el.innerHTML = html, place(pop.el, inp, true), pop.el) : openPop(inp, 'ui-list', html);
    const pick = (o: HTMLElement) => {
      if (multi) {
        const ps = parts(); ps[ps.length - 1] = o.dataset.v!;
        inp.value = ps.filter(Boolean).join(', ') + ', ';
        closePop(); fire(inp, 'input', 'change');
        inp.focus(); inp.setSelectionRange(inp.value.length, inp.value.length);
        setTimeout(() => show(false), 0);
      } else { inp.value = o.dataset.v!; closePop(); fire(inp, 'input', 'change'); }
    };
    el.onmousedown = (e) => { const o = (e.target as HTMLElement).closest('.ui-opt') as HTMLElement; if (o) { e.preventDefault(); pick(o); } };
    pop!.onKey = listNav(el, pick);
  };
  inp.addEventListener('focus', () => show(true));
  inp.addEventListener('click', () => { if (pop?.anchor !== inp) show(true); });
  inp.addEventListener('input', (e) => { if ((e as any).isTrusted !== false) show(false); });
  inp.addEventListener('keydown', (e) => { if (e.key === 'ArrowDown' && pop?.anchor !== inp) { e.preventDefault(); show(true); } });
  inp.addEventListener('blur', () => setTimeout(() => { if (pop?.anchor === inp && !pop.el.matches(':hover') && document.activeElement !== inp) closePop(); }, 120));
}

/* ───────── <input type=date> ───────── */
function upgradeDate(inp: HTMLInputElement) {
  inp.dataset.ui = '1';
  const btn = document.createElement('button');
  btn.type = 'button'; btn.className = 'ui-select ui-date';
  if (inp.id) btn.dataset.for = inp.id;
  inp.after(btn);
  inp.type = 'hidden';
  const label = () => {
    const d = parseIso(inp.value);
    btn.innerHTML = `${ic('calendar', 'cal')}<span class="v ${d ? '' : 'ph'}">${d ? d.toLocaleDateString('es-CL', { weekday: 'short', day: '2-digit', month: 'short', year: 'numeric' }) : 'sin fecha'}</span>`;
  };
  label();
  hookValue(inp, label);
  let view = new Date();
  let focus: Date;
  const set = (v: string) => { inp.value = v; closePop(); fire(inp, 'input', 'change'); btn.focus(); };
  const render = (el: HTMLElement) => {
    const sel = inp.value, today = iso(new Date());
    const first = new Date(view.getFullYear(), view.getMonth(), 1);
    const start = new Date(first); start.setDate(1 - ((first.getDay() + 6) % 7));
    const cells: string[] = [];
    for (let i = 0; i < 42; i++) {
      const d = new Date(start); d.setDate(start.getDate() + i);
      const v = iso(d);
      cells.push(`<button type="button" class="d ${d.getMonth() !== view.getMonth() ? 'out' : ''} ${v === today ? 'today' : ''} ${v === sel ? 'sel' : ''} ${v === iso(focus) ? 'hl' : ''} ${d.getDay() % 6 === 0 ? 'we' : ''}" data-v="${v}">${d.getDate()}</button>`);
    }
    el.innerHTML = `<div class="cal-h"><button type="button" class="mini ghost" data-m="-1">${ic('chevL')}</button><span>${MONTHS[view.getMonth()]} ${view.getFullYear()}</span><button type="button" class="mini ghost" data-m="1">${ic('chevR')}</button></div>
      <div class="cal-g">${DOW.map((d) => `<span>${d}</span>`).join('')}${cells.join('')}</div>
      <div class="cal-f"><button type="button" class="mini" data-q="0">Hoy</button><button type="button" class="mini" data-q="1">Mañana</button><button type="button" class="mini" data-q="7">+1 sem</button><span class="sp"></span><button type="button" class="mini ghost" data-q="x">Borrar</button></div>`;
  };
  const open = () => {
    const d = parseIso(inp.value) || new Date();
    view = new Date(d.getFullYear(), d.getMonth(), 1); focus = d;
    const el = openPop(btn, 'ui-cal', '', { minWidth: false });
    render(el); place(el, btn, false);
    el.addEventListener('mousedown', (e) => e.preventDefault());
    el.addEventListener('click', (e) => {
      const t = (e.target as HTMLElement).closest('button') as HTMLElement; if (!t) return;
      if (t.dataset.v) set(t.dataset.v);
      else if (t.dataset.m) { view.setMonth(view.getMonth() + +t.dataset.m); render(el); }
      else if (t.dataset.q) { if (t.dataset.q === 'x') set(''); else { const x = new Date(); x.setDate(x.getDate() + +t.dataset.q); set(iso(x)); } }
    });
    pop!.onKey = (e) => {
      const step: Record<string, number> = { ArrowLeft: -1, ArrowRight: 1, ArrowUp: -7, ArrowDown: 7 };
      if (e.key in step) { focus.setDate(focus.getDate() + step[e.key]); }
      else if (e.key === 'PageUp' || e.key === 'PageDown') { focus.setMonth(focus.getMonth() + (e.key === 'PageUp' ? -1 : 1)); }
      else if (e.key === 'Enter') { set(iso(focus)); return true; }
      else return;
      view = new Date(focus.getFullYear(), focus.getMonth(), 1); render(el); return true;
    };
  };
  btn.addEventListener('click', () => (pop?.anchor === btn ? closePop() : open()));
  btn.addEventListener('keydown', (e) => { if (pop?.anchor !== btn && (e.key === 'ArrowDown' || e.key === ' ')) { e.preventDefault(); open(); } });
}

/* ───────── <input type=color> ───────── */
function upgradeColor(inp: HTMLInputElement) {
  inp.dataset.ui = '1';
  const btn = document.createElement('button');
  btn.type = 'button'; btn.className = 'ui-select ui-color';
  inp.after(btn);
  const initial = inp.value;
  inp.type = 'hidden'; inp.value = initial;
  const label = () => { btn.innerHTML = `<i style="background:${esc(inp.value)}"></i><span class="v">${esc(inp.value)}</span>`; };
  label(); hookValue(inp, label);
  const set = (v: string) => { inp.value = v; fire(inp, 'input', 'change'); };
  btn.addEventListener('click', () => {
    if (pop?.anchor === btn) return closePop();
    const el = openPop(btn, 'ui-colors', `<div class="sw">${PALETTE.map((c) => `<button type="button" data-c="${c}" style="--c:${c}" class="${c === inp.value ? 'sel' : ''}"></button>`).join('')}</div>
      <input type="text" class="hex" value="${esc(inp.value)}" maxlength="7" spellcheck="false">`, { minWidth: false });
    el.addEventListener('click', (e) => { const b = (e.target as HTMLElement).closest('[data-c]') as HTMLElement; if (b) { set(b.dataset.c!); closePop(); btn.focus(); } });
    const hex = el.querySelector<HTMLInputElement>('.hex')!;
    hex.addEventListener('input', () => { if (/^#[0-9a-f]{6}$/i.test(hex.value)) set(hex.value.toLowerCase()); });
    pop!.onKey = (e) => { if (e.key === 'Enter') { closePop(); btn.focus(); return true; } };
  });
}

/* ───────── tooltips (reemplazan title) ───────── */
let tip: HTMLDivElement | null = null, tipT = 0, tipFor: HTMLElement | null = null;
function hideTip() { clearTimeout(tipT); tip?.remove(); tip = null; tipFor = null; }
document.addEventListener('mouseover', (e) => {
  const el = (e.target as HTMLElement).closest?.('[title], [data-tip]') as HTMLElement | null;
  if (!el || el === tipFor) return;
  hideTip();
  if (el.hasAttribute('title')) { const t = el.getAttribute('title'); el.removeAttribute('title'); if (t) el.dataset.tip = t; }
  const text = el.dataset.tip; if (!text) return;
  tipFor = el;
  tipT = window.setTimeout(() => {
    if (tipFor !== el || !el.isConnected) return;
    tip = document.createElement('div'); tip.className = 'ui-tip'; tip.textContent = text; document.body.append(tip);
    const r = el.getBoundingClientRect(), w = tip.offsetWidth, h = tip.offsetHeight;
    const top = r.bottom + 6 + h > window.innerHeight ? r.top - h - 6 : r.bottom + 6;
    tip.style.top = `${top}px`; tip.style.left = `${Math.max(6, Math.min(r.left + r.width / 2 - w / 2, window.innerWidth - w - 6))}px`;
  }, 450);
});
document.addEventListener('mouseout', (e) => { if (tipFor && !tipFor.contains(e.relatedTarget as Node)) hideTip(); });
document.addEventListener('mousedown', hideTip, true);
document.addEventListener('keydown', hideTip, true);

/* ───────── activación automática ───────── */
function all<T extends Element>(root: ParentNode, sel: string): T[] {
  const list = [...root.querySelectorAll<T>(sel)];
  if (root instanceof Element && root.matches(sel)) list.unshift(root as unknown as T);
  return list;
}
export function upgrade(root: ParentNode = document) {
  all<HTMLSelectElement>(root, 'select:not([data-ui]):not([multiple]):not([data-native])').forEach(upgradeSelect);
  all<HTMLInputElement>(root, 'input[list]:not([data-ui])').forEach(upgradeCombo);
  all<HTMLInputElement>(root, 'input[type=date]:not([data-ui])').forEach(upgradeDate);
  all<HTMLInputElement>(root, 'input[type=color]:not([data-ui])').forEach(upgradeColor);
}
export function initWidgets() {
  upgrade();
  new MutationObserver((muts) => {
    for (const m of muts) for (const n of m.addedNodes) if (n.nodeType === 1) upgrade(n as Element);
    if (pop && !pop.anchor.isConnected) closePop();
    if (tipFor && !tipFor.isConnected) hideTip();
  }).observe(document.body, { childList: true, subtree: true });
}
