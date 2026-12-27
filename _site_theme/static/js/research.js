const form = document.querySelector('#directory-filters')
if (form) {
  const list = document.querySelector('#directory-results')
  const count = document.querySelector('#directory-count')
  const author = document.querySelector('#author-filter')
  const empty = document.querySelector('#directory-empty')
  const publications = document.querySelector('#publication-search-link')
  const navigation = document.querySelector('.directory-pages')
  const pageSize = Number(list.dataset.size)
  const normalize = text => text.normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase()
  const fields = ['q', 'topic', 'kind', 'owner', 'status']
  const labels = new Map(Array.from(form.elements.status.options, option => [option.value, option.textContent]))
  let catalog
  let authorName = ''
  let generation = 0

  function proofKind(record) {
    if (record.verification.status === 'pubroot_checked') {
      return record.source_type === 'pubroot' ? 'demonstration' : 'external_checked'
    }
    return record.related_checks?.length ? 'related' : record.verification.status
  }

  async function loadCatalog() {
    const response = await fetch('/research-index.json')
    if (!response.ok) throw new Error('Research index unavailable')
    const data = await response.json()
    if (data.version !== 1 || !Array.isArray(data.items)) throw new Error('Invalid index')
    return data.items.map(record => ({
      record,
      proof: proofKind(record),
      text: normalize([
        record.title, record.summary, record.source_excerpt, record.organization, record.topic, record.kind,
        record.source_title, record.source_url, record.proof_path, record.slug, record.conference, record.publisher,
        record.verification.declaration, record.doi, ...(record.keywords || []), ...record.authors
      ].join(' '))
    }))
  }

  function link(text, href, className = '') {
    const node = document.createElement('a')
    node.textContent = text
    node.href = href
    node.className = className
    return node
  }

  function resultRow({ record, proof }) {
    const local = '/research/' + encodeURIComponent(record.slug) + '/'
    const row = document.createElement('article')
    row.className = 'research-row'
    const metadata = document.createElement('div')
    metadata.className = 'research-meta'
    const kind = document.createElement('span')
    kind.textContent = record.summary_by ? 'AI summary · ' + record.kind : record.kind
    metadata.append(link(record.topic, '/research/?topic=' + encodeURIComponent(record.topic)), kind)
    if (record.published) {
      const date = document.createElement('time')
      date.dateTime = record.published
      date.textContent = record.published
      metadata.append(date)
    }
    const title = document.createElement('h2')
    title.append(link(record.title, local))
    const byline = document.createElement('p')
    byline.className = 'research-byline'
    record.authors.forEach((name, index) => {
      if (index) byline.append(', ')
      byline.append(link(name, '/research/?author=' + encodeURIComponent(name)))
    })
    if (record.organization && !record.authors.includes(record.organization)) {
      if (record.authors.length) byline.append(' · ')
      byline.append(link(record.organization, '/research/?owner=' + encodeURIComponent(record.organization)))
    }
    const summary = document.createElement('p')
    summary.className = 'research-summary'
    if (record.summary) {
      summary.textContent = record.summary.length > 260 ? record.summary.slice(0, 255).trimEnd() + '…' : record.summary
    } else if (record.source_excerpt) {
      const label = document.createElement('strong')
      label.textContent = 'Abstract excerpt'
      summary.append(label, ' ', record.source_excerpt)
    } else if (record.doi) {
      summary.textContent = 'DOI ' + record.doi
    }
    const actions = document.createElement('div')
    actions.className = 'research-actions'
    const status = proof === 'related' ? 'Main result unchecked' : labels.get(proof)
    actions.append(link(status, local + '#proof', 'proof-status ' + proof))
    if (record.related_checks?.length) {
      actions.append(link('Related Lean check →', local + '#related-check', 'journal-link'))
    }
    if (/^https:\/\//.test(record.source_url) || record.source_url.startsWith('/research-proof/')) {
      const original = link('Original source ↗', record.source_url, 'journal-link')
      original.rel = 'external'
      actions.append(original)
    }
    row.append(metadata, title, byline, summary, actions)
    return row
  }

  function selectedFilters() {
    const params = new URLSearchParams()
    for (const key of fields) {
      const value = form.elements[key].value.trim()
      if (value) params.set(key, value)
    }
    if (authorName) params.set('author', authorName)
    return params
  }

  async function update(page = 1, moveFocus = false) {
    const request = ++generation
    const params = selectedFilters()
    if (!params.size && !catalog) return
    count.textContent = 'Searching…'
    try {
      catalog ??= loadCatalog()
      const records = await catalog
      if (request !== generation) return
      const words = normalize(params.get('q') || '').split(/\s+/)
      const doi = words.length === 1 && /^(?:https?:\/\/doi\.org\/)?10\.\d{4,9}\/\S+$/.test(words[0])
        ? words[0].replace(/^https?:\/\/doi\.org\//, '') : ''
      const results = records.filter(({ record, proof, text }) =>
        (!params.has('topic') || params.get('topic') === record.topic) &&
        (!params.has('kind') || params.get('kind') === record.kind) &&
        (!params.has('owner') || params.get('owner') === record.organization) &&
        (!params.has('status') || params.get('status') === proof) &&
        (!authorName || record.authors.includes(authorName)) &&
        (doi ? record.doi?.toLowerCase() === doi : words.every(word => text.includes(word)))
      )
      const pages = Math.ceil(results.length / pageSize)
      const current = Math.max(1, Math.min(page, pages))
      const offset = (current - 1) * pageSize
      list.replaceChildren(...results.slice(offset, offset + pageSize).map(resultRow))
      count.textContent = results.length === records.length
        ? `${results.length.toLocaleString('en-US')} records`
        : `${results.length.toLocaleString('en-US')} of ${records.length.toLocaleString('en-US')} records`
      author.hidden = !authorName
      author.textContent = authorName ? 'Author · ' + authorName : ''
      empty.hidden = results.length !== 0
      publications.hidden = !params.has('q')
      publications.href = '/?q=' + encodeURIComponent(params.get('q') || '')
      navigation.hidden = pages <= 1
      navigation.querySelector('span').textContent = `Page ${current} of ${pages}`
      const url = number => {
        const copy = new URLSearchParams(params)
        if (number > 1) copy.set('page', number)
        return '/research/' + (copy.size ? '?' + copy : '')
      }
      const previous = navigation.querySelector('[rel=prev]')
      const next = navigation.querySelector('[rel=next]')
      previous.hidden = current === 1
      previous.href = url(current - 1)
      next.hidden = current >= pages
      next.href = url(current + 1)
      if (moveFocus) {
        history.pushState(null, '', url(current))
        list.querySelector('h2 a')?.focus()
      } else {
        history.replaceState(null, '', url(current))
      }
    } catch {
      if (request !== generation) return
      catalog = undefined
      count.textContent = 'Search unavailable. Browse the directory by page.'
    }
  }

  function restore() {
    const query = new URLSearchParams(location.search)
    for (const key of fields) {
      const field = form.elements[key]
      field.value = query.get(key) || ''
      if (field.selectedIndex === -1) field.selectedIndex = 0
    }
    authorName = query.get('author') || ''
    if (query.size || catalog) update(Number(query.get('page')) || Number(list.dataset.page))
  }

  form.addEventListener('input', () => update())
  form.addEventListener('submit', event => {
    event.preventDefault()
    update()
  })
  form.addEventListener('reset', () => {
    authorName = ''
    requestAnimationFrame(() => update())
  })
  navigation.addEventListener('click', event => {
    const link = event.target.closest('a')
    if (!catalog || !link || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
    event.preventDefault()
    update(Number(new URL(link.href).searchParams.get('page')) || 1, true)
  })
  window.addEventListener('popstate', restore)
  form.hidden = false
  restore()
}
