// Piezas de ajedrez propias: trazo geométrico neón (viewBox 0 0 100 100).
// Blancas en cian, negras en magenta; el color viene de `currentColor`.

const BASE = '<path class="b" d="M22 88 H78 L74 79 H26 Z"/><path class="ln" d="M30 83.5 H70"/>';

const SHAPES: Record<string, string> = {
  p: `<path class="f" d="M37 79 L42 58 H58 L63 79 Z"/><path class="ln" d="M39 58 H61"/><circle class="f" cx="50" cy="43" r="12"/><circle class="core" cx="50" cy="43" r="4"/>`,
  r: `<path class="f" d="M32 79 L35 42 H65 L68 79 Z"/><path class="f" d="M29 42 V22 H38.5 V30 H46 V22 H54 V30 H61.5 V22 H71 V42 Z"/><path class="ln" d="M35.5 52 H64.5 M34.5 66 H65.5"/><rect class="core" x="46" y="56" width="8" height="6"/>`,
  n: `<path class="f" d="M33 79 L37 64 C33 61 27 58 24 54 L23 47 C28 41 33 37 37 33 L39 17 L47 27 C51 24 56 23 60 24 C70 28 76 40 74 56 L71 79 Z"/><path class="ln" d="M24 54 L38 53 M53 29 L62 40 M60 27 L69 42"/><circle class="core" cx="40" cy="39" r="3"/>`,
  b: `<path class="f" d="M38 79 L42 64 H58 L62 79 Z"/><path class="f" d="M50 17 C65 30 67 48 58 63 H42 C33 48 35 30 50 17 Z"/><path class="ln" d="M56 30 L45 44 M40 63 H60"/><circle class="f" cx="50" cy="11" r="4.5"/><circle class="core" cx="50" cy="50" r="3"/>`,
  q: `<path class="f" d="M35 79 L39 58 H61 L65 79 Z"/><path class="f" d="M31 58 L25 27 L38 43 L44 21 L50 40 L56 21 L62 43 L75 27 L69 58 Z"/><path class="ln" d="M33 51 H67"/><circle class="f" cx="25" cy="23" r="3.6"/><circle class="f" cx="44" cy="17" r="3.6"/><circle class="f" cx="56" cy="17" r="3.6"/><circle class="f" cx="75" cy="23" r="3.6"/><circle class="core" cx="50" cy="66" r="3"/>`,
  k: `<path class="f" d="M35 79 L39 60 H61 L65 79 Z"/><path class="f" d="M32 60 C24 44 34 30 50 37 C66 30 76 44 68 60 Z"/><path class="x" d="M50 37 V11 M41 19 H59"/><path class="ln" d="M36 52 H64"/><circle class="core" cx="50" cy="68" r="3"/>`,
};

export function pieceSvg(type: string) {
  return `<svg viewBox="0 0 100 100" aria-hidden="true">${SHAPES[type]}${BASE}</svg>`;
}

export const PIECE_NAMES: Record<string, string> = { p: 'peón', n: 'caballo', b: 'alfil', r: 'torre', q: 'dama', k: 'rey' };
export const PIECE_VALUE: Record<string, number> = { p: 1, n: 3, b: 3, r: 5, q: 9, k: 0 };
