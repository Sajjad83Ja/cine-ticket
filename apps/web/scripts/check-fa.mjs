// Lightweight content guard (no deps): Persian user-facing strings must live in src/content/fa.ts only.
// Also verifies every ErrorCode from the frozen contract has a Persian message.
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('..', import.meta.url));
const src = join(root, 'src');
const contentFile = join(src, 'content', 'fa.ts');
const faText = readFileSync(contentFile, 'utf8');

let failures = 0;

// 1. Persian characters (Arabic block U+0600–U+06FF) outside src/content/fa.ts.
const persianRe = /[\u0600-\u06FF]/;
const walk = (dir) => {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) walk(p);
    else if (/\.(tsx?|css)$/.test(name) && p !== contentFile) {
      // allow the Arabic comma '،' only inside fa.ts; any Persian letter is a violation
      const text = readFileSync(p, 'utf8');
      const m = text.match(/[\u0600-\u06FF]/);
      if (m) {
        failures++;
        console.error(`✗ Persian text outside content file: ${relative(root, p)} (${JSON.stringify(m[0])})`);
      }
    }
  }
};
walk(src);

// 2. Every contract error code has a Persian message in fa.errors.
const codes = [
  'VALIDATION_ERROR', 'UNAUTHENTICATED', 'INVALID_CREDENTIALS', 'EMAIL_TAKEN', 'NOT_FOUND',
  'SEAT_TAKEN', 'HOLD_EXPIRED', 'HOLD_ALREADY_PAID', 'HOLD_LIMIT_EXCEEDED', 'PAYMENT_FAILED',
  'SHOWTIME_PAST', 'RATE_LIMITED', 'FORBIDDEN', 'INTERNAL_ERROR', 'NETWORK_ERROR', 'UNKNOWN',
];
for (const code of codes) {
  if (!new RegExp(`\\b${code}:`).test(faText)) {
    failures++;
    console.error(`✗ Missing Persian error copy for ${code}`);
  }
}

// 3. Ticket codes stay Latin — never wrap them in Persian digit formatting.
const apiText = readFileSync(join(src, 'lib', 'format.ts'), 'utf8');
if (/ticket_code\s*[^;]*fa(Int|Count|Pad)/.test(apiText)) {
  failures++;
  console.error('✗ Ticket code passed through Persian digit formatting in lib/format.ts');
}

if (failures) {
  console.error(`check-fa: ${failures} problem(s)`);
  process.exit(1);
}
console.log('check-fa: ok — all Persian copy lives in src/content/fa.ts and all error codes are mapped');
