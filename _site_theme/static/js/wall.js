(() => {
  const notices = JSON.parse(document.querySelector('#wall-sources').textContent)
  const controls = document.querySelector('.wall-tools')
  const input = controls.querySelector('input')
  const view = controls.querySelector('select')
  const buttons = Array.from(controls.querySelectorAll('[data-category]'))
  const status = document.querySelector('.wall-status')
  const empty = document.querySelector('.wall-empty')
  const grid = document.querySelector('.wall-grid')
  const list = document.querySelector('#notices')
  const pager = document.querySelector('.wall-pager')
  const error = document.querySelector('#wall-error')
  const normalize = value => value.normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase()
  const cases = Array.from(grid.querySelectorAll('.wall-card'))
  const pageSize = 15
  const format = n => n.toLocaleString('en-US')
  const dateFormat = new Intl.DateTimeFormat('en-GB', { dateStyle: 'medium', timeZone: 'UTC' })
  const reasons = new Intl.ListFormat('en', { type: 'conjunction' })
  const topics = new Map(Object.entries(notices.categories).flatMap(([topic, labels]) =>
    labels.map(label => [label, topic])))
  const labels = { concerns: 'Expression of concern', retractions: 'Retraction' }
  let records, category, page

  async function loadFeed([kind, feed]) {
    const response = await fetch(feed.url + '?v=' + feed.sha256.slice(0, 12))
    if (!response.ok) throw new Error('Notice feed unavailable')
    const rows = await response.json()
    if (rows.length !== feed.count) throw new Error('Notice count mismatch')
    for (const row of rows) {
      if (!row.headline || !row.explanation) throw new Error('Missing case explanation')
      row.kind = kind
      row.topics = row.issues.map(issue => topics.get(issue))
      if (!row.topics.length || row.topics.includes(undefined)) throw new Error('Unknown issue')
      row.search = normalize([row.title, row.journal, row.year, row.date, row.doi, row.notice,
        row.headline, row.explanation, row.response, row.groupNote, row.figure, labels[kind],
        ...row.issues, ...row.topics, ...(row.context || [])].join(' '))
    }
    return rows
  }

  async function load() {
    error.hidden = true
    status.textContent = 'Loading cases…'
    try {
      const feeds = await Promise.all(Object.entries(notices.feeds).map(loadFeed))
      const rows = feeds.flat().sort((a, b) => b.date.localeCompare(a.date) || b.id - a.id)
      // A case file takes the place of its notice in results, preserving
      // search by notice DOI and filters for the publisher's action.
      const byPaper = new Map(rows.map(row => ['https://doi.org/' + row.doi, row]))
      const featured = cases.map(card => {
        const original = card.dataset.original.toLowerCase()
        const row = byPaper.get(original) || { doi: original.replace('https://doi.org/', ''), search: '', topics: [] }
        row.topics.push(card.dataset.category)
        row.search += ' ' + normalize([card.textContent, card.dataset.search, card.dataset.category].join(' '))
        row.card = card
        byPaper.delete(original)
        return row
      })
      records = featured.concat(Array.from(byPaper.values()))
      if (records.length !== notices.total) throw new Error('Paper count mismatch')
    } catch {
      records = null
      error.hidden = false
      status.textContent = 'Archive unavailable'
      return
    }
    render(page, true)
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
    const main = document.createElement('div')
    const paper = 'https://doi.org/' + row.doi
    const url = '?q=' + encodeURIComponent(row.doi)
    const label = element('div', row.basis === 'case' ? 'Case summary' : 'Reported allegation')
    label.className = 'notice-label'
    label.append(element('span', reasons.format(row.issues)))
    const heading = document.createElement('h2')
    heading.append(link(row.headline, url))
    main.append(label, heading, element('p', row.explanation))
    if (row.figure) main.append(element('p', row.figure))
    if (row.groupNote) {
      const group = element('p', '')
      group.append(element('strong', 'Wider investigation. '), row.groupNote)
      main.append(group)
    }
    if (row.response) {
      const reply = element('p', '')
      reply.className = 'notice-response'
      reply.append(element('strong', row.objection ? 'Disputed' : 'Response'), row.response)
      main.append(reply)
    }

    const citation = document.createElement('div')
    citation.className = 'notice-citation'
    const action = row.kind === 'concerns' ? labels.concerns : row.journal === 'Research Square' ? 'Withdrawn' : 'Retracted'
    citation.append(element('div', action + ' · ' + dateFormat.format(new Date(row.date))),
      link(row.title + '\u00a0↗', paper), element('div', row.journal + ' · ' + row.year))
    const links = document.createElement('div')
    links.className = 'wall-actions'
    links.append(link((row.journal === 'Research Square' ? 'Withdrawal' : 'Journal notice') + ' ↗', 'https://doi.org/' + row.notice))
    if (row.evidence) {
      const host = new URL(row.evidence).hostname
      const description = host === 'pmc.ncbi.nlm.nih.gov' ? 'Full notice on PMC' :
        host === 'forbetterscience.com' ? 'Figure comparison' :
        host === 'labs.sciety.org' ? 'Withdrawal statement' : 'Full notice'
      links.append(link(description + ' ↗', row.evidence))
    }
    if (row.discussion) links.append(link('PubPeer discussion ↗', row.discussion))
    if (row.report) links.append(link('Public reporting ↗', row.report))
    if (row.basis === 'record') links.append(link('Retraction Watch data ↗', notices.source))
    links.append(link('Case link', url))
    main.append(links)
    article.append(main, citation)
    return article
  }

  function syncURL() {
    const url = new URL(location.href)
    const params = { category, view: view.value, q: input.value.trim(), page: page > 1 ? page : '' }
    for (const [key, value] of Object.entries(params)) {
      if (value) url.searchParams.set(key, value)
      else url.searchParams.delete(key)
    }
    url.hash = ''
    history.replaceState(null, '', url)
  }

  function render(requestedPage = 1, restoreURL = false) {
    for (const button of buttons) button.setAttribute('aria-pressed', String(button.dataset.category === category))
    if (!records) {
      page = requestedPage
      if (!restoreURL) syncURL()
      return
    }
    const terms = normalize(input.value).replace('https://doi.org/', '').trim().split(/\s+/).filter(Boolean)
    let rows = records
    if (category) rows = rows.filter(row => row.topics.includes(category))
    if (view.value === 'ai') rows = rows.filter(row => row.card)
    else if (view.value === 'detailed') rows = rows.filter(row => row.basis === 'case' || row.card)
    else if (view.value === 'reporting') rows = rows.filter(row => row.report || row.card)
    else if (view.value === 'objections') rows = rows.filter(row => row.objection)
    else if (view.value) rows = rows.filter(row => row.kind === view.value)
    if (terms.length) {
      const exact = terms.length === 1 && terms[0].startsWith('10.') && rows.find(row => row.doi === terms[0])
      rows = exact ? [exact] : rows.filter(row => terms.every(term => row.search.includes(term)))
    }
    const pages = Math.ceil(rows.length / pageSize)
    page = Math.max(1, Math.min(pages, requestedPage))
    if (!restoreURL || page !== requestedPage) syncURL()
    empty.hidden = rows.length > 0
    const offset = (page - 1) * pageSize
    const visible = rows.slice(offset, offset + pageSize)
    status.textContent = rows.length ? (offset + 1) + '–' + format(offset + visible.length) + ' of ' + format(rows.length) : '0 results'
    for (const card of cases) card.hidden = !visible.some(row => row.card === card)
    grid.hidden = !visible.some(row => row.card)
    list.replaceChildren(...visible.filter(row => !row.card).map(renderNotice))
    pager.hidden = pages <= 1
    pager.querySelector('span').textContent = 'Page ' + format(page) + ' of ' + format(pages)
    pager.querySelector('#previous').disabled = page === 1
    pager.querySelector('#next').disabled = page === pages
  }

  function restore() {
    const params = new URLSearchParams(location.search)
    category = buttons.find(button => button.dataset.category === params.get('category'))?.dataset.category || ''
    view.value = params.get('view') || ''
    if (view.selectedIndex === -1) view.selectedIndex = 0
    input.value = params.get('q') || ''
    render(Math.max(1, parseInt(params.get('page'), 10) || 1), true)
  }

  buttons.forEach(button => button.addEventListener('click', () => {
    category = button.dataset.category
    render()
  }))
  input.addEventListener('input', () => render())
  view.addEventListener('change', () => render())
  pager.querySelectorAll('button').forEach(button => button.addEventListener('click', () => {
    render(page + (button.id === 'next' ? 1 : -1))
    controls.scrollIntoView()
    document.querySelector('.wall-card:not([hidden]) h2 a, #notices h2 a')?.focus({ preventScroll: true })
  }))
  empty.querySelector('button').addEventListener('click', () => {
    category = input.value = view.value = ''
    render()
    input.focus()
  })
  error.querySelector('button').addEventListener('click', load)
  window.addEventListener('pageshow', event => { if (event.persisted) restore() })
  restore()
  controls.hidden = false
  load()
})()
