(() => {
  const notices = JSON.parse(document.querySelector('#wall-sources').textContent)
  const controls = document.querySelector('.wall-tools')
  const input = controls.querySelector('input')
  const view = document.querySelector('#wall-view')
  const sort = document.querySelector('#wall-sort')
  const resetBtn = document.querySelector('#wall-reset')
  const buttons = Array.from(controls.querySelectorAll('[data-category]'))
  const ledgerButtons = Array.from(document.querySelectorAll('.wall-ledger button'))
  const detailedCountEl = document.querySelector('#detailed-count')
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
      row.topics = Array.from(new Set(row.issues.map(issue => topics.get(issue))))
      if (!row.topics.length || row.topics.includes(undefined)) throw new Error('Unknown issue')
      row.search = normalize([row.title, row.journal, row.year, row.date, row.doi, row.notice,
        row.headline, row.explanation, row.response, row.groupNote, row.figure, labels[kind],
        ...row.issues, ...row.topics, ...(row.context || [])].join(' '))
    }
    return rows
  }

  function tier(row) {
    if (row.card) return 0
    if (row.basis === 'case') return 1
    if (row.report || row.figure || row.objection) return 2
    return 3
  }

  function compareRows(a, b) {
    if (sort.value !== 'latest') {
      const ta = tier(a)
      const tb = tier(b)
      if (ta !== tb) return ta - tb
      if (ta === 0) return a.featuredIndex - b.featuredIndex
    }
    return (b.date || '').localeCompare(a.date || '') || (b.id || 0) - (a.id || 0)
  }

  async function load() {
    error.hidden = true
    status.textContent = 'Loading cases…'
    try {
      const feeds = await Promise.all(Object.entries(notices.feeds).map(loadFeed))
      const rows = feeds.flat()
      // A case file takes the place of its notice in results, preserving
      // search by notice DOI and filters for the publisher's action.
      const byPaper = new Map(rows.map(row => ['https://doi.org/' + row.doi, row]))
      const featured = cases.map((card, index) => {
        const original = card.dataset.original.toLowerCase()
        const row = byPaper.get(original) || { doi: original.replace('https://doi.org/', ''), search: '', topics: [] }
        if (!row.topics.includes(card.dataset.category)) row.topics.push(card.dataset.category)
        row.date = row.date || card.dataset.date || ''
        row.ai = card.dataset.ai === 'true'
        if (card.dataset.objection === 'true') row.objection = true
        if (!row.kind && card.dataset.outcome === 'Retraction') row.kind = 'retractions'
        row.search += ' ' + normalize([card.textContent, card.dataset.search, card.dataset.category].join(' '))
        row.card = card
        row.featuredIndex = index
        byPaper.delete(original)
        return row
      })
      records = featured.concat(Array.from(byPaper.values()))
      if (records.length !== notices.total) throw new Error('Paper count mismatch')
      if (detailedCountEl) {
        detailedCountEl.textContent = format(records.filter(row => row.basis === 'case' || row.card).length)
      }
    } catch {
      records = null
      error.hidden = false
      status.textContent = 'Archive unavailable'
      return
    }
    render(page, true)
  }

  function element(tag, text, className) {
    const node = document.createElement(tag)
    node.textContent = text
    if (className) node.className = className
    return node
  }

  function link(label, href) {
    const anchor = element('a', label)
    anchor.href = href
    return anchor
  }

  function issueTopic(issue) {
    return topics.get(issue) || 'peer-review'
  }

  function renderNotice(row) {
    const article = document.createElement('article')
    if (row.basis === 'case') article.className = 'notice-detailed'
    const main = document.createElement('div')
    const paper = 'https://doi.org/' + row.doi
    const url = '?q=' + encodeURIComponent(row.doi)

    const head = document.createElement('div')
    head.className = 'notice-head'
    head.append(element('span', row.basis === 'case' ? 'Investigated notice' : 'Reported classification',
      'notice-badge' + (row.basis === 'case' ? ' is-case' : '')))
    const tags = document.createElement('div')
    tags.className = 'notice-tags'
    for (const issue of row.issues) {
      tags.append(element('span', issue, 'notice-tag tag-' + issueTopic(issue)))
    }
    if (row.objection) tags.append(element('span', 'Disputed', 'notice-tag tag-disputed'))
    if (row.report) tags.append(element('span', 'News coverage', 'notice-tag tag-news'))
    head.append(tags)

    const heading = document.createElement('h2')
    heading.append(link(row.headline, url))
    main.append(head, heading, element('p', row.explanation))

    if (row.figure) {
      const fig = document.createElement('p')
      fig.className = 'notice-callout notice-figure'
      fig.append(element('strong', 'Notice figure reference'), ' ', row.figure)
      main.append(fig)
    }
    if (row.groupNote) {
      const group = document.createElement('p')
      group.className = 'notice-callout notice-group'
      group.append(element('strong', 'Wider investigation'), ' ', row.groupNote)
      main.append(group)
    }
    if (row.response) {
      const reply = document.createElement('p')
      reply.className = 'notice-callout notice-response'
      reply.append(element('strong', row.objection ? 'Disputed' : 'Response'), ' ', row.response)
      main.append(reply)
    }

    const citation = document.createElement('div')
    citation.className = 'notice-citation'
    const action = row.kind === 'concerns' ? labels.concerns : row.journal === 'Research Square' ? 'Withdrawn' : 'Retracted'
    citation.append(
      element('div', action + ' · ' + dateFormat.format(new Date(row.date)),
        'citation-action action-' + (row.kind === 'concerns' ? 'concern' : 'retraction')),
      link(row.title + '\u00a0↗', paper),
      element('div', row.journal + ' · ' + row.year, 'citation-venue'),
      element('div', 'DOI ' + row.doi, 'citation-doi')
    )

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
    const params = {
      category,
      view: view.value,
      sort: sort.value,
      q: input.value.trim(),
      page: page > 1 ? page : '',
    }
    for (const [key, value] of Object.entries(params)) {
      if (value) url.searchParams.set(key, value)
      else url.searchParams.delete(key)
    }
    url.hash = ''
    history.replaceState(null, '', url)
  }

  function updateLedgerState() {
    for (const btn of ledgerButtons) {
      const active = (btn.dataset.quickCategory && btn.dataset.quickCategory === category && !view.value)
        || (btn.dataset.quickView && btn.dataset.quickView === view.value && !category)
        || (btn.dataset.quickReset && !category && !view.value && !input.value.trim())
      btn.setAttribute('aria-pressed', String(Boolean(active)))
    }
  }

  function render(requestedPage = 1, restoreURL = false) {
    for (const button of buttons) button.setAttribute('aria-pressed', String(button.dataset.category === category))
    updateLedgerState()
    const filtered = Boolean(category || view.value || sort.value || input.value.trim())
    if (resetBtn) resetBtn.hidden = !filtered
    grid.classList.toggle('is-filtered', filtered)

    if (!records) {
      page = requestedPage
      if (!restoreURL) syncURL()
      return
    }
    const terms = normalize(input.value).replace('https://doi.org/', '').trim().split(/\s+/).filter(Boolean)
    let rows = records
    if (category) rows = rows.filter(row => row.topics.includes(category))
    if (view.value === 'cases') rows = rows.filter(row => Boolean(row.card))
    else if (view.value === 'detailed') rows = rows.filter(row => row.basis === 'case' || Boolean(row.card))
    else if (view.value === 'ai') rows = rows.filter(row => row.ai || (row.context && row.context.includes('computer-generated or AI-assisted content')))
    else if (view.value === 'rings') rows = rows.filter(row => Boolean(row.groupNote) || row.issues.includes('compromised peer review') || row.issues.includes('subverted editorial oversight'))
    else if (view.value === 'reporting') rows = rows.filter(row => Boolean(row.report) || Boolean(row.card))
    else if (view.value === 'objections') rows = rows.filter(row => Boolean(row.objection))
    else if (view.value) rows = rows.filter(row => row.kind === view.value)
    if (terms.length) {
      const exact = terms.length === 1 && terms[0].startsWith('10.') && rows.find(row => row.doi === terms[0])
      rows = exact ? [exact] : rows.filter(row => terms.every(term => row.search.includes(term)))
    }
    rows = rows.slice().sort(compareRows)
    const pages = Math.ceil(rows.length / pageSize)
    page = Math.max(1, Math.min(pages, requestedPage))
    if (!restoreURL || page !== requestedPage) syncURL()
    empty.hidden = rows.length > 0
    const offset = (page - 1) * pageSize
    const visible = rows.slice(offset, offset + pageSize)
    status.textContent = rows.length ? (offset + 1) + '–' + format(offset + visible.length) + ' of ' + format(rows.length) : '0 results'

    const visibleCards = visible.filter(row => row.card).map(row => row.card)
    for (const card of cases) card.hidden = !visibleCards.includes(card)
    if (visibleCards.length) grid.append(...visibleCards)
    grid.hidden = visibleCards.length === 0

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
    sort.value = params.get('sort') || ''
    if (sort.selectedIndex === -1) sort.selectedIndex = 0
    input.value = params.get('q') || ''
    render(Math.max(1, parseInt(params.get('page'), 10) || 1), true)
  }

  function resetAll() {
    category = input.value = view.value = sort.value = ''
    render()
  }

  buttons.forEach(button => button.addEventListener('click', () => {
    category = button.dataset.category
    render()
  }))
  ledgerButtons.forEach(button => button.addEventListener('click', () => {
    if (button.dataset.quickReset) {
      resetAll()
    } else if (button.dataset.quickCategory) {
      category = button.dataset.quickCategory
      view.value = ''
      render()
    } else if (button.dataset.quickView) {
      category = ''
      view.value = button.dataset.quickView
      render()
    }
    controls.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }))
  input.addEventListener('input', () => render())
  view.addEventListener('change', () => render())
  sort.addEventListener('change', () => render())
  if (resetBtn) resetBtn.addEventListener('click', resetAll)
  pager.querySelectorAll('button').forEach(button => button.addEventListener('click', () => {
    render(page + (button.id === 'next' ? 1 : -1))
    controls.scrollIntoView()
    document.querySelector('.wall-card:not([hidden]) h2 a, #notices h2 a')?.focus({ preventScroll: true })
  }))
  empty.querySelector('button').addEventListener('click', () => {
    resetAll()
    input.focus()
  })
  error.querySelector('button').addEventListener('click', load)
  window.addEventListener('pageshow', event => { if (event.persisted) restore() })
  restore()
  controls.hidden = false
  load()
})()
