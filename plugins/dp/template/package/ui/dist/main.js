// Operator screen of the package, as a plain custom element: no build step, no framework, no SDK.
// The Console imports this module, creates <dp-__PKG__-records>, and sets its `context` property (again on every change).
// Rules: data only through context.tools.call; no inline style attributes (CSP), use classes from styles.css; no global side effects.
const TAG = 'dp-__PKG__-records';

class RecordsScreen extends HTMLElement {
  #context = null;
  #rows = [];
  #skip = 0;
  #take = 50;

  set context(value) {
    const first = this.#context === null;
    this.#context = value;
    if (first) {
      value.setTitle('Records');
      this.#load();
    }
  }

  get context() {
    return this.#context;
  }

  async #load() {
    try {
      const answer = await this.#context.tools.call('records_admin_list', { take: this.#take, skip: this.#skip });
      this.#rows = answer.data ?? [];
      this.#render();
    } catch (error) {
      this.#context.notify('error', `Loading failed: ${error?.message ?? error}`);
    }
  }

  async #saveNote(id, note) {
    try {
      const answer = await this.#context.tools.call('record_set_note', { id, note });
      const affected = answer.data?.[0]?.affected_rows ?? 0;
      this.#context.notify(affected > 0 ? 'success' : 'warn', affected > 0 ? 'Note saved' : 'No such record');
      await this.#load();
    } catch (error) {
      this.#context.notify('error', `Saving failed: ${error?.message ?? error}`);
    }
  }

  #render() {
    const el = (tag, cls, text) => {
      const node = document.createElement(tag);
      if (cls) node.className = cls;
      if (text !== undefined) node.textContent = text;
      return node;
    };
    const root = el('div', `${TAG}__root`);
    const table = el('table', `${TAG}__table`);
    const head = el('tr');
    for (const title of ['Id', 'Data', 'Note', 'Updated', '']) head.append(el('th', null, title));
    table.append(head);
    for (const row of this.#rows) {
      const tr = el('tr');
      tr.append(el('td', null, row.id), el('td', `${TAG}__data`, JSON.stringify(row.data)), el('td', null, row.note ?? ''),
        el('td', null, new Date(row.updated_at).toLocaleString(this.#context.locale)));
      const input = el('input', `${TAG}__input`);
      input.value = row.note ?? '';
      input.setAttribute('aria-label', `Note of ${row.id}`);
      const save = el('button', `${TAG}__button`, 'Save note');
      save.addEventListener('click', () => this.#saveNote(row.id, input.value));
      const cell = el('td');
      cell.append(input, save);
      tr.append(cell);
      table.append(tr);
    }
    const pager = el('div', `${TAG}__pager`);
    const prev = el('button', `${TAG}__button`, 'Previous');
    prev.disabled = this.#skip === 0;
    prev.addEventListener('click', () => { this.#skip = Math.max(0, this.#skip - this.#take); this.#load(); });
    const next = el('button', `${TAG}__button`, 'Next');
    next.disabled = this.#rows.length < this.#take;
    next.addEventListener('click', () => { this.#skip += this.#take; this.#load(); });
    pager.append(prev, next);
    root.append(this.#rows.length ? table : el('p', null, 'No records yet: create a Source and start a Run.'), pager);
    this.replaceChildren(root);
  }
}

if (!customElements.get(TAG)) customElements.define(TAG, RecordsScreen);
