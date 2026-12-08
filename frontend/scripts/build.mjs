import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const frontendRoot = path.resolve(__dirname, '..');
const publicDir = path.join(frontendRoot, 'public');
const distDir = path.join(frontendRoot, 'dist');

function escapeHtmlAttr(value) {
  return value
    .replace(/&/g, '&amp;')
    .replace(/"/g, '&quot;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

function normalizeApiOrigin(raw) {
  return (raw || '')
    .trim()
    .replace(/\/+$/, '')
    .replace(/\/api$/, '');
}

fs.rmSync(distDir, { recursive: true, force: true });
fs.mkdirSync(distDir, { recursive: true });
fs.cpSync(publicDir, distDir, { recursive: true });

const rawApiBase =
  process.env.VITE_API_BASE_URL ||
  process.env.NEXT_PUBLIC_API_URL ||
  process.env.REACT_APP_API_URL ||
  '';
const apiOrigin = normalizeApiOrigin(rawApiBase);

const indexPath = path.join(distDir, 'index.html');
if (fs.existsSync(indexPath) && apiOrigin) {
  const html = fs.readFileSync(indexPath, 'utf8');
  const metaTag = `  <meta name="securedoc-api-url" content="${escapeHtmlAttr(apiOrigin)}">\n</head>`;
  const updatedHtml = html.replace('</head>', metaTag);
  fs.writeFileSync(indexPath, updatedHtml, 'utf8');
}

console.log(
  `[BUILD] Output ready in ${distDir} (API origin: ${apiOrigin || 'same-origin /api'})`
);
