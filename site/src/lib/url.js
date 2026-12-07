// Prefix a site path with the deploy base (GitHub Pages may serve under /<repo>).
export const u = (p) => (import.meta.env.BASE_URL.replace(/\/$/, '') + p) || '/';
export const stripBase = (p) => p.replace(import.meta.env.BASE_URL.replace(/\/$/, ''), '') || '/';
