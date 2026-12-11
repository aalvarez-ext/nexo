// Envoltorio UCI para Stockfish corriendo en un Web Worker.

export type Score = { cp?: number; mate?: number; depth: number; pv: string[] };
export type SearchResult = { best: string; score: Score | null };
type GoOpts = { depth?: number; movetime?: number; wtime?: number; btime?: number; winc?: number; binc?: number };

export class Engine {
  private w: Worker;
  private lines: ((l: string) => void)[] = [];
  private busy: Promise<unknown> = Promise.resolve();
  private searching = false;
  ready: Promise<void>;

  constructor(url = '/stockfish/stockfish-19-lite-single.js') {
    this.w = new Worker(url);
    this.w.onmessage = (e) => { const l = String(e.data); this.lines.slice().forEach((f) => f(l)); };
    this.ready = (async () => {
      await this.until('uci', (l) => l === 'uciok');
      await this.isReady();
    })();
  }

  private send(cmd: string) { this.w.postMessage(cmd); }
  private until(cmd: string, done: (l: string) => boolean, each?: (l: string) => void) {
    return new Promise<string>((resolve) => {
      const f = (l: string) => { each?.(l); if (done(l)) { this.lines = this.lines.filter((x) => x !== f); resolve(l); } };
      this.lines.push(f);
      this.send(cmd);
    });
  }
  isReady() { return this.until('isready', (l) => l === 'readyok'); }

  async setOption(name: string, value: string | number) { await this.ready; this.send(`setoption name ${name} value ${value}`); }

  /** Detiene la búsqueda en curso (si la hay). */
  stop() { if (this.searching) this.send('stop'); }

  /** Busca la mejor jugada en `fen`. Las búsquedas se encadenan; una nueva detiene la anterior. */
  go(fen: string, opts: GoOpts, onInfo?: (s: Score) => void): Promise<SearchResult> {
    this.stop();
    const run = this.busy.then(async () => {
      await this.ready;
      this.send('ucinewgame');
      this.send(`position fen ${fen}`);
      await this.isReady();
      let last: Score | null = null;
      const args = Object.entries(opts).filter(([, v]) => v != null).map(([k, v]) => `${k} ${Math.round(v as number)}`).join(' ');
      this.searching = true;
      const line = await this.until(`go ${args || 'depth 12'}`, (l) => l.startsWith('bestmove'), (l) => {
        if (!l.startsWith('info') || !l.includes(' pv ') || l.includes('multipv 2')) return;
        const depth = +(l.match(/ depth (\d+)/)?.[1] || 0);
        const cp = l.match(/ score cp (-?\d+)/), mate = l.match(/ score mate (-?\d+)/);
        last = { depth, cp: cp ? +cp[1] : undefined, mate: mate ? +mate[1] : undefined, pv: l.split(' pv ')[1].trim().split(' ') };
        onInfo?.(last);
      });
      this.searching = false;
      return { best: line.split(' ')[1], score: last };
    });
    this.busy = run.catch(() => {});
    return run;
  }

  destroy() { this.w.terminate(); }
}

/** Niveles de juego: Skill Level de Stockfish + profundidad/tiempo máximos. */
export const LEVELS = [
  { n: 1, name: 'Novato', skill: 0, depth: 1, movetime: 200 },
  { n: 2, name: 'Aprendiz', skill: 2, depth: 2, movetime: 300 },
  { n: 3, name: 'Casual', skill: 4, depth: 4, movetime: 400 },
  { n: 4, name: 'Club', skill: 6, depth: 6, movetime: 500 },
  { n: 5, name: 'Fuerte', skill: 9, depth: 8, movetime: 700 },
  { n: 6, name: 'Experto', skill: 12, depth: 10, movetime: 900 },
  { n: 7, name: 'Maestro', skill: 15, depth: 12, movetime: 1200 },
  { n: 8, name: 'Gran maestro', skill: 17, depth: 15, movetime: 1600 },
  { n: 9, name: 'Súper GM', skill: 19, depth: 18, movetime: 2200 },
  { n: 10, name: 'Máquina', skill: 20, depth: 24, movetime: 3000 },
];
