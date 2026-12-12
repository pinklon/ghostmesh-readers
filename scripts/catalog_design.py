"""Reader archive presentation, grounded in the published catalog records.

This module changes navigation and editorial compression, not claim disposition.
Each short call below paraphrases a Reader's existing whyItMatters,
ghostMeshTakeaway, and evidenceReview/falsification text. The Reader itself is
the authority for the full argument and claim-level limits.
"""
from html import escape
import re


def _e(value):
    return escape(str(value), quote=True)


def paper_cover(source):
    """Original typographic art; never a captured or redistributed paper page."""
    if source.get('kind') != 'paper' or not re.fullmatch(r'arxiv:\d{4}\.\d{4,5}v\d+', source.get('identity', '')):
        raise ValueError('Paper cover requires a version-pinned arXiv identity')
    return ('<div class="gm-paper-cover" role="img" '
            'aria-label="Original Reader illustration of the paper\'s two selected cases, LLM personas and TabPFN distribution shift; not a page from the paper">'
            f'<span class="gm-paper-cover-id">ARXIV / {_e(source["identity"].removeprefix("arxiv:"))}</span>'
            '<div class="gm-paper-cover-cases"><span><small>01 / MODEL BEHAVIOR</small><strong>LLM<br>personas</strong></span>'
            '<span><small>02 / MODEL SHIFT</small><strong>TabPFN<br>distribution</strong></span></div>'
            '<span class="gm-paper-cover-footer">TWO CASES <b>↘</b> TWO RESEARCH QUESTIONS</span></div>')


# Reader-specific route labels and calls. These are recommendations to read or
# test, not verification labels. Keep the source-grounding checks below when
# adding a Reader; never infer a call from its category or claim count.
CALLS = {
    'more-skills-worse-agents': ('Test skill discovery, not file count', 'Watch the discovery and pruning argument at 01:42 and 14:19. Compare identical tasks with scoped skill indexes, measure selection errors and context cost, and preserve rarely used incident-response procedures.'),
    'when-every-ai-website-looks-good': (
        'Test usefulness before decoration', 'Apply the five design principles to one existing screen. Compare comprehension, task completion, accessibility and time to useful information, not visual polish alone.'),
    'offline-is-not-the-same-as-independent': (
        'Test the whole local boundary', 'Watch the privacy claim at 00:50 and tool actions at 04:33. Test outbound isolation, retrieval, memory correction and tool authorization before granting operational authority.'),
    'the-paper-is-not-the-experiment': (
        'Require the experiment receipt', 'Bind consequential claims to actual code, data and run logs, then assess integrity, completeness and scientific sufficiency separately. Run a bounded matched-harness replication before expanding controls.'),
    'the-second-brain-still-needs-a-judgment': (
        'The recommendation', 'The recommendation. Start with simple retrieval, including BM25. Preserve original records and their provenance. Represent decisions, qualifications, and supersession explicitly. Measure failures before adding semantic indexes or other infrastructure. A second brain should improve judgment, not merely accelerate recall.'),
    'the-cost-of-forgetting-where-the-tools-are': (
        'Test cost without losing discovery', 'Watch the micro-skills at 01:49 and tool pruning at 03:46. Compare billed cost and accepted work while deliberately requiring a rarely used authorized tool.'),
    'the-router-is-not-the-organization': (
        'Test the operating boundary', 'Watch the router-worker separation at 02:00 and the watchdog at 08:56. Compare accepted work, interruption recovery and total cost before adopting the architecture.'),
    'the-success-hid-the-failure': (
        'Worth studying', 'Watch the hidden execution friction at 08:38 and Skill Doctor at 13:47. Test one recurring GhostMesh instruction defect against existing receipts before adding continuous grading.'),
    'what-arete-27b-bias-test-measures': (
        'Worth studying', 'Keep Arete as a candidate for a controlled comparison. Compare it with base Qwen under the same inference settings and have reviewers score factual coverage, unsupported assertions, refusals, and framing separately.'),
    'when-code-gets-cheap-where-does-the-work-wait': (
        'Worth studying', 'Watch Raji on review and testing at 03:16 and Pando at 04:39. Use the evidence to decide which stage of your own delivery flow to measure.'),

    'a-model-that-says-yes-is-not-necessarily-a-model-that-knows': ('Test findings, not compliance', 'Compare refusal-suppressed and base models on identical authorized tasks; measure confirmed findings, tool safety, latency and false positives.'),
    'the-cockpit-is-not-the-control-plane': ('Pilot the cockpit, not the authority', 'Compare worktrees, browser annotation and reviewed changes on a disposable task; keep durable ownership and completion outside the interface.'),
    'the-session-count-is-not-the-system': ('Watch workflow, not volume', 'Borrow bounded tasks, critical review and read-only loops; treat session counts as self-report and test whether automation saves actual owner attention.'),
    'the-model-is-not-the-demonstration': ('Test the complete task', 'Treat Kimi benchmark and narrated demo claims as reasons for a pinned trial, then compare accepted work, full cost and review authority.'),
    'ask-for-the-outcome-keep-the-boundary': ('Watch selectively', 'Try the frames on one low-risk task. The top-one-percent label is not measured evidence.'),
    'make-good-work-inspectable': ('Watch the failure story', 'Judge the result by inspectable application behavior, not commit volume.'),
    'a-challenge-is-not-a-verdict': ('Try on a consequential choice', 'Use an AI objection as a candidate for checking, never as a verdict.'),
    'the-score-is-not-the-system': ('Study the environment', 'Keep reward signals, permission and persistent state separate in the evaluation.'),
    'the-inbox-was-a-boundary': ('Study the incident boundary', 'Treat a retrieved page as evidence, never as permission for credential actions.'),
    'the-agent-a-company-owns': ('Investigate before adopting', 'Test permission, replay, memory isolation and portability with synthetic cases.'),
    'autonomy-needs-an-interface': ('Run a bounded comparison', 'Make the accountable owner and permission scope visible at each agent handoff.'),
    'when-software-becomes-legible': ('Investigate one fixture', 'Compare reconstructed rules with known source and observed behavior.'),
    'when-agents-become-the-customer': ('Test service boundaries', 'Keep billing principal, caller identity and service authorization explicit.'),
    'the-scan-never-reached-the-login': ('Study a stalled run', 'Separate a proposed scan, a tool call, a completed run and a verified finding.'),
    'the-key-was-the-boundary': ('Watch the incident scope', 'Contain exposed credentials at their issuer; attacker attribution remains unresolved.'),
    'the-microscope-is-not-a-soul': ('Investigate the boundary', 'Keep mechanisms, welfare hypotheses and operational authority separate.'),
    'the-funnel-is-not-the-frontier': ('Use as a prompt, not a ranking', 'Compare bounded tasks instead of ranking people with an unmeasured population estimate.'),
    'the-fleet-does-not-prove-the-forecast': ('Study the cases', 'Separate reported fleet behavior and lab results from the predicted agent internet.'),
    'a-scenario-is-not-a-singularity': ('Watch the bounded evidence', 'Treat the physics score as a calculation result and the $44.4 trillion scenario as conditional.'),
    'the-test-must-name-its-target': ('Use for evaluation design', 'Test grounded use and changed premises before assigning a broad understanding label.'),
    'the-parallel-result-is-not-the-product': ('Study before migrating', 'Reproduce quality, latency and cost on your own workload before changing the product stack.'),
    'the-experiment-ran-did-the-research-advance': ('Study the evaluation', 'Separate completed engineering from research judgment; two selected cases cannot set a universal ceiling.'),
    'the-list-is-the-business-claim': ('Interesting, unproven', 'Treat an agent-assisted lead list as a hypothesis with a data-rights ledger.'),
    'the-label-the-box-and-the-bargain': ('Watch selectively', 'Keep AGI labels, control evidence and digital welfare questions in separate records.'),
    'the-warning-is-not-a-ballot-ruling': ('Watch selectively', 'Test the warning against the original letters; a likely match list is not itself a ballot ruling.'),
    'the-threshold-is-a-claim-not-a-test': ('Watch selectively', 'Ask what human-outcome test establishes each proposed danger threshold.'),
    'the-brakes-need-a-test': ('Watch selectively', 'Ask whether a warning reaches a named threshold, a decision and an outside retest.'),
    'the-grader-is-part-of-the-harness': ('Test the grader first', 'Use held-out tasks and an outside outcome check before accepting an adaptive harness gain.'),
    'the-stop-button-is-outside-the-chat': ('Test the stop surface', 'Limit agent authority, inspect the real outcome and verify that active work and future access have stopped.'),
    'the-boundary-is-bigger-than-the-box': ('Test the whole boundary', 'Compare a real task locally and in the cloud, then inspect network paths, tool access and total cost.'),
    'the-commit-is-not-the-control': ('Test the acceptance path', 'Measure useful changes safely accepted and reversible, not merges per second alone.'),
    'the-engine-is-not-the-service': ('Test the whole service', 'Measure verified useful tokens, first-token latency and recovery under your own workload before choosing a serving stack.'),
    'the-missing-step-is-not-more-intelligence': ('Separate the evidence', 'Credit the bounded scientific achievement; ask separately for a tested AGI forecast, patient outcome and binding deployment authority.'),
    'when-a-successful-run-is-still-waiting': ('Inspect the outcome', 'A successful run callback can still leave work waiting; correlate the run and state before calling the user’s task complete.'),
    'the-page-is-part-of-the-proof': ('Test the review surface', 'Ask whether the richer page exposes source, alternatives and export behavior well enough to catch consequential mistakes.'),
    'the-harness-keeps-the-receipt': ('Thin the scaffold, keep the boundary', 'Compare coding quality and cost, then verify authority and exact effects before simplifying a consequential workflow.'),
    'the-operator-is-part-of-the-denominator': ('Test the service, not the chip', 'Compare accepted task quality, latency tails, isolation and full cost on your workload.'),
    'unsupervised-is-a-permission': ('Grant one action tier', 'Earn autonomy on a versioned workflow with effect readback, exception handling and an operator stop.'),
    'a-wallet-is-not-a-mandate': ('Bound the purchase', 'Test a policy-limited machine payment before considering wider wallet authority or financial action.'),
    'the-fleet-needs-a-control-plane': ('Test the operator surface', 'Compare accepted work, review time, shared effects and recovery before increasing the agent count.'),
    'what-a-swarm-makes-us-see': ('Inspect the visual evidence', 'Compare sampled frames with the creator’s mathematical account; neither establishes continuous convergence or a measured perceptual effect.'),
}


def written_editorial_cover(reader):
    """Use original editorial art for written Readers 76+ and video listings 86+."""
    order = reader.get('editorialOrder', -1)
    written = reader['source'].get('kind') in {'article', 'repository', 'paper'}
    if not ((written and order >= 75) or (reader['source'].get('platform') == 'YouTube' and order >= 85)):
        return None
    number = reader['editorialOrder'] + 1
    return (f'<img class="gm-reader-cover" src="/reader{number}/og.png" '
            'width="1200" height="630" loading="lazy" decoding="async" '
            f'alt="Original GhostMesh editorial artwork: {_e(reader["title"])}">')


def _poster(reader):
    # Reader 71 is a written-source investigation; use its approved original
    # GhostMesh artwork rather than the generic plain-text article fallback.
    if reader['slug'] == 'claude-lean-and-the-riemann-hypothesis':
        return ('<img class="r71-card-cover" src="/reader71/square.png" '
                'width="800" height="800" loading="lazy" decoding="async" '
                'alt="GhostMesh Reader 71 editorial thumbnail: Claude, Lean, and the Riemann Hypothesis. Conceptual illustration, not a proof diagram.">')
    cover = written_editorial_cover(reader)
    if cover and reader["source"].get("platform") != "YouTube":
        return cover
    source = reader['source']
    if source.get('kind') in {'article', 'repository'}:
        return (f'<div class="gm-archive-source-unknown">{_e(source["publisher"])}<br>'
                f'{_e(source["title"])}</div>')
    if source.get('kind') == 'paper':
        return paper_cover(source)
    platform = source.get('platform', 'YouTube')
    aspect = source.get('mediaAspect')
    if platform not in {'YouTube', 'Instagram'} or aspect not in {'16:9', '9:16', '1:1', 'unknown'}:
        raise ValueError('Unsupported catalog source shape')
    if aspect == 'unknown' and not source.get('unknownAspectPlayerApproved'):
        return '<div class="gm-archive-source-unknown">Source shape unverified. Open the Reader for the original link.</div>'
    source_id = source.get('videoId') if platform == 'YouTube' else source.get('shortcode')
    pattern = r'[A-Za-z0-9_-]{11}' if platform == 'YouTube' else r'[A-Za-z0-9_-]+'
    if not isinstance(source_id, str) or not re.fullmatch(pattern, source_id):
        raise ValueError('Unsafe catalog source ID')
    preview = cover or (f'<img src="https://i.ytimg.com/vi/{_e(source_id)}/hqdefault.jpg" loading="lazy" decoding="async" referrerpolicy="no-referrer" alt="">'
               if platform == 'YouTube' else '<span class="gm-home-source-fallback">Original Instagram Reel<br>Source image unavailable</span>')
    return (f'<div class="gm-library-frame gm-archive-source-frame" data-home-player data-source-platform="{_e(platform)}" '
            f'data-source-id="{_e(source_id)}" data-gm-aspect="{_e(aspect)}">'
            f'{preview}<button type="button" data-home-play hidden>Play original here</button></div>')


def card(reader, number=None):
    """One complete, linkable archive entry; caller controls order and heading context."""
    slug = reader['slug']
    if not reader.get('whyItMatters') or not reader.get('ghostMeshTakeaway'):
        raise ValueError(f'Reader lacks source guidance: {slug}')
    # New Readers author their archive recommendation in their existing catalog
    # record. Historical curated calls remain unchanged; no per-Reader code edit.
    if 'archiveCall' in reader:
        archive_call = reader['archiveCall']
        if (not isinstance(archive_call, dict) or set(archive_call) != {'label', 'text'}
                or not all(isinstance(archive_call[k], str) and archive_call[k].strip()
                           for k in ('label', 'text'))
                or len(archive_call['label']) > 90 or not 40 <= len(archive_call['text']) <= 600):
            raise ValueError(f'Reader archiveCall needs a short label and a source-grounded 40-600 character recommendation: {slug}')
        call_label, call = archive_call['label'], archive_call['text']
    elif slug in CALLS:
        call_label, call = CALLS[slug]
    else:
        raise ValueError(f'Reader missing archiveCall in content/catalog.json: {slug}')
    unverified = sum(claim['status'] == 'unverified' for claim in reader['claims'])
    total = len(reader['claims'])
    written = reader['source'].get('kind') in {'paper', 'article', 'repository'}
    platform = reader['source']['kind'] if written else reader['source'].get('platform', 'YouTube')
    number = number if number is not None else reader['editorialOrder'] + 1
    search_text = ' '.join([reader['title'], reader['overview'], reader['category'], *reader['tags'], call_label, call])
    tags = ''.join(f'<span>{_e(tag)}</span>' for tag in reader['tags'])
    return (
        f'<article class="gm-card gm-archive-entry gm-library-card" data-category="{_e(reader["category"])}" '
        f'data-tags="{_e(" ".join(reader["tags"]))}" data-search="{_e(search_text)}" '
        f'data-date="{_e(reader["published"])}" data-rank="{_e(reader.get("rank", reader["editorialOrder"]))}">'
        f'<div class="gm-archive-index" aria-hidden="true">{int(number):02d}</div>'
        '<div class="gm-library-copy gm-archive-copy">'
        f'<p class="gm-archive-meta">{_e(reader["category"])} <span aria-hidden="true">/</span> {_e(reader["published"])}</p>'
        f'<h3><a href="/{_e(slug)}/">{_e(reader["title"])}</a></h3>'
        f'<p class="gm-archive-audience">{_e(reader["whyItMatters"])}</p>'
        '<div class="gm-archive-judgment">'
        f'<span class="gm-archive-call-label">{_e(call_label)}</span><p>{_e(call)}</p></div>'
        f'<p class="gm-archive-evidence">Mapped evidence: <strong>{_e(reader["evidenceState"])}</strong> '
        f'<span aria-hidden="true">·</span> {unverified} of {total} mapped claims unverified. '
        'These labels are claim-level, not an article-wide verification score.</p>'
        f'<p class="gm-archive-tags" aria-label="Topics">{tags}</p>'
        '<div class="gm-library-actions gm-archive-actions">'
        f'<a href="/{_e(slug)}/">Read the deconstruction <span aria-hidden="true">↗</span></a>'
        f'<a href="{_e(reader["source"]["url"])}">Original {_e(platform)} source <span aria-hidden="true">↗</span></a>'
        '</div></div>'
        f'<div class="gm-archive-visual"><span>{"Original source / direct link" if written else "Source shape unverified / opt-in player" if reader["source"].get("unknownAspectPlayerApproved") else "Original source / opt-in player"}</span>{_poster(reader)}</div>'
        '</article>'
    )


def _topic_links(categories, current=None):
    links = ['<a href="/readers/"' + (' aria-current="page"' if current is None else '') + '>All Readers</a>']
    for index, category in enumerate(categories):
        links.append(f'<a href="/readers/categories/{index}/"' +
                     (' aria-current="page"' if category == current else '') +
                     f'>{_e(category)}</a>')
    return '<nav class="gm-archive-topics" aria-label="Browse by category">' + ''.join(links) + '</nav>'


def _filters(readers, categories):
    tags = sorted({tag for reader in readers for tag in reader['tags']})
    return (
        '<form class="gm-filters gm-archive-filters" role="search">'
        '<label class="gm-search-field" for="search">Find a Reader'
        '<input type="search" id="search" autocomplete="off" placeholder="Try an idea, question or source"></label>'
        '<div class="gm-filter-row">'
        '<label for="category">Category<select id="category"><option value="">All</option>' +
        ''.join(f'<option>{_e(category)}</option>' for category in categories) + '</select></label>'
        '<label for="tag">Topic<select id="tag"><option value="">All</option>' +
        ''.join(f'<option>{_e(tag)}</option>' for tag in tags) + '</select></label>'
        '<label for="sort">Order<select id="sort"><option value="recent">Latest first</option>'
        '<option value="relevance">Editorial order</option><option value="title">Title A–Z</option></select></label>'
        '<button class="gm-reset" type="reset">Clear</button></div></form>'
    )


def archive(readers, categories):
    """Body for /readers/, including no-JS paths and existing catalog.js hooks."""
    entries = ''.join(card(reader, index) for index, reader in enumerate(readers, 1))
    return (
        '<div class="gm-archive">'
        '<header class="gm-archive-hero"><p class="gm-kicker">GhostMesh / complete Reader archive</p>'
        '<h1>Choose a question worth examining.</h1>'
        f'<p>{len(readers)} public deconstructions. Each pairs a source with an editorial call, a claim register and explicit limits. Start with a topic or search the article text.</p>'
        '</header>'
        + _topic_links(categories) +
        '<div class="gm-archive-tools">' + _filters(readers, categories) +
        '<div class="gm-result-bar"><p id="result-count" role="status" aria-live="polite">' +
        str(len(readers)) + ' Readers</p><p>Search covers this published Reader library only. Article text is included when JavaScript is available.</p></div></div>'
        '<noscript><p class="gm-archive-noscript">Search and sorting require JavaScript. All Readers appear below, and the category links above work without it.</p></noscript>'
        '<section aria-label="Reader results"><div class="gm-archive-list" id="catalog-results">' + entries + '</div></section>'
        '</div><script src="/assets/catalog.js" defer></script><script src="/assets/home-player.js" defer></script>'
    )


def category(readers, categories, selected):
    """Body for a static category page; every entry remains accessible without JS."""
    chosen = [reader for reader in readers if reader['category'] == selected]
    return (
        '<div class="gm-archive gm-archive-category">'
        f'<header class="gm-archive-hero"><p class="gm-kicker">GhostMesh / Reader category</p><h1>{_e(selected)}</h1>'
        f'<p>{len(chosen)} public Reader' + ('s' if len(chosen) != 1 else '') +
        ' in this category. Open any deconstruction to see its source and claim-level limits.</p></header>'
        + _topic_links(categories, selected) +
        '<section aria-label="Category Readers"><div class="gm-archive-list">' +
        (''.join(card(reader, index) for index, reader in enumerate(chosen, 1)) or '<p>No Reader is currently classified here.</p>') +
        '</div></section></div><script src="/assets/home-player.js" defer></script>'
    )
