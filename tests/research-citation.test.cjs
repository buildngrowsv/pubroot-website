const { test } = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const vm = require('node:vm')
const path = require('node:path')

const root = path.join(__dirname, '../_site_theme/static')
const script = fs.readFileSync(path.join(root, 'js/research-citation.js'), 'utf8')
const { items } = JSON.parse(fs.readFileSync(path.join(root, 'research-index.json'), 'utf8'))
const { originalCitations } = vm.runInNewContext(script + '\n;({ originalCitations })', {
  document: { querySelector: () => null }
})

test('each journal citation identifies its original work and credited authors', () => {
  const journals = items.filter(item => item.kind === 'Journal article')
  assert(journals.length > 0)
  for (const record of journals) {
    const { doi, title, authors, organization, published, volume, issue } = record
    const { bib, ris } = originalCitations({
      title, authors, journal: organization, date: published, volume, issue: issue === '0' ? '' : issue, doi
    })
    assert.match(bib, /^@article\{doi-[a-z0-9-]+,\n/)
    assert(bib.includes('  author = {' + authors.join(' and ') + '}'))
    assert(bib.includes('  journal = {' + organization + '}'))
    assert(bib.includes('  year = {' + published.slice(0, 4) + '}'))
    assert(bib.includes('  doi = {' + doi + '}'))
    assert(bib.includes('  url = {' + record.source_url + '}'))
    assert.equal(bib.includes('  number = {'), Boolean(issue && issue !== '0'))
    const lines = ris.trimEnd().split('\r\n')
    assert.equal(lines[0], 'TY  - JOUR')
    assert.equal(lines.at(-1), 'ER  -')
    assert(lines.includes('TI  - ' + title))
    assert(lines.includes('JO  - ' + organization))
    assert(lines.includes('DO  - ' + doi))
    assert(lines.includes('UR  - ' + record.source_url))
    assert.equal(lines.filter(line => line.startsWith('AU  - ')).length, authors.length)
    assert.equal(lines.some(line => line.startsWith('IS  - ')), Boolean(issue && issue !== '0'))
  }
})

test('protects mathematical titles and preserves particles and diacritics', () => {
  const { bib, ris } = originalCitations({
    title: 'A {1,3}-graph & its q_1 invariant', authors: ['S. von Bell', 'Mireille Bousquet-Mélou'],
    journal: 'Journal', date: '2026-01-03', volume: '1', issue: '', doi: '10.1234/abc'
  })
  assert(bib.includes('title = {{A \\{1,3\\}-graph \\& its q\\_1 invariant}}'))
  assert(ris.includes('AU  - von Bell, S.'))
  assert(ris.includes('AU  - Bousquet-Mélou, Mireille'))
  assert(!bib.includes('number ='))
  assert(!ris.includes('IS  -'))
})

test('conference citations identify the proceedings, publisher and page range', () => {
  const records = items.filter(row => row.kind === 'Conference paper')
  assert(records.length > 0)
  for (const row of records) {
    const { bib, ris } = originalCitations({ ...row, date: row.published, journal: row.organization })
    assert.match(bib, /^@inproceedings\{/)
    assert(bib.includes('booktitle = {' + row.conference + '}'))
    assert(bib.includes('publisher = {' + row.publisher + '}'))
    assert(bib.includes('pages = {' + row.pages.replace('–', '--') + '}'))
    assert(!bib.includes('journal ='))
    assert(ris.startsWith('TY  - CONF\r\n'))
    assert(ris.includes('T2  - ' + row.conference))
    assert(ris.includes('DO  - ' + row.doi))
  }
})
