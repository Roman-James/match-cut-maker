'use strict';
const $ = (id) => document.getElementById(id);
const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
const img = (id, kind) => `img/${id}/${kind}`;
const live = {}, seq = { size: [1440, 1080], list: [], at: new Map() };
let items = { items: [], pending: 0, skipped: {}, dropped: [], groups: [] }, current = null, ws, held = null;

// Verbinding -----------------------------------------------------------------------------
const send = (what, v, more) => ws && ws.readyState === 1 && ws.send(JSON.stringify({ do: what, v, ...more }));
const on = {
  live(d) { Object.assign(live, d); if (d.lang) speak(d.lang); showLive(); if (d.lang) trim(); },
  items(d) { items = d; showItems(); },
  sequence(d) {
    seq.size = d.size; seq.list = d.list; seq.at = new Map(d.list.map((s, i) => [s.id, i]));
    showStrip(); fitCanvas(); preload(); draw();
  },
  cut(d) { current = d; mark(); draw(); preload(); },
};
function connect() {
  ws = new WebSocket(location.href.replace(/^http/, 'ws').replace(/[^/]*$/, 'ws'));
  ws.onmessage = (e) => { const m = JSON.parse(e.data); on[m.kind]?.(m.data); };
  ws.onclose = () => setTimeout(connect, 500);
}

// Schermen -------------------------------------------------------------------------------
function tab(name) {
  for (const b of document.querySelectorAll('nav button')) b.dataset.tab === name ? b.setAttribute('aria-current', 'page') : b.removeAttribute('aria-current');
  $('beelden').hidden = name !== 'beelden'; $('live').hidden = name !== 'live';
  if (name === 'live') { fitCanvas(); draw(); mark(); } else trim();
}
document.querySelectorAll('nav button').forEach((b) => { b.onclick = () => tab(b.dataset.tab); });

// Beelden --------------------------------------------------------------------------------
const tiles = new Map(), sections = new Map(), opened = new Set();
const plural = (n, one, many) => tr(`${n} ${n === 1 ? one : many}`);
function section(key) {
  let s = sections.get(key);
  if (s) return s;
  const box = el('input', { type: 'checkbox' }), title = el('h3'), info = el('span', { className: 'grey' }), more = el('button', { type: 'button', className: 'link' }), wrap = el('div', { className: 'tiles' });
  const shape = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), path = document.createElementNS('http://www.w3.org/2000/svg', 'polygon');
  shape.setAttribute('viewBox', '-52 -52 104 104'); shape.setAttribute('aria-hidden', 'true'); shape.append(path);
  s = { box, title, info, more, wrap, shape, path, ids: '', b: el('section', {}, el('div', { className: 'group' }, el('label', { className: 'check' }, box, shape, title), info, more), wrap) };
  box.onchange = () => send('group', box.checked, { id: key });
  more.onclick = () => { opened.has(key) ? opened.delete(key) : opened.add(key); trim(); };
  sections.set(key, s);
  return s;
}
function trim() {                       // dichte groepen tonen één rij, zodat je alle groepen in één blik ziet
  const first = sections.values().next().value;
  if (!first || $('beelden').hidden) return;
  const cols = getComputedStyle(first.wrap).gridTemplateColumns.split(' ').length;
  for (const [key, s] of sections) {
    const all = [...s.wrap.children], open = sections.size === 1 || opened.has(key);
    all.forEach((b, i) => { b.hidden = !open && i >= cols; });
    s.more.hidden = sections.size === 1 || all.length <= cols;
    s.more.textContent = tr(open ? 'Toon één rij' : `Toon alle ${all.length}`);
  }
}
function showItems() {
  const { pending, skipped, groups } = items, out = new Set(items.dropped), grid = $('grid'), seen = new Set();
  let chosen = 0, ready = 0;
  for (const [id, name, isOn, state, match, clear] of items.items) {
    seen.add(id);
    let t = tiles.get(id);
    if (!t) {
      const label = el('span', { textContent: name, title: name }), pct = el('i'), word = el('b');
      t = { b: el('button', { type: 'button', className: 'pick' }, el('div', { className: 'wait' }), el('span', {}, label, pct, word)), word, pct };
      t.b.onclick = () => { if (t.state === 'klaar') send('on', !t.on, { id }); };
      tiles.set(id, t);
    }
    if (state === 'klaar' && t.state !== 'klaar') t.b.firstChild.replaceWith(el('img', { src: img(id, 't'), alt: '', loading: 'lazy', width: 160, height: 120 }));
    t.state = state; t.on = isOn; t.match = match; t.clear = clear;
    const done = state === 'klaar', misfit = isOn && done && out.has(id);
    t.pct.textContent = !done ? '' : !clear ? tr('onduidelijk') : match == null ? '' : `${match}%`;
    t.word.textContent = tr(!done ? 'wacht' : misfit ? 'kan niet' : isOn ? 'aan' : 'uit');
    t.b.setAttribute('aria-pressed', isOn && !misfit && done);
    t.b.classList.toggle('out', misfit);
    t.b.title = tr(misfit ? live.mirror ? 'Dit beeld kan niet in het gekozen formaat.' : 'Dit beeld zou zwarte randen geven of te ver ingezoomd worden.' : !done ? '' : !clear ? 'De app kon hier geen duidelijke vorm in vinden.' : match == null ? '' : `De vorm is voor ${match}% gelijk aan het voorbeeld van de groep.`);
    if (done) ready++;
    if (isOn && done) chosen++;
  }
  for (const [id, t] of tiles) if (!seen.has(id)) { t.b.remove(); tiles.delete(id); }

  const left = new Set(seen), plan = [];
  groups.forEach((g, n) => {
    const ids = g.ids.filter((id) => seen.has(id)).sort((x, y) => out.has(x) - out.has(y));   // wat niet in beeld kan achteraan
    ids.forEach((id) => left.delete(id));
    if (ids.length) plan.push({ key: g.id, g, ids, title: tr(`Groep ${n + 1}${g.word && `, ${g.word}`}`) });
  });
  const busy = [...left].filter((id) => tiles.get(id).state !== 'klaar'), loose = [...left].filter((id) => tiles.get(id).state === 'klaar').sort((x, y) => (tiles.get(y).clear - tiles.get(x).clear) || (tiles.get(y).match - tiles.get(x).match));
  if (loose.length) plan.push({ key: 'los', ids: loose, title: tr(pending ? 'Nog niet ingedeeld' : 'Past niet goed') });
  if (busy.length) plan.push({ key: 'bezig', ids: busy, title: tr('Wordt bekeken') });
  const keys = plan.map((q) => q.key), focus = document.activeElement?.closest?.('.pick,.group'), top = grid.scrollTop;
  let moved = false;
  for (const [key, s] of sections) if (!keys.includes(key)) { s.b.remove(); sections.delete(key); moved = true; }
  for (const q of plan) {
    const s = section(q.key), ids = q.ids.join(), n = q.ids.filter((id) => tiles.get(id).on && !out.has(id)).length;
    s.title.textContent = q.title;
    s.info.textContent = `${plural(q.ids.length, 'beeld', 'beelden')}, ${tr(`${n} aan`)}` + (q.key === 'los' && !pending ? `. ${tr('Klik op een beeld om het toch te gebruiken.')}` : '');
    s.box.hidden = !q.g; s.shape.style.display = q.g ? '' : 'none';
    if (q.g) { s.box.checked = q.g.on; s.box.disabled = !!pending; s.box.setAttribute('aria-label', `${q.title}, ${tr('gebruiken')}`); s.path.setAttribute('points', q.g.outline.join(' ')); }
    s.b.classList.toggle('off', q.g ? !q.g.on : true);
    if (s.ids !== ids) { s.wrap.replaceChildren(...q.ids.map((id) => tiles.get(id).b)); s.ids = ids; moved = true; }
  }
  if ([...grid.children].some((c, i) => c !== sections.get(keys[i])?.b) || grid.children.length !== keys.length) { grid.replaceChildren(...keys.map((k) => sections.get(k).b)); moved = true; }
  if (moved) {
    const order = keys.map((k) => [k, sections.get(k)]); sections.clear(); order.forEach(([k, s]) => sections.set(k, s));
    trim(); grid.scrollTop = top;
    if (focus?.isConnected && focus !== document.activeElement && focus.matches('.pick')) focus.focus({ preventScroll: true });
  }
  $('limitX').textContent = pending || !ready ? tr('Beelden met dezelfde vorm komen bij elkaar te staan.')
    : !groups.length ? tr('Geen groepen bij deze stand. Zet de schuif losser.')
      : `${plural(groups.length, 'groep', 'groepen')}. ${loose.length ? plural(loose.length, 'beeld past niet goed en staat uit.', 'beelden passen niet goed en staan uit.') : tr('Alle beelden passen.')}`;
  const total = items.items.length, fits = chosen - out.size;
  $('empty').hidden = total > 0;
  $('busy').hidden = !pending;
  if (pending) {
    $('busy').querySelector('span').textContent = tr(`Vormen zoeken: ${ready} van ${total}`);
    $('busy').querySelector('i').style.width = `${total ? 100 * ready / total : 0}%`;
  }
  $('count').textContent = tr(`${chosen} van ${total} beelden gekozen`);
  const why = ['dubbel', 'te klein', 'onleesbaar'].map((w, i) => { const n = skipped[['dubbel', 'klein', 'fout'][i]]; return n && tr(`${n} ${w}`); }).filter(Boolean);
  $('skipped').textContent = why.length ? `${tr('Overgeslagen:')} ${why.join(', ')}.` : '';
  const m = $('misfit'); m.hidden = pending || !out.size;
  if (!m.hidden) {
    m.replaceChildren(`${live.mirror ? plural(out.size, 'gekozen beeld kan niet in dit formaat, ook niet met gespiegelde randen.', 'gekozen beelden kunnen niet in dit formaat, ook niet met gespiegelde randen.') : plural(out.size, 'gekozen beeld kan niet zonder zwarte randen.', 'gekozen beelden kunnen niet zonder zwarte randen.')} `);
    if (!live.mirror) m.append(el('button', { type: 'button', className: 'link', textContent: tr('Randen spiegelen'), onclick: () => send('mirror', true) }));
  }
  showNoimg();
  $('make').disabled = pending || fits < 2;
  for (const id of ['none', 'clear']) $(id).disabled = !total;
  for (const id of ['all', 'best']) $(id).disabled = pending || !groups.length;
}
$('folder').onclick = () => send('folder');
$('all').onclick = () => send('all', true);
$('none').onclick = () => send('all', false);
$('best').onclick = () => send('best');
$('clear').onclick = () => send('clear');
$('make').onclick = () => { tab('live'); send('play', true); };
$('webform').onsubmit = (e) => { e.preventDefault(); live.web ? send('web_stop') : send('web', $('url').value); };
for (const [n, f] of [['dragover', true], ['dragleave', false], ['drop', false]]) document.addEventListener(n, (e) => { if (!held) { e.preventDefault(); document.body.classList.toggle('drop', f); } });

// Live bediening ---------------------------------------------------------------------------
function showLive() {
  const l = live, set = (id, v) => { if (document.activeElement !== $(id) || !dragging) $(id).value = v; };
  set('tempo', l.tempo); set('align', l.align); set('balance', l.balance); set('dim', l.dim); set('limit', l.limit);
  labels();
  $('mirror').checked = l.mirror; $('share').checked = l.share; $('window').checked = l.window;
  $('mirrorL').textContent = tr(l.mirror ? 'Aan. Lege randen worden gevuld met het gespiegelde beeld.' : 'Uit. Beelden die zwarte randen zouden geven, vallen af.');
  $('shareN').textContent = l.share_name;
  $('shareL').textContent = l.share_error ? `${l.share_name} ${tr('werkt niet:')} ${tr(l.share_error)}` : tr(l.share ? 'Zendt uit als MatchCut. Kies die naam in TouchDesigner of Resolume.' : 'Uit. Andere programma’s ontvangen nu geen beeld.');
  $('shareL').className = l.share_error ? 'warn' : 'grey';
  $('play').textContent = tr(l.play ? 'Pauze' : 'Afspelen');
  $('rec').setAttribute('aria-pressed', !!l.recording); $('rec').lastChild.textContent = tr(l.recording ? 'Stop en bewaar video' : 'Video opnemen');
  $('rec').disabled = l.saving; for (const id of ['size', 'ownW', 'ownH', 'ownGo']) $(id).disabled = l.recording || l.saving;
  const r = $('recL'); r.className = l.record_error ? 'warn' : '';
  r.replaceChildren(l.record_error ? `${tr('Opnemen mislukt:')} ${tr(l.record_error)}` : l.saving ? tr('Video bewaren...') : '');
  if (l.saved && !l.record_error) r.append(`${tr('Bewaard als')} ${l.saved.split(/[\\/]/).pop()}. `, el('button', { type: 'button', className: 'link', textContent: tr('Toon in map'), onclick: () => send('reveal') }));
  $('webgo').textContent = tr(l.web ? 'Stoppen' : 'Beelden ophalen');
  const w = $('webstate'); w.hidden = !l.web && !l.web_error; w.textContent = tr(l.web || l.web_error || ''); w.className = l.web ? '' : 'warn';
  $('fatal').hidden = !l.fatal; $('fatal').textContent = tr(l.fatal || '');
  $('full').textContent = tr(l.full ? 'Venster (F11)' : 'Volledig scherm (F11)');
  $('dark').textContent = tr(l.dark ? 'Witte versie' : 'Zwarte versie'); document.documentElement.classList.toggle('donker', !!l.dark);
  showSizes();
  if (items.items.length) showItems();
  draw();
}
// Formaten, met waar ze meestal voor gebruikt worden
const SIZES = {
  Breedbeeld: [[1280, 720, 'HD, oudere laptop'], [1920, 1080, 'Resolume, YouTube'], [2560, 1440, 'QHD-monitor'], [3840, 2160, '4K-scherm, YouTube'], [4096, 2160, 'bioscoop, DCI 4K']],
  'Beamer en 4:3': [[1024, 768, 'oude beamer, XGA'], [1280, 800, 'beamer, WXGA'], [1440, 1080, 'oude tv, 4:3'], [1920, 1200, 'grote beamer, WUXGA']],
  'Extra breed': [[2560, 1080, 'ultrawide monitor'], [3840, 1080, '2 beamers, led-wand'], [5760, 1080, '3 beamers, led-wand']],
  'Staand en vierkant': [[1080, 1920, 'Reels, TikTok'], [1080, 1350, 'Instagram-post'], [1080, 1080, 'Instagram, led-kubus']],
};
let own = false, sizesFor = '';
function showSizes() {
  const box = $('size'), [w, h] = live.size, key = `${w}x${h}`;
  if (sizesFor !== live.lang) {
    sizesFor = live.lang;
    box.replaceChildren(...Object.entries(SIZES).map(([name, list]) => el('optgroup', { label: tr(name) }, ...list.map(([a, b, use]) => el('option', { value: `${a}x${b}`, textContent: `${a} x ${b} (${tr(use)})` })))), el('option', { value: 'eigen', textContent: tr('Eigen formaat...') }));
  }
  const known = Object.values(SIZES).flat().some(([a, b]) => a === w && b === h);
  if (!known) own = true;
  box.value = own ? 'eigen' : key;
  $('own').hidden = !own;
  if (own && ![$('ownW'), $('ownH')].includes(document.activeElement)) { $('ownW').value = w; $('ownH').value = h; }
  $('sizeL').textContent = own ? `${tr('Nu')} ${w} x ${h}. ${tr('Kies 240 tot 7680, in even getallen.')}` : tr('Altijd 60 beelden per seconde.');
}
let dragging = false;
function labels() {
  const t = +$('tempo').value;
  $('tempoL').textContent = `${plural(t, 'cut per seconde', 'cuts per seconde')}`;
  $('alignL').textContent = `${$('align').value}%`;
  $('dimL').textContent = `${$('dim').value}%`; $('limitL').textContent = `${$('limit').value}%`;
  const b = +$('balance').value;
  $('balanceL').textContent = tr(b < 35 ? 'vorm' : b > 65 ? 'compositie' : 'allebei');
  $('balanceX').textContent = tr(b < 35 ? 'Na elk beeld komt het beeld met de meest gelijke omtrek, zoals rond na rond.'
    : b > 65 ? 'Na elk beeld komt het beeld met licht, donker en lijnen op dezelfde plek.'
      : 'Omtrek en de verdeling van licht, donker en lijnen tellen allebei mee.');
}
for (const id of ['tempo', 'align', 'dim', 'limit', 'balance']) {
  $(id).onpointerdown = () => { dragging = true; }; $(id).onpointerup = () => { dragging = false; };
  $(id).oninput = () => { live[id] = +$(id).value; labels(); send(id, live[id]); draw(); };
}
for (const id of ['mirror', 'share', 'window']) $(id).onchange = () => send(id, $(id).checked);
$('size').onchange = () => {
  own = $('size').value === 'eigen';
  if (own) { [$('ownW').value, $('ownH').value] = live.size; showSizes(); $('ownW').select(); } else send('size', $('size').value.split('x').map(Number));
};
$('ownGo').onclick = () => { const v = [+$('ownW').value, +$('ownH').value]; if (v[0] && v[1]) send('size', v); };
for (const id of ['ownW', 'ownH']) $(id).onkeydown = (e) => { if (e.key === 'Enter') $('ownGo').click(); };
$('dark').onclick = () => send('dark', !live.dark);
$('lang').onclick = () => send('lang', live.lang === 'en' ? 'nl' : 'en');
$('play').onclick = () => send('play', !live.play);
$('prev').onclick = () => send('step', -1);
$('next').onclick = () => send('step', 1);
$('outline').onchange = draw;
$('rec').onclick = () => send('record', !live.recording);
$('full').onclick = () => send('fullscreen');
document.addEventListener('keydown', (e) => {
  if (e.key === 'F11') { e.preventDefault(); if (!e.repeat) send('fullscreen'); return; }
  if (e.key === 'Escape' && live.full) { send('fullscreen', false); return; }
  const typing = e.target.tagName === 'SELECT' || (e.target.tagName === 'INPUT' && /^(text|number)$/.test(e.target.type));
  if (!typing && !e.ctrlKey && !e.altKey && !e.metaKey && (e.key === '1' || e.key === '2')) { tab(e.key === '1' ? 'beelden' : 'live'); return; }
  if ($('live').hidden || e.altKey || e.ctrlKey || e.metaKey || /^(INPUT|SELECT|BUTTON)$/.test(e.target.tagName)) return;
  if (e.key === ' ') { e.preventDefault(); send('play', !live.play); }
  if (e.key === 'ArrowLeft') send('step', -1);
  if (e.key === 'ArrowRight') send('step', 1);
});

// Volgorde ---------------------------------------------------------------------------------
const rows = new Map();
function showStrip() {
  const box = $('strip'), keep = new Set();
  for (const s of seq.list) {
    keep.add(s.id);
    let b = rows.get(s.id);
    if (!b) {
      b = el('button', { type: 'button', draggable: true }, el('img', { src: img(s.id, 't'), alt: '', loading: 'lazy', width: 80, height: 60 }), el('span', { textContent: s.name, title: s.name }));
      b.dataset.id = s.id;
      b.onclick = () => send('go', s.id);
      rows.set(s.id, b);
    }
  }
  for (const [id, b] of rows) if (!keep.has(id)) { b.remove(); rows.delete(id); }
  const focus = document.activeElement?.dataset?.id;
  box.replaceChildren(...seq.list.map((s) => rows.get(s.id)));
  if (focus && rows.has(focus)) rows.get(focus).focus();
  showNoimg();
  for (const id of ['play', 'prev', 'next']) $(id).disabled = seq.list.length < 2;
  mark();
}
function showNoimg() {                   // leg uit waarom er niets te zien is
  const p = $('noimg'), chosen = items.items.some((i) => i[2]), mirror = chosen && items.dropped.length && !live.mirror;
  p.hidden = seq.list.length > 0;
  const say = el('span', { textContent: tr(mirror ? 'Geen enkel beeld vult dit formaat zonder zwarte randen.' : chosen && items.dropped.length ? 'Geen enkel beeld kan in dit formaat.' : 'Kies eerst beelden op het scherm Beelden.') });
  if (mirror) say.append(el('br'), el('button', { type: 'button', className: 'link', style: 'color:#ff9a47', textContent: tr('Randen spiegelen'), onclick: () => send('mirror', true) }));
  p.replaceChildren(say);
}
function mark() {
  for (const [id, b] of rows) if ((b.getAttribute('aria-pressed') === 'true') !== (id === current)) b.setAttribute('aria-pressed', id === current);
  const b = rows.get(current), box = $('strip');
  if (b && !held && !box.matches(':hover') && !box.contains(document.activeElement)) {
    const y = b.offsetTop, h = b.offsetHeight;
    if (y < box.scrollTop || y + h > box.scrollTop + box.clientHeight) box.scrollTop = y - box.clientHeight / 2 + h / 2;
  }
}
function move(id, to) {
  const ids = seq.list.map((s) => s.id), from = ids.indexOf(id);
  if (from < 0 || to < 0 || to > ids.length) return;
  ids.splice(from, 1); ids.splice(to > from ? to - 1 : to, 0, id);
  send('order', ids);
}
const strip = $('strip'), clearMarks = () => strip.querySelectorAll('.above,.below').forEach((b) => b.classList.remove('above', 'below'));
strip.ondragstart = (e) => { held = e.target.closest('button')?.dataset.id; e.dataTransfer.effectAllowed = 'move'; e.dataTransfer.setData('text/plain', ''); };
strip.ondragend = () => { held = null; clearMarks(); };
const spot = (e) => { const b = e.target.closest('button'); if (!b) return null; const r = b.getBoundingClientRect(), after = strip.classList.contains('wide') ? e.clientX > r.left + r.width / 2 : e.clientY > r.top + r.height / 2; return { b, after }; };
strip.ondragover = (e) => { if (!held) return; e.preventDefault(); clearMarks(); const s = spot(e); if (s) s.b.classList.add(s.after ? 'below' : 'above'); };
strip.ondrop = (e) => { if (!held) return; e.preventDefault(); const s = spot(e); if (s) move(held, seq.at.get(s.b.dataset.id) + (s.after ? 1 : 0)); };
strip.onkeydown = (e) => {
  const id = e.target.dataset?.id, i = seq.at.get(id);
  if (e.key === 'ArrowUp' || e.key === 'ArrowDown') {
    e.preventDefault();
    const d = e.key === 'ArrowUp' ? -1 : 1;
    if (e.altKey) move(id, d < 0 ? i - 1 : i + 2); else rows.get(seq.list[i + d]?.id)?.focus();
  }
};

// Voorbeeld van het live beeld ---------------------------------------------------------------
const view = $('view'), ctx = view.getContext('2d', { alpha: false }), bitmaps = new Map(), loading = new Set();
function fitCanvas() {
  if ($('live').hidden) return;
  const [W, H] = seq.size, u = parseFloat(getComputedStyle($('strip').previousElementSibling).fontSize) / 15;
  const box = $('frame'), screen = box.parentElement, narrow = matchMedia('(max-width:1000px)').matches;
  let w, h;
  if (narrow) {
    screen.style.width = '';
    h = Math.min(box.clientWidth * H / W, innerHeight * 0.7); w = h * W / H;
  } else {                              // zo groot als past, met ruimte voor de volgorde en de knoppen ernaast
    const room = $('live').clientWidth - (48 + 284 + 64 + 230) * u;
    const row = box.nextElementSibling, high = screen.clientHeight - screen.firstElementChild.offsetHeight - 12 * u - row.offsetHeight - 14 * u;
    h = Math.min(high, room * H / W); w = h * W / H;
    screen.style.width = `${Math.max(w, 470 * u)}px`;
  }
  const dpr = Math.min(devicePixelRatio || 1, 2);
  view.style.width = `${w}px`; view.style.height = `${h}px`;
  const pw = Math.max(1, Math.round(w * dpr)), ph = Math.max(1, Math.round(h * dpr));
  if (view.width !== pw || view.height !== ph) { view.width = pw; view.height = ph; }
  const s = $('strip'), wide = !narrow && s.clientWidth >= 320 * u, n = Math.max(1, seq.list.length);
  let cols = 1;
  if (wide) {                           // tegels zo groot als kan terwijl alles nog in beeld past
    const most = Math.floor(s.clientWidth / (140 * u));
    for (cols = 2; cols < most; cols++) if (Math.ceil(n / cols) * ((s.clientWidth / cols - 14 * u) * 0.75 + 36 * u) <= s.clientHeight) break;
  }
  s.style.setProperty('--cols', cols);
  s.classList.toggle('wide', wide);
}
addEventListener('resize', () => { fitCanvas(); draw(); trim(); });
async function load(id) {
  if (bitmaps.has(id)) { const b = bitmaps.get(id); bitmaps.delete(id); bitmaps.set(id, b); return; }
  if (loading.has(id)) return;
  loading.add(id);
  try {
    const get = async (kind) => createImageBitmap(await (await fetch(img(id, kind))).blob());
    const [photo, dark] = await Promise.all([get('p'), get('m')]);
    bitmaps.set(id, { photo, dark });
    if (id === current) draw();
    const n = seq.list.length, at = seq.at.get(current) ?? 0;
    for (const old of bitmaps.keys()) {
      if (bitmaps.size <= 48) break;
      const i = seq.at.get(old);
      if (i === undefined || (i - at + n) % n > 24) { const b = bitmaps.get(old); b.photo.close(); b.dark.close(); bitmaps.delete(old); }
    }
  } catch { /* beeld is intussen weg */ } finally { loading.delete(id); }
}
function preload() {
  const n = seq.list.length, at = seq.at.get(current) ?? 0;
  for (let i = 0; i < Math.min(n, 24); i++) load(seq.list[(at + i) % n].id);
}
function draw() {
  if ($('live').hidden) return;
  const s = seq.list[seq.at.get(current)], b = bitmaps.get(current);
  if (!s) { ctx.setTransform(1, 0, 0, 1, 0, 0); ctx.fillStyle = '#000'; ctx.fillRect(0, 0, view.width, view.height); return; }
  if (!b) return;                       // vorige beeld blijft even staan
  const a = (live.align ?? 100) / 100, m = [0, 1].map((r) => [0, 1, 2].map((c) => s.origin[r][c] * (1 - a) + s.exact[r][c] * a));
  const [[p, q, x], [t, u, y]] = m, det = p * u - q * t, k = view.width / seq.size[0];
  const f = [u / det * k, -t / det * k, -q / det * k, p / det * k, (q * y - u * x) / det * k, (t * x - p * y) / det * k];
  ctx.setTransform(...f);
  ctx.imageSmoothingQuality = 'high';
  if (live.mirror) {
    for (const i of [-1, 0, 1]) for (const j of [-1, 0, 1]) if (i || j) {
      ctx.save(); ctx.translate(i ? (i < 0 ? 0 : 2 * s.w) : 0, j ? (j < 0 ? 0 : 2 * s.h) : 0); ctx.scale(i ? -1 : 1, j ? -1 : 1); ctx.drawImage(b.photo, 0, 0, s.w, s.h); ctx.restore();
    }
  }
  ctx.drawImage(b.photo, 0, 0, s.w, s.h);
  if (live.dim) {                       // zelfde bewerking als in het live beeld: alles om de vorm donkerder
    ctx.globalAlpha = live.dim / 100;
    ctx.drawImage(b.dark, 0, 0, s.w, s.h);
    ctx.fillStyle = '#000'; ctx.beginPath(); ctx.rect(-2 * s.w, -2 * s.h, 5 * s.w, 5 * s.h); ctx.rect(0, 0, s.w, s.h); ctx.fill('evenodd');
    ctx.globalAlpha = 1;
  }
  if ($('outline').checked) {
    ctx.beginPath(); s.outline.forEach(([X, Y], i) => (i ? ctx.lineTo(X, Y) : ctx.moveTo(X, Y))); ctx.closePath();
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.strokeStyle = '#ff7a00'; ctx.lineWidth = 3 * (devicePixelRatio || 1); ctx.lineJoin = 'round'; ctx.stroke();
  }
}
connect();
