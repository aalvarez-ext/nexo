// Efectos visuales sobre el tablero: partículas, anillos, estelas y haces en un <canvas>.

type P = { x: number; y: number; vx: number; vy: number; life: number; max: number; size: number; color: string; kind: 'dot' | 'spark' | 'shard' };
type Ring = { x: number; y: number; r: number; max: number; life: number; dur: number; color: string; width: number };
type Trail = { x1: number; y1: number; x2: number; y2: number; life: number; dur: number; color: string };
type Beam = { x: number; w: number; life: number; dur: number; color: string };

export class Fx {
  private ctx: CanvasRenderingContext2D;
  private ps: P[] = [];
  private rings: Ring[] = [];
  private trails: Trail[] = [];
  private beams: Beam[] = [];
  private raf = 0;
  private last = 0;
  enabled = true;

  constructor(private canvas: HTMLCanvasElement) {
    this.ctx = canvas.getContext('2d')!;
    new ResizeObserver(() => this.resize()).observe(canvas);
    this.resize();
  }
  private resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2), r = this.canvas.getBoundingClientRect();
    this.canvas.width = Math.round(r.width * dpr); this.canvas.height = Math.round(r.height * dpr);
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }
  /** Centro de una casilla en píxeles CSS (col/fila de pantalla 0..7). */
  center(col: number, row: number) { const s = this.canvas.getBoundingClientRect().width / 8; return { x: (col + 0.5) * s, y: (row + 0.5) * s, s }; }

  burst(x: number, y: number, color: string, n = 36, speed = 4) {
    if (!this.enabled) return;
    for (let i = 0; i < n; i++) {
      const a = Math.random() * Math.PI * 2, v = (0.4 + Math.random()) * speed;
      const kind = i % 5 === 0 ? 'shard' : i % 2 ? 'spark' : 'dot';
      this.ps.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v - 0.6, life: 0, max: 40 + Math.random() * 40, size: 1 + Math.random() * 2.6, color, kind });
    }
    this.kick();
  }
  ring(x: number, y: number, color: string, max = 60, dur = 36, width = 2.5) {
    if (!this.enabled) return;
    this.rings.push({ x, y, r: 4, max, life: 0, dur, color, width }); this.kick();
  }
  trail(x1: number, y1: number, x2: number, y2: number, color: string, dur = 26) {
    if (!this.enabled) return;
    this.trails.push({ x1, y1, x2, y2, life: 0, dur, color }); this.kick();
  }
  beam(x: number, w: number, color: string, dur = 50) {
    if (!this.enabled) return;
    this.beams.push({ x, w, life: 0, dur, color }); this.kick();
  }
  /** Lluvia de partículas en todo el tablero (fin de partida). */
  storm(color: string, color2: string) {
    if (!this.enabled) return;
    const r = this.canvas.getBoundingClientRect();
    for (let i = 0; i < 6; i++) setTimeout(() => this.burst(Math.random() * r.width, Math.random() * r.height, i % 2 ? color : color2, 40, 5), i * 140);
  }

  private kick() { if (!this.raf) { this.last = performance.now(); this.raf = requestAnimationFrame((t) => this.frame(t)); } }
  private frame(t: number) {
    const k = Math.min(3, (t - this.last) / 16.67); this.last = t;
    const c = this.ctx, r = this.canvas.getBoundingClientRect();
    c.clearRect(0, 0, r.width, r.height);
    c.globalCompositeOperation = 'lighter';
    for (const b of this.beams) {
      b.life += k; const p = b.life / b.dur, a = Math.sin(Math.PI * Math.min(1, p));
      const g = c.createLinearGradient(b.x - b.w / 2, 0, b.x + b.w / 2, 0);
      g.addColorStop(0, 'transparent'); g.addColorStop(0.5, b.color); g.addColorStop(1, 'transparent');
      c.globalAlpha = a * 0.55; c.fillStyle = g; c.fillRect(b.x - b.w / 2, 0, b.w, r.height);
    }
    for (const tr of this.trails) {
      tr.life += k; const p = tr.life / tr.dur;
      const g = c.createLinearGradient(tr.x1, tr.y1, tr.x2, tr.y2);
      g.addColorStop(0, 'transparent'); g.addColorStop(1, tr.color);
      c.globalAlpha = Math.max(0, 1 - p); c.strokeStyle = g; c.lineCap = 'round';
      c.lineWidth = 10 * (1 - p) + 2; c.shadowBlur = 18; c.shadowColor = tr.color;
      c.beginPath(); c.moveTo(tr.x1, tr.y1); c.lineTo(tr.x2, tr.y2); c.stroke();
    }
    for (const rg of this.rings) {
      rg.life += k; const p = rg.life / rg.dur; rg.r = 4 + (rg.max - 4) * (1 - Math.pow(1 - p, 3));
      c.globalAlpha = Math.max(0, 1 - p); c.strokeStyle = rg.color; c.lineWidth = rg.width * (1 - p) + 0.5; c.shadowBlur = 14; c.shadowColor = rg.color;
      c.beginPath(); c.arc(rg.x, rg.y, rg.r, 0, Math.PI * 2); c.stroke();
    }
    for (const p of this.ps) {
      p.life += k; p.x += p.vx * k; p.y += p.vy * k; p.vy += 0.07 * k; p.vx *= 0.985; p.vy *= 0.985;
      const a = Math.max(0, 1 - p.life / p.max);
      c.globalAlpha = a; c.fillStyle = p.color; c.strokeStyle = p.color; c.shadowBlur = 10; c.shadowColor = p.color;
      if (p.kind === 'spark') { c.lineWidth = p.size * 0.7; c.beginPath(); c.moveTo(p.x, p.y); c.lineTo(p.x - p.vx * 3, p.y - p.vy * 3); c.stroke(); }
      else if (p.kind === 'shard') { c.save(); c.translate(p.x, p.y); c.rotate(p.life * 0.2); c.fillRect(-p.size * 1.6, -p.size * 0.5, p.size * 3.2, p.size); c.restore(); }
      else { c.beginPath(); c.arc(p.x, p.y, p.size * a + 0.3, 0, Math.PI * 2); c.fill(); }
    }
    c.globalAlpha = 1; c.shadowBlur = 0; c.globalCompositeOperation = 'source-over';
    this.ps = this.ps.filter((p) => p.life < p.max);
    this.rings = this.rings.filter((x) => x.life < x.dur);
    this.trails = this.trails.filter((x) => x.life < x.dur);
    this.beams = this.beams.filter((x) => x.life < x.dur);
    if (this.ps.length + this.rings.length + this.trails.length + this.beams.length) this.raf = requestAnimationFrame((tt) => this.frame(tt));
    else { this.raf = 0; c.clearRect(0, 0, r.width, r.height); }
  }
}
