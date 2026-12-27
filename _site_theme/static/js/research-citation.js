// Build exports from the source metadata already visible on the record page.
function originalCitations({ title, authors, journal, date, volume, issue, doi, conference, publisher, pages }) {
  const year = date.slice(0, 4)
  const url = 'https://doi.org/' + doi
  const key = 'doi-' + doi.replace(/[^a-z0-9]+/gi, '-')
  const escapeBib = value => value.replace(/[\\{}$&#%_~^]/g, character => {
    if (character === '\\') return '\\textbackslash{}'
    if (character === '~') return '\\textasciitilde{}'
    if (character === '^') return '\\textasciicircum{}'
    return '\\' + character
  })
  const fields = [
    ['title', title], ['author', authors.join(' and ')],
    ['journal', conference ? '' : journal], ['booktitle', conference], ['publisher', publisher],
    ['pages', pages?.replace('–', '--')],
    ['year', year], ['volume', volume], ['number', issue], ['doi', doi], ['url', url]
  ]
  const bib = fields.filter(([, value]) => value)
    .map(([field, value]) => {
      const text = escapeBib(value)
      return '  ' + field + ' = {' + (field === 'title' ? '{' + text + '}' : text) + '}'
    })
  const risName = author => {
    if (author.includes(',')) return author
    const words = author.split(/\s+/)
    const family = [words.pop()]
    while (words.length > 1 && /^(?:de|del|der|di|du|el|la|van|von)$/i.test(words.at(-1))) {
      family.unshift(words.pop())
    }
    return words.length ? family.join(' ') + ', ' + words.join(' ') : family[0]
  }
  const [firstPage, lastPage] = pages?.split('–') || []
  const lines = [
    ['TY', conference ? 'CONF' : 'JOUR'], ['TI', title], ...authors.map(author => ['AU', risName(author)]),
    ['JO', conference ? '' : journal], ['T2', conference], ['PB', publisher],
    ['SP', firstPage], ['EP', lastPage], ['PY', year], ['DA', date.replaceAll('-', '/')],
    ['VL', volume], ['IS', issue], ['DO', doi], ['UR', url]
  ]
  const ris = lines.filter(([, value]) => value).map(([tag, value]) => tag + '  - ' + value)
  return {
    bib: (conference ? '@inproceedings{' : '@article{') + key + ',\n' + bib.join(',\n') + '\n}\n',
    ris: ris.join('\r\n') + '\r\nER  - \r\n'
  }
}

const citation = document.querySelector('.citation')
if (citation) {
  const source = document.querySelector('.research-record')
  const read = selector => source.querySelector(selector)?.textContent.trim() || ''
  const doi = read('[data-doi]')
  const exports = originalCitations({
    title: read('h1'),
    authors: Array.from(source.querySelectorAll('[data-author]'), node => node.textContent.trim()),
    journal: read('[data-organization]'),
    conference: read('[data-conference]'),
    publisher: read('[data-publisher]'),
    pages: read('[data-pages]'),
    date: source.querySelector('.record-source time')?.dateTime || '',
    volume: read('[data-volume]'),
    issue: read('[data-issue]'),
    doi
  })
  for (const link of citation.querySelectorAll('[data-format]')) {
    const format = link.dataset.format
    link.download = 'doi-' + doi.replace(/[^a-z0-9]+/gi, '-') + '.' + format
    link.href = 'data:text/plain;charset=utf-8,' + encodeURIComponent(exports[format])
  }
  citation.hidden = false
}
