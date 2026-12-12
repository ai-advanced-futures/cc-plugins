export const meta = {
  name: 'product-validate',
  description: 'Validate each PRD page against the knowledge graphs and plan the areas to explore again',
  whenToUse: 'Started by /product:validate with the page list and the source list. Reads only.',
  phases: [
    { title: 'Pages', detail: '1 agent for each PRD page: confirmed, or revisit with a reason', model: 'opus' },
    { title: 'Sources', detail: '1 agent for each 4 recent sources: what the PRD lacks', model: 'opus' },
    { title: 'Verify', detail: '1 agent for each 10 revisit pages tries to refute each one', model: 'opus' },
    { title: 'Plan', detail: '1 agent for each lens to revisit writes the explore prompt', model: 'opus' },
  ],
}

// The contract is in ../SKILL.md, "Reference". args:
//   {pages: [{id, type, title, status, path}], sources: [path], since, today}
// Each path is relative to the repository root. The result has exactly the keys
//   counts, revisit, gaps, confirmed, unverified, not_run, refuted, plans.
// Each page is in exactly 1 of confirmed, revisit, unverified, not_run, and refuted, so the
// 5 page counts add up to counts.pages.
// Agent count: pages + ceil(revisit / 10) + ceil(sources / 4) + lenses to revisit (10 at most).

const MODEL = 'opus'
const EFFORT = 'low'
const SOURCE_BATCH = 4
const VERIFY_BATCH = 10

const LENS_OF_TYPE = {
  Problem: 'problem',
  Persona: 'personas',
  Need: 'personas',
  Journey: 'journeys',
  Capability: 'capabilities',
  Scope: 'scope',
  Metric: 'success-metrics',
  Business: 'business-model',
  GTM: 'go-to-market',
  Risk: 'risks-assumptions',
  Experience: 'experience',
}
const LENSES = ['problem', 'personas', 'journeys', 'capabilities', 'scope', 'success-metrics',
  'business-model', 'go-to-market', 'risks-assumptions', 'experience']
const ISSUES = ['contradicted', 'outdated', 'incomplete', 'no-evidence']

const input = args || {}
const pages = Array.isArray(input.pages) ? input.pages : null
const sources = Array.isArray(input.sources) ? input.sources : null
if (!pages || !sources || !input.since || !input.today) {
  throw new Error('validate-workflow: args must be {pages: [...], sources: [...], since, today}')
}
for (const page of pages) {
  if (!page || !page.id || !page.type || !page.path) {
    throw new Error('validate-workflow: each page needs id, type, and path: ' + JSON.stringify(page))
  }
}

const GRAPHS = 'The file `.claude/knowledge.json` registers the knowledge graphs of this repository: '
  + 'each entry gives a graph name and a path. Do not use the graphs `prd` and `roadmap` as '
  + 'evidence, because the PRD cannot confirm itself. Cite a page as `<graph>:/<path in the graph>`, '
  + 'for example `knowledge:/sources/2026-01-15-kickoff.md`. Cite only a page that you read in '
  + 'this run. Read only. Change no file.'

const PAGE_SCHEMA = {
  type: 'object',
  properties: {
    verdict: { type: 'string', enum: ['confirmed', 'revisit'] },
    issue: { type: 'string', enum: ['none', ...ISSUES] },
    reason: { type: 'string' },
    citations: { type: 'array', items: { type: 'string' } },
    lens: { type: 'string', enum: LENSES },
  },
  required: ['verdict', 'issue', 'reason', 'citations', 'lens'],
}

function pagePrompt(page) {
  const lens = LENS_OF_TYPE[page.type]
  return [
    `Validate 1 page of the product requirements (PRD) against the knowledge graphs.`,
    ``,
    `The page: ${page.id} (${page.type}, status ${page.status || 'not given'}), "${page.title || ''}".`,
    `Its file: \`${page.path}\`. Read it first.`,
    ``,
    GRAPHS,
    ``,
    `Find evidence for or against what the page states. Search the graphs with Grep for the`,
    `key terms of the page, then read the pages that match. Start with the index of a graph, not`,
    `with each file of a directory. A page dated on or after ${input.since} is recent (today is`,
    `${input.today}); when a recent page and an older page disagree, the recent page wins.`,
    ``,
    `Give 1 verdict:`,
    `- \`confirmed\`, issue \`none\`: 1 graph page or more supports the page, and none disagrees.`,
    `  Give 1 citation or more.`,
    `- \`revisit\`, with 1 issue:`,
    `  - \`contradicted\`: a graph page states the opposite.`,
    `  - \`outdated\`: a recent graph page changes or replaces what the page states.`,
    `  - \`incomplete\`: the graphs hold a fact of this page's subject that the page lacks.`,
    `  - \`no-evidence\`: no graph page supports the page. Give no citation.`,
    ``,
    `The reason is 1 to 3 sentences and names what the evidence states.`,
    lens
      ? `The lens of this page is \`${lens}\`. Return it as \`lens\`.`
      : `Return as \`lens\` the 1 lens that an exploration of this page belongs to.`,
  ].join('\n')
}

const GAPS_SCHEMA = {
  type: 'object',
  properties: {
    gaps: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          title: { type: 'string' },
          issue: { type: 'string', enum: ['missing', 'contradicted', 'outdated'] },
          lens: { type: 'string', enum: LENSES },
          reason: { type: 'string' },
          related: { type: 'array', items: { type: 'string' } },
          citations: { type: 'array', items: { type: 'string' } },
        },
        required: ['title', 'issue', 'lens', 'reason', 'related', 'citations'],
      },
    },
  },
  required: ['gaps'],
}

function sourcePrompt(batch) {
  return [
    `Find what recent sources add that the product requirements (PRD) lack.`,
    ``,
    `The sources, each dated on or after ${input.since}:`,
    ...batch.map(path => `- \`${path}\``),
    ``,
    `The PRD bundle is \`docs/product/prd/\`. Read \`docs/product/prd/index.md\`, then the index`,
    `of each page type that a source is about, then only the pages that you compare.`,
    ``,
    GRAPHS,
    ``,
    `Read each source. Report a gap only for a product fact: a problem, a person, a need, a`,
    `journey, a capability, a scope choice, a metric, a business or market fact, a risk, or a`,
    `rule of the experience. A source about how the team builds the product is not a gap.`,
    `- \`missing\`: no PRD page holds the fact.`,
    `- \`contradicted\`: a PRD page states the opposite. Name the page ID in \`related\`.`,
    `- \`outdated\`: the source changes what a PRD page states. Name the page ID in \`related\`.`,
    ``,
    `Each gap has a short title, the lens it belongs to, a reason of 1 to 3 sentences, and the`,
    `source as a citation. Return an empty list when the PRD already holds each fact.`,
  ].join('\n')
}

const VERDICTS_SCHEMA = {
  type: 'object',
  properties: {
    verdicts: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          id: { type: 'string' },
          holds: { type: 'boolean' },
          reason: { type: 'string' },
          citations: { type: 'array', items: { type: 'string' } },
        },
        required: ['id', 'holds', 'reason', 'citations'],
      },
    },
  },
  required: ['verdicts'],
}

function verifyPrompt(batch) {
  return [
    `A first reader marked each PRD page below as one to revisit. Try to refute each finding.`,
    ``,
    ...batch.map(item => `- ${item.id} (\`${item.path}\`), issue \`${item.issue}\`: ${item.reason}`
      + (item.citations.length ? ` Citations: ${item.citations.join(', ')}.` : '')),
    ``,
    GRAPHS,
    ``,
    `For each finding, read the PRD page and each citation, then search the graphs yourself.`,
    `- \`holds: false\` when the citation does not state what the finding says, when the page`,
    `  already holds the fact, or, for \`no-evidence\`, when you find a graph page that supports`,
    `  the PRD page. Cite the page that refutes the finding.`,
    `- \`holds: true\` when you cannot refute the finding.`,
    `Return 1 verdict for each ID, with a reason of 1 sentence.`,
  ].join('\n')
}

const PLAN_SCHEMA = {
  type: 'object',
  properties: { prompt: { type: 'string' } },
  required: ['prompt'],
}

function planPrompt(lens, items) {
  return [
    `Write the opening prompt of 1 product exploration session. A person pastes it after the`,
    `command \`/product:explore ${lens}\`, and an analyst agent that did not see this run reads it.`,
    ``,
    `The findings to settle in the session:`,
    ...items.map(item => `- ${item.id}, \`${item.issue}\`: ${item.reason}`
      + (item.citations.length ? ` Citations: ${item.citations.join(', ')}.` : '')),
    ``,
    `The prompt states, in plain words and in 12 lines at most: which pages or topics to examine`,
    `again, what the evidence states for each with its citation, and the question that the`,
    `person must answer for each. It asks for no change that the findings do not support. Use`,
    `only the findings above, and read no file.`,
  ].join('\n')
}

function chunks(list, size) {
  const out = []
  for (let i = 0; i < list.length; i += size) out.push(list.slice(i, i + size))
  return out
}

const opts = extra => ({ model: MODEL, effort: EFFORT, ...extra })

// Pages and sources do not depend on each other, so the 2 fan-outs run together.
const sourceBatches = chunks(sources, SOURCE_BATCH)
log(`${pages.length} pages, ${sources.length} sources in ${sourceBatches.length} batches`)
const [pageResults, sourceResults] = await Promise.all([
  parallel(pages.map(page => () =>
    agent(pagePrompt(page), opts({ label: `page:${page.id}`, phase: 'Pages', schema: PAGE_SCHEMA })))),
  parallel(sourceBatches.map((batch, index) => () =>
    agent(sourcePrompt(batch), opts({ label: `sources:${index + 1}`, phase: 'Sources', schema: GAPS_SCHEMA })))),
])

const confirmed = []
const candidates = []
const not_run = []
pages.forEach((page, index) => {
  const result = pageResults[index]
  const base = { id: page.id, type: page.type, title: page.title || '', path: page.path }
  if (!result) {
    not_run.push({ ...base, kind: 'page', reason: 'the page agent returned no result' })
    return
  }
  const lens = LENS_OF_TYPE[page.type] || result.lens
  const citations = result.citations || []
  if (result.verdict === 'confirmed' && citations.length) {
    confirmed.push({ ...base, citations })
    return
  }
  // A `confirmed` verdict with no citation is not evidence, so the page goes to the verifier.
  const noCitation = result.verdict === 'confirmed'
  candidates.push({
    ...base,
    lens,
    issue: noCitation || result.issue === 'none' ? 'no-evidence' : result.issue,
    reason: noCitation ? 'The reader confirmed the page and gave no citation.' : result.reason,
    citations,
  })
})

const gaps = []
sourceBatches.forEach((batch, index) => {
  const result = sourceResults[index]
  if (!result) {
    not_run.push({ id: `sources:${index + 1}`, kind: 'sources', sources: batch,
      reason: 'the source agent returned no result' })
    return
  }
  for (const gap of result.gaps || []) {
    gaps.push({ id: `GAP-${String(gaps.length + 1).padStart(2, '0')}`, ...gap })
  }
})

// The verifier needs the full set of revisit pages to make batches of 10: a barrier.
phase('Verify')
const verifyBatches = chunks(candidates, VERIFY_BATCH)
const verifyResults = await parallel(verifyBatches.map((batch, index) => () =>
  agent(verifyPrompt(batch), opts({ label: `verify:${index + 1}`, phase: 'Verify', schema: VERDICTS_SCHEMA }))))

const revisit = []
const unverified = []
const refuted = []
verifyBatches.forEach((batch, index) => {
  const result = verifyResults[index]
  const byId = new Map(((result && result.verdicts) || []).map(verdict => [verdict.id, verdict]))
  for (const item of batch) {
    const verdict = byId.get(item.id)
    // A missing verdict is not a refutation.
    if (!verdict) unverified.push({ ...item, why_unverified: result ? 'the verifier gave no verdict for this page' : 'the verifier returned no result' })
    else if (verdict.holds) revisit.push(item)
    else refuted.push({ ...item, refuted_by: verdict.reason, refuted_citations: verdict.citations || [] })
  }
})

// 1 plan for each lens that has a revisit page or a gap: 10 lenses at most.
phase('Plan')
const byLens = new Map()
for (const item of [...revisit, ...gaps]) {
  if (!byLens.has(item.lens)) byLens.set(item.lens, [])
  byLens.get(item.lens).push(item)
}
const planLenses = LENSES.filter(lens => byLens.has(lens))
const planResults = await parallel(planLenses.map(lens => () =>
  agent(planPrompt(lens, byLens.get(lens)), opts({ label: `plan:${lens}`, phase: 'Plan', schema: PLAN_SCHEMA }))))
const plans = []
planLenses.forEach((lens, index) => {
  const result = planResults[index]
  const ids = byLens.get(lens).map(item => item.id)
  if (!result || !result.prompt) {
    not_run.push({ id: `plan:${lens}`, kind: 'plan', ids, reason: 'the plan agent returned no result' })
    return
  }
  plans.push({ lens, command: `/product:explore ${lens}`, ids, prompt: result.prompt })
})

const pagesNotRun = not_run.filter(item => item.kind === 'page').length
const counts = {
  pages: pages.length,
  confirmed: confirmed.length,
  revisit: revisit.length,
  unverified: unverified.length,
  not_run: pagesNotRun,
  refuted: refuted.length,
  sources: sources.length,
  gaps: gaps.length,
  other_not_run: not_run.length - pagesNotRun,
}
const sum = counts.confirmed + counts.revisit + counts.unverified + counts.not_run + counts.refuted
if (sum !== counts.pages) {
  throw new Error(`validate-workflow: the page counts add up to ${sum}, not to ${counts.pages}`)
}
log(`${counts.confirmed} confirmed, ${counts.revisit} revisit, ${counts.gaps} gaps, ${plans.length} plans`)

return { counts, revisit, gaps, confirmed, unverified, not_run, refuted, plans }
