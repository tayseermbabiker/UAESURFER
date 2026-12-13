// Writes the latest ticker headline and What's On events straight into index.html,
// so Google (and visitors before JS runs) see real text instead of "Loading".
// Runs daily in the scrape workflow after travel-updates.json is exported.
// The browser scripts still refresh both blocks live on page load.
const fs = require('fs');
const path = require('path');
const { handler } = require('../netlify/functions/whats-on.js');

const ROOT = path.join(__dirname, '..');
const INDEX = path.join(ROOT, 'index.html');

function esc(s) {
  return String(s || '')
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function replaceBetween(html, name, inner) {
  const start = `<!-- PRERENDER:${name}:START -->`;
  const end = `<!-- PRERENDER:${name}:END -->`;
  const a = html.indexOf(start);
  const b = html.indexOf(end);
  if (a === -1 || b === -1 || b < a) throw new Error(`Markers for ${name} not found in index.html`);
  return html.slice(0, a + start.length) + '\n' + inner + '\n' + html.slice(b);
}

function tickerHtml() {
  const file = path.join(ROOT, 'travel-updates.json');
  const updates = (JSON.parse(fs.readFileSync(file, 'utf8')).updates || []);
  const first = updates[0];
  if (!first) {
    return '<span class="ticker-item ticker-fallback">Welcome to UAE Surfer — Your Local\'s Guide to the UAE</span>';
  }
  const tag = `<span class="ticker-tag">${esc(first.category || 'General')}</span> `;
  const text = esc(first.headline) + (first.source_name ? ' — ' + esc(first.source_name) : '');
  return first.id
    ? `<a href="/api/news?id=${esc(first.id)}" class="ticker-item">${tag}${text}</a>`
    : `<span class="ticker-item ticker-fallback">${tag}${text}</span>`;
}

function card(item, idx) {
  const d = new Date(item.pubDate);
  const date = isNaN(d) ? '' : d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'Asia/Dubai' });
  return `<div class="whats-on-card" data-wo-idx="${idx}">`
    + `<span class="whats-on-tag">${esc(item.category || 'UAE')}</span>`
    + `<h3>${esc(item.title)}</h3>`
    + `<p class="wo-desc">${esc(item.description)}</p>`
    + `<p class="wo-date">${date}</p></div>`;
}

async function whatsOnHtml() {
  const res = await handler();
  const data = JSON.parse(res.body);
  if (data.source !== 'live' || !data.items || data.items.length === 0) return null;
  const items = data.items;
  const cards = items.map(card).join('\n') + '\n' + items.map(card).join('\n'); // second copy = seamless loop
  // Embedded copy so the click-to-open details work even if the live refresh fails.
  const json = JSON.stringify(items).replace(/</g, '\\u003c');
  return { cards, json, count: items.length };
}

(async () => {
  let html = fs.readFileSync(INDEX, 'utf8');
  html = replaceBetween(html, 'TICKER', tickerHtml());

  const wo = await whatsOnHtml();
  if (wo) {
    html = replaceBetween(html, 'WHATSON', wo.cards);
    html = replaceBetween(html, 'WHATSON-DATA',
      `<script type="application/json" id="wo-prerendered">${wo.json}</script>`);
    console.log(`What's On: ${wo.count} live events written into index.html`);
  } else {
    console.log("What's On: live sources returned nothing, kept the previous events");
  }
  fs.writeFileSync(INDEX, html);
  console.log('Ticker headline written into index.html');
})().catch(err => { console.error('Prerender failed:', err); process.exit(1); });
