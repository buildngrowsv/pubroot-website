(() => {
  const { notices, ai } = JSON.parse(document.querySelector('#wall-sources').textContent)
  const controls = document.querySelector('.wall-tools')
  const input = controls.querySelector('input')
  const issue = controls.querySelector('select')
  const buttons = Array.from(controls.querySelectorAll('[data-view]'))
  const status = document.querySelector('.wall-status')
  const empty = document.querySelector('.wall-empty')
  const grid = document.querySelector('.wall-grid')
  const help = document.querySelector('#notice-help')
  const list = document.querySelector('#notices')
  const pager = document.querySelector('.wall-pager')
  const error = document.querySelector('#wall-error')
  const normalize = value => value.normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase()
  const cases = Array.from(grid.querySelectorAll('.wall-card'), card => ({
    card, text: normalize(card.textContent + ' ' + card.dataset.search)
  }))
  const pageSize = 15
  const cache = new Map()
  const format = n => n.toLocaleString('en-US')
  const dateFormat = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeZone: 'UTC' })
  const reasons = new Intl.ListFormat('en', { type: 'conjunction' })
  let view, page, generation = 0

  function load(kind) {
    if (!cache.has(kind)) {
      const feed = notices.feeds[kind]
      const request = fetch(feed.url + '?snapshot=' + notices.snapshot).then(async response => {
        if (!response.ok) throw new Error('Notice feed unavailable')
        const rows = await response.json()
        if (rows.length !== feed.count) throw new Error('Notice count mismatch')
        for (const row of rows) {
          row.search = normalize([row.title, row.journal, row.year, row.date, row.doi, row.notice, ...(row.locations || []), ...row.issues].join(' '))
        }
        return rows
      }).catch(e => {
        cache.delete(kind)
        throw e
      })
      cache.set(kind, request)
    }
    return cache.get(kind)
  }

  function element(tag, text) {
    const node = document.createElement(tag)
    node.textContent = text
    return node
  }

  function link(label, href) {
    const anchor = element('a', label)
    anchor.href = href
    return anchor
  }

  function renderNotice(row) {
    const article = document.createElement('article')
    const label = { flags: 'AI flag · Unverified', concerns: 'Expression of concern', retractions: 'Retraction' }[view]
    const date = dateFormat.format(new Date(row.date))
    const source = element('div', row.journal + ' · ' + row.year)
    const meta = element('div', label + ' · ' + date)
    const heading = document.createElement('h2')
    const paper = 'https://doi.org/' + row.doi
    heading.append(link(row.title, paper))
    const summary = element('p', 'Retraction Watch flags issues involving ' + reasons.format(row.issues) + '.' +
      (row.objection ? ' The record also notes author objections.' : ''))
    const actions = document.createElement('div')
    actions.className = 'wall-actions'
    actions.append(link('Original paper ↗', paper))
    if (view === 'flags') {
      summary.textContent = 'Blacklight reports a pattern consistent with a random number generator.' +
        (row.locations.length ? ' Its analysis discusses ' + reasons.format(row.locations) + '.' : '')
      actions.append(link('Blacklight analysis ↗', row.analysis))
    } else {
      actions.append(link('Journal notice ↗', 'https://doi.org/' + row.notice))
    }
    if (row.report) actions.append(link('Public reporting ↗', row.report))
    const detail = cases.find(({card}) => card.dataset.original.toLowerCase() === paper)
    if (detail) actions.append(link('AI case file →', detail.card.querySelector('a').href))
    actions.append(link('Case link', '?view=' + view + '&q=' + encodeURIComponent(row.doi)))
    article.append(meta, heading, source, summary, actions)
    return article
  }

  function selectView(kind) {
    view = kind
    for (const button of buttons) button.setAttribute('aria-pressed', String(button.dataset.view === view))
    const categories = view === 'ai' ? ai : view === 'flags'
      ? { Figures: 'Figures', Tables: 'Tables', 'Other data': 'Other data' } : notices.categories
    issue.replaceChildren(new Option('All issues', ''))
    for (const [key, value] of Object.entries(categories)) {
      issue.add(new Option(view === 'ai' ? value : key, key))
    }
    if (categories === notices.categories) issue.add(new Option('Possible falsification', 'falsification'))
    input.placeholder = view === 'ai' ? 'Search case files' : 'Search ' + view
    document.querySelector('#flag-source').hidden = view !== 'flags'
    document.querySelector('#journal-source').hidden = view === 'flags'
    document.querySelector('#notice-scope').textContent = view === 'flags'
      ? 'These AI flags are unverified. A match to generated numbers can have a legitimate explanation. Pubroot has not determined whether these papers contain errors or misconduct.'
      : view === 'concerns'
      ? 'A journal raised a concern. The issue may still be open or have a later resolution. This notice alone establishes no wrongdoing.'
      : 'The journal withdrew the paper. The reasons below may reflect errors, misconduct or problems with the publication process.'
  }

  function syncURL() {
    const url = new URL(location.href)
    const params = { view: view === 'ai' ? '' : view, category: issue.value, q: input.value.trim(), page: page > 1 ? page : '' }
    for (const [key, value] of Object.entries(params)) {
      if (value) url.searchParams.set(key, value)
      else url.searchParams.delete(key)
    }
    url.hash = ''
    history.replaceState(null, '', url)
  }

  async function render(requestedPage = 1, restore = false) {
    const current = ++generation
    const category = issue.value
    const terms = normalize(input.value).replace('https://doi.org/', '').trim().split(/\s+/).filter(Boolean)
    const matches = text => terms.every(term => text.includes(term))
    empty.hidden = pager.hidden = error.hidden = true
    grid.hidden = view !== 'ai'
    help.hidden = view === 'ai'
    list.replaceChildren()
    page = requestedPage
    if (!restore) syncURL()
    if (view === 'ai') {
      let total = 0
      for (const { card, text } of cases) {
        card.hidden = (category !== '' && category !== card.dataset.category) || !matches(text)
        if (!card.hidden) total++
      }
      empty.hidden = total !== 0
      status.textContent = total === 1 ? '1 case' : total + ' cases'
      return
    }
    status.textContent = 'Loading ' + view + '…'
    let rows
    try {
      rows = await load(view)
    } catch {
      if (current === generation) {
        status.textContent = ''
        error.hidden = false
      }
      return
    }
    if (current !== generation) return
    const labels = view === 'flags' ? [category] : notices.categories[category]
    if (category) rows = rows.filter(row => row.issues.some(reason => category === 'falsification'
      ? /fabrication|falsification/.test(reason) : labels.includes(reason)))
    if (terms.length) {
      // A case link targets one paper, even if another DOI starts with the same digits.
      const exact = terms.length === 1 && terms[0].startsWith('10.') && rows.find(row => row.doi === terms[0])
      rows = exact ? [exact] : rows.filter(row => matches(row.search))
    }
    const pages = Math.ceil(rows.length / pageSize)
    page = Math.max(1, Math.min(pages, requestedPage))
    if (page !== requestedPage) syncURL()
    empty.hidden = rows.length > 0
    const offset = (page - 1) * pageSize
    const visible = rows.slice(offset, offset + pageSize)
    status.textContent = rows.length ? (offset + 1) + '–' + format(offset + visible.length) + ' of ' + format(rows.length) : '0 results'
    list.append(...visible.map(renderNotice))
    pager.hidden = pages <= 1
    pager.querySelector('span').textContent = 'Page ' + format(page) + ' of ' + format(pages)
    pager.querySelector('#previous').disabled = page === 1
    pager.querySelector('#next').disabled = page === pages
  }

  function restore() {
    const params = new URLSearchParams(location.search)
    const selected = buttons.find(button => button.dataset.view === params.get('view'))
    selectView(selected ? selected.dataset.view : 'ai')
    issue.value = params.get('category') || ''
    if (issue.selectedIndex === -1) issue.selectedIndex = 0
    input.value = params.get('q') || ''
    const wanted = view === 'ai' ? 1 : Math.max(1, parseInt(params.get('page'), 10) || 1)
    render(wanted, true)
  }

  buttons.forEach(button => button.addEventListener('click', () => {
    if (view === button.dataset.view) return
    selectView(button.dataset.view)
    render()
  }))
  input.addEventListener('input', () => render())
  issue.addEventListener('change', () => render())
  pager.querySelectorAll('button').forEach(button => button.addEventListener('click', async () => {
    await render(page + (button.id === 'next' ? 1 : -1))
    controls.scrollIntoView()
    list.querySelector('h2 a')?.focus({ preventScroll: true })
  }))
  empty.querySelector('button').addEventListener('click', () => {
    input.value = issue.value = ''
    render()
    input.focus()
  })
  error.querySelector('button').addEventListener('click', () => render(page))
  window.addEventListener('pageshow', event => { if (event.persisted) restore() })
  restore()
  controls.hidden = false
})()
