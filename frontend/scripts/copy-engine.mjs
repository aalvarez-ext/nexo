// Copia el motor Stockfish (lite, un hilo) a public/ para servirlo como Web Worker.
import { copyFileSync, mkdirSync } from 'node:fs';
const src = new URL('../node_modules/stockfish/bin/', import.meta.url);
const dst = new URL('../public/stockfish/', import.meta.url);
mkdirSync(dst, { recursive: true });
for (const f of ['stockfish-19-lite-single.js', 'stockfish-19-lite-single.wasm']) copyFileSync(new URL(f, src), new URL(f, dst));
copyFileSync(new URL('../node_modules/stockfish/Copying.txt', import.meta.url), new URL('LICENCIA-GPL3.txt', dst));
