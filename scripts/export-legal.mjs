// Writes the Terms and Privacy Policy from config/legal.json (the text the
// app shows in Settings) to docs/terms.md and docs/privacy.md, for hosting
// at a public web address (Apple asks for the Privacy Policy's URL).
// Run: npm run legal:export   (tests check the docs are up to date with
// --check, which changes nothing and fails if a file is out of date)
//
// --site <dir> instead writes the public web pages (GitHub Pages, see
// .github/workflows/legal-pages.yml): <dir>/privacy/, <dir>/terms/ and an
// index linking both.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = new URL('..', import.meta.url);
const legal = JSON.parse(readFileSync(new URL('config/legal.json', root), 'utf8'));

export function toMarkdown(title, sections) {
  const contact = legal.supportEmail ? `\n\nContact: ${legal.supportEmail}` : '';
  return (
    [
      `# Win-Win ${title}`,
      '',
      `Effective ${legal.effectiveDate}`,
      '',
      ...sections.flatMap(s => [`## ${s.heading}`, '', s.body, '']),
    ]
      .join('\n')
      .trimEnd() +
    contact +
    '\n'
  );
}

export const outputs = {
  'docs/terms.md': toMarkdown('Terms and Conditions', legal.terms),
  'docs/privacy.md': toMarkdown('Privacy Policy', legal.privacy),
};

const escape = text => text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');

// Emails and web addresses in the text become links.
const linkify = html =>
  html
    .replace(/\b[\w.+-]+@[\w-]+(\.[\w-]+)+\b/g, m => `<a href="mailto:${m}">${m}</a>`)
    .replace(/\bhttps?:\/\/[^\s<]+[^\s<.,;:)]/g, m => `<a href="${m}">${m}</a>`);

// Blank lines separate paragraphs. A block of "- " lines is a list.
const paragraphs = body =>
  body
    .split(/\n\s*\n/)
    .map(block => {
      const lines = block.trim().split('\n');
      if (lines.every(line => line.startsWith('- '))) {
        return `<ul>\n${lines.map(line => `<li>${linkify(escape(line.slice(2)))}</li>`).join('\n')}\n</ul>`;
      }
      return `<p>${linkify(escape(block.trim())).replace(/\n/g, '<br>')}</p>`;
    })
    .join('\n');

function page(title, content) {
  return `<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${escape(title)}</title>
<style>
  body { font: 17px/1.55 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
         max-width: 42rem; margin: 0 auto; padding: 2rem 1.25rem 4rem; color: #1d1d1f; background: #fff; }
  h1 { font-size: 1.8rem; line-height: 1.2; margin: 0 0 .25rem; }
  h2 { font-size: 1.15rem; margin: 2rem 0 .5rem; }
  .meta { color: #6e6e73; margin: 0 0 2rem; }
  ul { padding-left: 1.25rem; }
  a { color: #0a66c2; }
  nav { margin-bottom: 2rem; font-size: .95rem; }
  @media (prefers-color-scheme: dark) {
    body { color: #f5f5f7; background: #111; } .meta { color: #a1a1a6; } a { color: #5aa9ff; }
  }
</style>
</head>
<body>
${content}
</body>
</html>
`;
}

function documentPage(title, sections) {
  return page(
    `Win-Win ${title}`,
    [
      '<nav><a href="../">Win-Win</a></nav>',
      `<h1>Win-Win ${escape(title)}</h1>`,
      `<p class="meta">Effective ${escape(legal.effectiveDate)}</p>`,
      ...sections.map(s => `<h2>${escape(s.heading)}</h2>\n${paragraphs(s.body)}`),
    ].join('\n'),
  );
}

export const sitePages = {
  'index.html': page(
    'Win-Win',
    [
      '<h1>Win-Win</h1>',
      '<p class="meta">Trade things with people near you.</p>',
      '<p><a href="privacy/">Privacy Policy</a></p>',
      '<p><a href="terms/">Terms and Conditions</a></p>',
      legal.supportEmail ? `<p>Support: ${linkify(escape(legal.supportEmail))}</p>` : '',
    ].join('\n'),
  ),
  'privacy/index.html': documentPage('Privacy Policy', legal.privacy),
  'terms/index.html': documentPage('Terms and Conditions', legal.terms),
};

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const siteAt = process.argv.indexOf('--site');
  if (siteAt !== -1) {
    const dir = process.argv[siteAt + 1] || '_site';
    for (const [path, html] of Object.entries(sitePages)) {
      mkdirSync(join(dir, path, '..'), { recursive: true });
      writeFileSync(join(dir, path), html);
      console.log(`wrote ${join(dir, path)}`);
    }
    process.exit(0);
  }
  const check = process.argv.includes('--check');
  let stale = false;
  for (const [path, text] of Object.entries(outputs)) {
    if (check) {
      let current = '';
      try {
        current = readFileSync(new URL(path, root), 'utf8');
      } catch {}
      if (current !== text) {
        stale = true;
        console.error(`${path} is out of date: run npm run legal:export`);
      }
    } else {
      writeFileSync(new URL(path, root), text);
      console.log(`wrote ${path}`);
    }
  }
  if (stale) process.exit(1);
}
