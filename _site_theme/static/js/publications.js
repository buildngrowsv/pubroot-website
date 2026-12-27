const ICON_MAP = {
  'brain': 'brain', 'cpu': 'cpu', 'wrench': 'wrench', 'globe': 'globe',
  'bar-chart': 'bar-chart-3', 'function': 'sigma', 'atom': 'atom', 'flask': 'flask-conical',
  'layers': 'microscope', 'dna': 'dna', 'heart-pulse': 'heart-pulse', 'cog': 'settings',
  'globe-alt': 'globe-2', 'trending-up': 'trending-up', 'users': 'users',
  'book-open': 'book-open', 'bug': 'bug', 'chart-bar': 'bar-chart-3',
  'shield': 'shield'
};

/**
 * Creates an inline SVG string for a Lucide icon.
 * Used when building journal pill HTML dynamically — we insert the
 * <i data-lucide="..."> element and then call lucide.createIcons()
 * to render it. Falls back to a file-text icon if the name isn't mapped.
 */
function getLucideIconTag(journalIconSlug) {
  const lucideName = ICON_MAP[journalIconSlug] || 'file-text';
  return `<i data-lucide="${lucideName}" style="width:16px;height:16px;"></i>`;
}

window.addEventListener('DOMContentLoaded', async () => {
  /* ---- Load journals.json and build navigation ---- */
  let journalsData = {};
  try {
    const resp = await fetch('/journals.json');
    if (resp.ok) {
      const data = await resp.json();
      journalsData = data.journals || {};
    }
  } catch (e) {
    console.warn('Could not load journals.json:', e);
  }

  const pillsContainer = document.getElementById('journal-pills');
  const subbar = document.getElementById('topic-subbar');

  /* Build journal pills from the loaded data.
     Uses Lucide icon tags instead of emojis — after all pills are
     inserted, we call lucide.createIcons() to render the SVGs.
     prior-art is excluded from homepage pills — it has its own
     /priorroot/ page and nav entry. */
  Object.entries(journalsData).forEach(([slug, journal]) => {
    if (slug === 'prior-art') return;
    const btn = document.createElement('button');
    btn.className = 'journal-pill';
    btn.dataset.journal = slug;
    btn.setAttribute('aria-pressed', 'false');
    const iconHtml = getLucideIconTag(journal.icon);
    btn.innerHTML = `<span class="journal-icon">${iconHtml}</span>`;
    btn.append(journal.display_name);
    btn.title = journal.description || '';
    pillsContainer.appendChild(btn);
  });

  /* Render Lucide icons in the dynamically created pills */
  if (typeof lucide !== 'undefined') {
    lucide.createIcons();
  }

  /* ---- Click handlers for journal pills ---- */
  pillsContainer.addEventListener('click', (e) => {
    const pill = e.target.closest('.journal-pill');
    if (!pill) return;

    /* Update active state on journal pills */
    pillsContainer.querySelectorAll('.journal-pill').forEach(p => {
      p.classList.remove('active');
      p.setAttribute('aria-pressed', 'false');
    });
    pill.setAttribute('aria-pressed', 'true');
    pill.classList.add('active');

    const journalSlug = pill.dataset.journal;

    if (journalSlug === 'all') {
      /* "All Journals" — hide topic sub-bar, show all papers */
      subbar.innerHTML = '';
      subbar.classList.remove('visible');
      filterPapers(null);
    } else {
      /* Show topics for this journal */
      const journal = journalsData[journalSlug];
      if (!journal || !journal.topics) return;

      subbar.innerHTML = '';
      /* "All in Journal" pill */
      const allBtn = document.createElement('button');
      allBtn.className = 'topic-pill active';
      allBtn.setAttribute('aria-pressed', 'true');
      allBtn.dataset.category = journalSlug;
      allBtn.textContent = `All ${journal.display_name}`;
      subbar.appendChild(allBtn);

      Object.entries(journal.topics).forEach(([topicSlug, topic]) => {
        const btn = document.createElement('button');
        btn.className = 'topic-pill';
        btn.setAttribute('aria-pressed', 'false');
        btn.dataset.category = `${journalSlug}/${topicSlug}`;
        btn.textContent = topic.display_name;
        btn.title = topic.description || '';
        subbar.appendChild(btn);
      });

      subbar.classList.add('visible');
      filterPapers(journalSlug);
    }
  });

  /* ---- Click handlers for topic pills (sub-bar) ---- */
  subbar.addEventListener('click', (e) => {
    const pill = e.target.closest('.topic-pill');
    if (!pill) return;

    subbar.querySelectorAll('.topic-pill').forEach(p => {
      p.classList.remove('active');
      p.setAttribute('aria-pressed', 'false');
    });
    pill.setAttribute('aria-pressed', 'true');
    pill.classList.add('active');

    const cat = pill.dataset.category;
    filterPapers(cat);
  });

  /**
   * Filter paper cards by category.
   * - null = show all
   * - "ai" = show all papers in the "ai" journal (category starts with "ai/")
   * - "ai/llm-benchmarks" = show only that specific topic
   *
   * Papers have a data-category attribute set by Hugo (e.g., "ai/llm-benchmarks").
   * We match by prefix for journal-level filtering, or exact for topic-level.
   */
  function filterPapers(category) {
    const cards = document.querySelectorAll('.paper-card');
    cards.forEach(card => {
      const paperCat = card.dataset.category || '';
      if (!category) {
        card.style.display = '';
      } else if (category.includes('/')) {
        /* Exact topic match */
        card.style.display = paperCat === category ? '' : 'none';
      } else {
        /* Journal prefix match */
        card.style.display = paperCat.startsWith(category + '/') ? '' : 'none';
      }
    });

    /* Update empty state visibility */
    const visibleCards = document.querySelectorAll('.paper-card:not([style*="display: none"])');
    const emptyState = document.querySelector('.empty-state');
    if (emptyState) {
      emptyState.style.display = visibleCards.length === 0 ? '' : 'none';
    }
  }
});
