// Carga perezosa de pdf.js con su worker empaquetado por Vite.
import * as pdfjs from 'pdfjs-dist';
import workerUrl from 'pdfjs-dist/build/pdf.worker.min.mjs?url';

pdfjs.GlobalWorkerOptions.workerSrc = workerUrl;
export { pdfjs };

export async function openPdf(url: string) {
  return pdfjs.getDocument({ url, disableAutoFetch: false, isEvalSupported: false }).promise;
}

/** Genera portada PNG (página 1) y número de páginas; los sube al backend. */
export async function makeCover(bookId: number): Promise<number> {
  const doc = await openPdf(`/api/books/${bookId}/file`);
  try {
    const page = await doc.getPage(1);
    const v0 = page.getViewport({ scale: 1 });
    const viewport = page.getViewport({ scale: 360 / v0.width });
    const canvas = document.createElement('canvas');
    canvas.width = Math.ceil(viewport.width); canvas.height = Math.ceil(viewport.height);
    const ctx = canvas.getContext('2d')!;
    await page.render({ canvasContext: ctx, canvas, viewport }).promise;
    const blob: Blob = await new Promise((r) => canvas.toBlob((b) => r(b!), 'image/png'));
    await fetch(`/api/books/${bookId}/cover`, { method: 'POST', body: blob, headers: { 'Content-Type': 'image/png' } });
    await fetch(`/api/books/${bookId}`, { method: 'PATCH', body: JSON.stringify({ pages: doc.numPages }), headers: { 'Content-Type': 'application/json' } });
    return doc.numPages;
  } finally { doc.destroy(); }
}
