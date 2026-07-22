// The only JavaScript in the app. It does not save anything — forms do that.
// Its whole job is the invariant: if you can see an input, it is not saved yet.
// Without JS every input is simply always visible, and the board still works.

document.addEventListener('click', event => {
  const cell = event.target.closest('.cell');
  closeUntouched(cell);  // clicking anywhere off an untouched open cell closes it
  if (!event.target.closest('.view')) return;
  openCell(cell);
  cell.querySelector('.edit').select();
});

// Moving to another cell closes the one you left, unless you typed in it: an open input
// is the only sign that something is unsaved, so a changed cell has to keep showing one.
function closeUntouched(except) {
  for (const cell of document.querySelectorAll('.cell.editing')) {
    const input = cell.querySelector('.edit');
    if (cell !== except && input.value === input.defaultValue) cell.classList.remove('editing');
  }
}

function openCell(cell) {
  cell.classList.add('editing');
  const input = cell.querySelector('.edit');
  input.focus();
  suggest(input);
}

// --- suggestions -------------------------------------------------------------
// Drawn here rather than left to the datalist, which matches what you type against an
// option's label as well as its value: with the instrument in the label, every "a"
// typed matched "bass" and "guitar" and offered the whole roster. This matches names
// only, and rules the players of other instruments off below that column's own.

const menu = document.createElement('ul');
menu.className = 'suggest';
let at = -1;  // index of the highlighted name, -1 for none

function items() {
  return [...menu.children].filter(item => item.dataset.value);
}

function closeSuggest() {
  menu.textContent = '';
  menu.remove();
  at = -1;
}

// The list= attribute is there for the no-JS fallback only. With JS the browser would
// draw its own dropdown on top of ours, so take the attribute away and keep the id.
for (const input of document.querySelectorAll('.edit[list]')) {
  input.dataset.list = input.getAttribute('list');
  input.removeAttribute('list');
}

function suggest(input) {
  closeSuggest();
  const roster = document.getElementById(input.dataset.list || '');
  if (!roster) return;  // only the name cells have a roster attached
  const typed = input.value.trim().toLowerCase();
  let own = 0, ruled = false;
  for (const option of roster.options) {
    if (!option.value.toLowerCase().includes(typed)) continue;
    const plays = option.dataset.plays;
    if (!plays) own++;
    else if (own && !ruled) {
      ruled = true;
      menu.append(document.createElement('li'));  // no value: the group separator
    }
    const item = document.createElement('li');
    // The label is name, then what they play if it isn't this column, then how much
    // they have played. Only the value is ever matched or saved.
    const {today, total} = option.dataset;
    item.textContent = (plays ? option.value + ' (' + plays + ')' : option.value)
                     + (today === undefined ? ''
                        : ' [played ' + today + ' today, ' + total + ' total]');
    item.dataset.value = option.value;
    menu.append(item);
  }
  if (menu.children.length) input.closest('.cell').append(menu);
}

// mousedown, not click: click lands after the input has already lost the focus.
menu.addEventListener('mousedown', event => {
  const item = event.target.closest('li[data-value]');
  if (!item) return;
  event.preventDefault();
  const input = menu.closest('.cell').querySelector('.edit');
  input.value = item.dataset.value;
  closeSuggest();
  input.focus();
});

// Arrowing puts the name straight in the input, like a native datalist does, so ENTER
// stays what it has always been: save this cell and move along the row.
function walk(input, step) {
  const all = items();
  if (!all.length) return;
  if (at >= 0) all[at].classList.remove('on');
  at = at < 0 ? (step > 0 ? 0 : all.length - 1) : (at + step + all.length) % all.length;
  all[at].classList.add('on');
  all[at].scrollIntoView({block: 'nearest'});
  input.value = all[at].dataset.value;
}

document.addEventListener('input', event => {
  const input = event.target.closest('.edit');
  if (input) suggest(input);
});

document.addEventListener('keydown', event => {
  const input = event.target.closest('.edit');
  if (!input) return;
  const cell = input.closest('.cell');

  if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
    event.preventDefault();
    walk(input, event.key === 'ArrowDown' ? 1 : -1);
    return;
  }

  if (event.key === 'Escape') {
    closeSuggest();                     // one ESC drops the list and the edit together
    input.value = input.defaultValue;   // ESC abandons the edit
    cell.classList.remove('editing');
    return;
  }

  // TAB out of an empty cell skips to the next one, still in edit mode, so a row can be
  // filled with gaps: bass, TAB, TAB, vocals. A cell you have typed into is left alone,
  // so TAB can never silently discard what you wrote — that is what ESC is for.
  if (event.key === 'Tab' && !event.shiftKey && !input.value) {
    const next = cell.dataset.next && document.getElementById(cell.dataset.next);
    if (!next) return;                  // end of the row: let TAB do its usual thing
    event.preventDefault();
    input.value = input.defaultValue;
    cell.classList.remove('editing');
    openCell(next);
  }
});

// After a save the server names the next cell along the row (?edit=...), so a whole
// song can be filled in without touching the mouse. Drop it from the URL afterwards
// so a refresh doesn't reopen the cell.
const wanted = new URLSearchParams(location.search).get('edit');
if (wanted) {
  const cell = document.getElementById(wanted);
  if (cell) openCell(cell);
  history.replaceState(null, '', location.pathname);
}
