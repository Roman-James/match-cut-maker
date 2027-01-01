'use strict';
// Nederlands is de brontekst. Een # staat voor een getal; die komen in dezelfde volgorde terug.
const EN = {
  // vast
  'Volledig scherm': 'Full screen', Venster: 'Window', 'Volledig scherm (F#)': 'Full screen (F#)', 'Venster (F#)': 'Window (F#)', 'Witte versie': 'White version', 'Zwarte versie': 'Black version',
  Stappen: 'Steps', 'Toets #': 'Key #', '#. Beelden': '#. Images', '#. Live': '#. Live',
  'Van je computer': 'From your computer', 'Sleep een map hierheen of kies er een.': 'Drag a folder here or choose one.', 'Map kiezen...': 'Choose folder...',
  'Van een website': 'From a website', 'Plak een link:': 'Paste a link:', 'Beelden ophalen': 'Get images', Stoppen: 'Stop',
  "Logo's, knoppen en heel kleine plaatjes worden overgeslagen.": 'Logos, buttons and very small pictures are skipped.',
  Shapes: 'Shapes', 'Hoe gelijk moet de vorm zijn': 'How alike must shapes be', los: 'loose', streng: 'strict',
  'Kies wat erin mag': 'Choose what goes in', 'Alle shapes aan': 'All shapes on', 'Alles uit': 'All off', 'Alleen de grootste shape': 'Largest shape only', 'Lijst leegmaken': 'Clear list',
  'Nog geen beelden. Kies links een map of plak een link.': 'No images yet. Choose a folder or paste a link on the left.', 'Maak de match cut': 'Make the match cut',
  'Live beeld': 'Live view', 'Live match cut': 'Live match cut', 'Kies eerst beelden op het scherm Beelden.': 'First choose images on the Images screen.',
  'Geen enkel beeld vult dit formaat zonder zwarte randen.': 'No image fills this size without black edges.', 'Geen enkel beeld kan in dit formaat.': 'No image fits this size.',
  Vorige: 'Previous', Volgende: 'Next', Afspelen: 'Play', Pauze: 'Pause', 'Toon de gevonden vorm': 'Show the detected shape',
  Volgorde: 'Order', 'Sleep een beeld om het te verplaatsen, of gebruik Alt met pijl omhoog of omlaag.': 'Drag an image to move it, or use Alt with the up or down arrow.',
  Match: 'Match', Tempo: 'Speed', rustig: 'slow', snel: 'fast', Uitlijnen: 'Align', origineel: 'original', precies: 'exact',
  'Omgeving donkerder': 'Darken surroundings', zwart: 'black', 'Zet op volgorde van': 'Sort by', vorm: 'shape', compositie: 'composition', allebei: 'both',
  'Randen spiegelen': 'Mirror edges', Uitvoer: 'Output', 'Eigen venster': 'Separate window', 'Dubbelklik in dat venster voor volledig scherm.': 'Double-click in that window for full screen.',
  'Formaat:': 'Size:', Breedte: 'Width', Hoogte: 'Height', Gebruik: 'Use', 'Video opnemen': 'Record video', 'Stop en bewaar video': 'Stop and save video',
  // beelden
  wacht: 'waiting', 'kan niet': 'no fit', aan: 'on', uit: 'off', onduidelijk: 'unclear', gebruiken: 'use',
  'Dit beeld kan niet in het gekozen formaat.': 'This image does not fit the chosen size.', 'Dit beeld zou zwarte randen geven of te ver ingezoomd worden.': 'This image would show black edges or be zoomed in too far.',
  'De app kon hier geen duidelijke vorm in vinden.': 'The app could not find a clear shape in this one.', 'De vorm is voor #% gelijk aan het voorbeeld van deze shape.': 'This image is #% like the example of this shape.',
  'Shape #': 'Shape #', 'Shape #, rond': 'Shape #, round', 'Shape #, liggend': 'Shape #, wide', 'Shape #, staand': 'Shape #, tall',
  'Nog niet ingedeeld': 'Not sorted yet', 'Past niet goed': 'Poor match', 'Wordt bekeken': 'Being analysed', '# beeld': '# image', '# beelden': '# images', '# aan': '# on',
  'Klik op een beeld om het toch te gebruiken.': 'Click an image to use it anyway.', 'Toon één rij': 'Show one row', 'Toon alle #': 'Show all #',
  'Beelden met dezelfde vorm komen bij elkaar te staan.': 'Images with the same shape are grouped together.', 'Geen shapes bij deze stand. Zet de schuif losser.': 'No shapes at this setting. Move the slider towards loose.',
  '# shape': '# shape', '# shapes': '# shapes', '# beeld past niet goed en staat uit.': '# image is a poor match and is off.', '# beelden passen niet goed en staan uit.': '# images are a poor match and are off.', 'Alle beelden passen.': 'All images match.',
  'Vormen zoeken: # van #.': 'Finding shapes: # of #.', Nog: 'Left:', '# van # beelden gekozen': '# of # images chosen', 'Overgeslagen:': 'Skipped:', '# dubbel': '# duplicate', '# te klein': '# too small', '# onleesbaar': '# unreadable',
  '# gekozen beeld kan niet in dit formaat, ook niet met gespiegelde randen.': '# chosen image does not fit this size, even with mirrored edges.', '# gekozen beelden kunnen niet in dit formaat, ook niet met gespiegelde randen.': '# chosen images do not fit this size, even with mirrored edges.',
  '# gekozen beeld kan niet zonder zwarte randen.': '# chosen image would show black edges.', '# gekozen beelden kunnen niet zonder zwarte randen.': '# chosen images would show black edges.',
  // voorbeeld van een map of website
  Voorbeeld: 'Preview', Gevonden: 'Found', 'Al eerder bekeken': 'Analysed before', 'Nog ophalen': 'To download', 'Dit duurt': 'This takes', '(die zijn meteen klaar)': '(these are ready right away)',
  'Hoeveel beelden wil je gebruiken': 'How many images to use', 'Minder beelden gaat sneller. De app kiest ze verdeeld over de hele lijst.': 'Fewer images is faster. The app picks them evenly across the whole list.',
  Start: 'Start', Annuleren: 'Cancel', 'Losse beelden en mappen': 'Loose images and folders', 'Map doorzoeken...': 'Searching folder...', 'Map doorzoeken... (#)': 'Searching folder... (#)', '# van #': '# of #',
  'wordt gemeten...': 'measuring...', 'niet te schatten': 'cannot be estimated', 'een paar seconden': 'a few seconds', 'ongeveer # seconden': 'about # seconds', ongeveer: 'about', en: 'and', '# seconden': '# seconds',
  '# minuut': '# minute', '# minuten': '# minutes', '# uur': '# hr', 'ongeveer # MB': 'about # MB', 'Deze beelden staan al in de lijst.': 'These images are already in the list.',
  '# beeld staat al in de lijst en telt niet mee.': '# image is already in the list and is not counted.', '# beelden staan al in de lijst en tellen niet mee.': '# images are already in the list and are not counted.',
  '# voorbeeld kon niet worden opgehaald.': '# sample could not be downloaded.', '# voorbeelden konden niet worden opgehaald.': '# samples could not be downloaded.',
  // filters
  Filters: 'Filters', 'Laat deze beelden weg:': 'Leave out these images:', 'Er wordt niets van je computer verwijderd.': 'Nothing is deleted from your computer.', '# gevonden': '# found', 'Weggelaten door filters': 'Left out by filters',
  'Weggelaten door een filter. Klik om dit beeld toch te gebruiken.': 'Left out by a filter. Click to use this image anyway.',
  Screenshots: 'Screenshots', 'Documenten en tekst': 'Documents and text', Memes: 'Memes', 'Wazige foto’s': 'Blurry photos', 'Heel donkere foto’s': 'Very dark photos', screenshot: 'screenshot', tekst: 'text', meme: 'meme', wazig: 'blurry', donker: 'dark',
  // live
  '# cut per seconde': '# cut per second', '# cuts per seconde': '# cuts per second',
  'Na elk beeld komt het beeld met de meest gelijke omtrek, zoals rond na rond.': 'Each image is followed by the one with the most similar outline, such as round after round.',
  'Na elk beeld komt het beeld met licht, donker en lijnen op dezelfde plek.': 'Each image is followed by the one with light, dark and lines in the same place.',
  'Omtrek en de verdeling van licht, donker en lijnen tellen allebei mee.': 'Outline and the layout of light, dark and lines both count.',
  'Aan. Lege randen worden gevuld met het gespiegelde beeld.': 'On. Empty edges are filled with the mirrored image.', 'Uit. Beelden die zwarte randen zouden geven, vallen af.': 'Off. Images that would show black edges are left out.',
  'Zendt uit als MatchCut. Kies die naam in TouchDesigner of Resolume.': 'Sending as MatchCut. Choose that name in TouchDesigner or Resolume.', 'Uit. Andere programma’s ontvangen nu geen beeld.': 'Off. Other programs receive no image right now.',
  'werkt niet:': 'is not working:', 'Opnemen mislukt:': 'Recording failed:', 'Video bewaren...': 'Saving video...', 'Bewaard als': 'Saved as', 'Toon in map': 'Show in folder',
  // formaten
  Breedbeeld: 'Widescreen', 'Beamer en #:#': 'Projector and #:#', 'Extra breed': 'Extra wide', 'Staand en vierkant': 'Portrait and square',
  'HD, oudere laptop': 'HD, older laptop', 'Resolume, YouTube': 'Resolume, YouTube', 'QHD-monitor': 'QHD monitor', '#K-scherm, YouTube': '#K screen, YouTube', 'bioscoop, DCI #K': 'cinema, DCI #K',
  'oude beamer, XGA': 'old projector, XGA', 'beamer, WXGA': 'projector, WXGA', 'oude tv, #:#': 'old TV, #:#', 'grote beamer, WUXGA': 'large projector, WUXGA',
  'ultrawide monitor': 'ultrawide monitor', '# beamers, led-wand': '# projectors, LED wall', 'Reels, TikTok': 'Reels, TikTok', 'Instagram-post': 'Instagram post', 'Instagram, led-kubus': 'Instagram, LED cube',
  'Eigen formaat...': 'Custom size...', Nu: 'Now', 'Kies # tot #, in even getallen.': 'Choose # to #, in even numbers.', 'Altijd # beelden per seconde.': 'Always # frames per second.',
  // meldingen van de app
  'Het live beeld is gestopt. Start de app opnieuw.': 'The live view has stopped. Restart the app.', 'In deze map staan geen beelden.': 'There are no images in this folder.',
  'Pagina openen...': 'Opening page...', 'Pagina doorzoeken... (#)': 'Searching page... (#)', 'Beelden ophalen: # van #': 'Getting images: # of #', 'Het ophalen is mislukt.': 'Getting the images failed.',
  'Er is geen Edge of Chrome gevonden om de website mee te openen.': 'Edge or Chrome is needed to open the website, but neither was found.', 'Dit is geen geldige link.': 'This is not a valid link.',
  'De pagina kon niet worden geopend. Klopt de link?': 'The page could not be opened. Is the link correct?', 'De pagina bestaat niet of werkt niet (fout #).': 'The page does not exist or does not work (error #).',
  'Deze site laat automatisch ophalen niet toe. Sla de beelden zelf op in een map en kies die map.': 'This site does not allow automatic downloads. Save the images in a folder yourself and choose that folder.',
  'Op deze pagina staan geen bruikbare beelden.': 'There are no usable images on this page.', 'De beelden op deze pagina konden niet worden opgehaald. Sla ze zelf op in een map en kies die map.': 'The images on this page could not be downloaded. Save them in a folder yourself and choose that folder.',
  'Beeld delen werkt alleen op Windows en Mac.': 'Sharing the image only works on Windows and Mac.', 'Het beeld kon niet gedeeld worden.': 'The image could not be shared.',
  'OpenGL kon niet starten.': 'OpenGL could not start.', 'OpenGL #.# is niet beschikbaar op deze computer.': 'OpenGL #.# is not available on this computer.', 'FFmpeg stopte onverwacht.': 'FFmpeg stopped unexpectedly.', 'FFmpeg gaf fout #': 'FFmpeg gave error #',
};
let taal = 'nl';
const missing = new Set();               // teksten zonder vertaling, voor de test
function tr(text) {
  if (taal !== 'en' || !text) return text;
  const n = [], hit = EN[text.replace(/\d+/g, (d) => { n.push(d); return '#'; })];
  if (hit === undefined) { missing.add(text); return text; }
  return hit.replace(/#/g, () => n.shift());
}
// De vaste teksten van de pagina, met de Nederlandse versie erbij onthouden
const fixed = [];
{
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n; (n = walk.nextNode());) if (/[a-z]/i.test(n.data) && !['H1', 'SCRIPT'].includes(n.parentNode.tagName) && n.data.trim() !== 'x') fixed.push([n.data.trim(), (t) => { n.data = t; }, n]);
  for (const e of document.querySelectorAll('[title],[aria-label]')) for (const a of ['title', 'aria-label']) if (e.hasAttribute(a)) fixed.push([e.getAttribute(a), (t) => e.setAttribute(a, t), e]);
}
function speak(lang) {
  taal = lang;
  document.documentElement.lang = lang;
  for (const [text, put, node] of fixed) if (node.isConnected) put(tr(text));
  const other = document.getElementById('lang');
  other.textContent = lang === 'en' ? 'Nederlands' : 'English';
  other.lang = lang === 'en' ? 'nl' : 'en';
}
