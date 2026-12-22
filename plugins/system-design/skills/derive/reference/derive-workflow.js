export const meta = {
  name: 'system-design-derive',
  description: 'Review batches of old spec files for the system-design graph: 1 agent proposes design facts, and 1 adversarial judge tries to refute each one',
  whenToUse: 'Started by /system-design:derive with the batches of 1 review call. Reads only.',
  phases: [
    { title: 'Extract', detail: '1 agent for each batch: decide from the spec text, then check only the survivors in the code' },
    { title: 'Judge', detail: '1 adversarial agent for each batch with a candidate tries to refute each candidate' },
  ],
}

// args:
//   {corpus, graph, index, bar: [path], method, code: [path], records: [path],
//    batches: [{name, files: [file name in the corpus folder]}], settled: [{id, type, title}],
//    width, extract_effort, judge_effort}
// corpus and graph are folders, relative to the repository root. bar and code hold 1 path or
// more. records and settled can be empty lists. width is 1 to 8, and 4 with no value.
// extract_effort is high with no value. With no judge_effort, the judge has the effort of the
// session.
// The result has exactly the keys
//   counts, kept, link_only, dropped, ledger, unverified, not_run.
// kept, link_only and unverified hold candidates, each with `batch`. dropped holds
// {id, batch, title, test, reason}. ledger holds {file, batch, disposition, where, reason,
// candidates}. not_run holds {batch, files, why} for a batch with no result of its extractor,
// and {batch, file, why} for a file that the extractor did not name.
// A spec with candidates and no keep gets the place of its fact when a link-only, or a drop by
// Test 1 or as a duplicate, names where the fact is recorded: in-system-design for an ID, a row
// key, a candidate id, a page link or a path in the graph folder, else in-other-record. It gets below-bar when
// the judge dropped each candidate and no drop names a place, and unverified else.
// Each candidate is in exactly 1 of kept, link_only, dropped, and unverified. Each spec file
// is in exactly 1 ledger entry or in not_run, so the counts of counts.dispositions plus
// counts.specs_not_run add up to counts.specs.
// Agent count: 2 for each batch at most, 1 extractor and then 1 judge of its candidates.
// Not more than `width` agents run at 1 time.

const DISPOSITIONS = ['candidate', 'in-system-design', 'in-other-record', 'superseded', 'not-built', 'below-bar']
// QualityScenario is not in the list, because its page needs a citation of the PRD and an
// importance rating, and a spec has no source for them. The prompt sends it to an open-row.
const TYPES = ['Component', 'Interface', 'DataEntity', 'Convention', 'TechnicalRisk', 'Deferred', 'Assumption',
  'DeploymentNode', 'GlossaryTerm', 'decision-row', 'open-row', 'update-existing', 'adr-needed']
const VERDICTS = ['keep', 'link-only', 'drop']
const DROP_TESTS = ['0', '1', '2', '3', '4', 'provenance', 'adr-bar', 'update', 'duplicate']

const STRINGS = { type: 'array', items: { type: 'string' } }
const CANDIDATE = {
  id: { type: 'string' },
  type: { type: 'string', enum: TYPES },
  title: { type: 'string' },
  claim: { type: 'string' },
  fields: { type: 'object' },
  evidence: STRINGS,
  specs: STRINGS,
  later_change: { type: 'string' },
  existing_page: { type: 'string' },
}
// The judge can correct each key of a candidate but `id` and `specs`.
const CORRECTABLE = Object.keys(CANDIDATE).filter(key => key !== 'id' && key !== 'specs')

const EXTRACT_SCHEMA = {
  type: 'object',
  properties: {
    specs: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          file: { type: 'string' },
          disposition: { type: 'string', enum: DISPOSITIONS },
          where: STRINGS,
          reason: { type: 'string' },
          candidates: STRINGS,
        },
        required: ['file', 'disposition', 'where', 'reason', 'candidates'],
      },
    },
    candidates: {
      type: 'array',
      items: { type: 'object', properties: CANDIDATE, required: Object.keys(CANDIDATE) },
    },
  },
  required: ['specs', 'candidates'],
}

const JUDGE_SCHEMA = {
  type: 'object',
  properties: {
    verdicts: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          id: { type: 'string' },
          verdict: { type: 'string', enum: VERDICTS },
          test: { type: 'string', enum: ['', ...DROP_TESTS] },
          reason: { type: 'string' },
          checked: STRINGS,
          recorded_in: STRINGS,
          corrected: {
            anyOf: [
              { type: 'null' },
              { type: 'object', properties: Object.fromEntries(CORRECTABLE.map(key => [key, CANDIDATE[key]])) },
            ],
          },
        },
        required: ['id', 'verdict', 'test', 'reason', 'checked', 'recorded_in', 'corrected'],
      },
    },
  },
  required: ['verdicts'],
}

const input = args || {}
const list = value => (Array.isArray(value) ? value : [])
const isText = value => typeof value === 'string' && value.trim() !== ''
const isTexts = (value, least) => Array.isArray(value) && value.length >= least && value.every(isText)

function refuse(why) {
  throw new Error('derive-workflow: args must be {corpus, graph, index, bar: [...], method, code: [...], '
    + `records: [...], batches: [...], settled: [...]}: ${why}`)
}
// A Workflow call can give the JSON text of the object in place of the object.
if (typeof input !== 'object' || Array.isArray(input)) refuse('args is not 1 object. Pass the object, not its JSON text')
for (const key of ['corpus', 'graph', 'index', 'method']) {
  if (!isText(input[key])) refuse(`${key} must be a path`)
}
if (!isTexts(input.bar, 1)) refuse('bar must hold 1 path or more')
if (!isTexts(input.code, 1)) refuse('code must hold 1 path or more')
if (!isTexts(input.records, 0)) refuse('records must be a list of paths, and it can be empty')
if (!Array.isArray(input.batches)) refuse('batches must be a list')
if (!Array.isArray(input.settled)
  || !input.settled.every(item => item && isText(item.id) && isText(item.type) && isText(item.title))) {
  refuse('settled must be a list, and each entry needs id, type and title')
}
const WIDTH = input.width === undefined || input.width === null ? 4 : input.width
if (!Number.isInteger(WIDTH) || WIDTH < 1 || WIDTH > 8) refuse('width must be an integer from 1 to 8')
function effortOf(key) {
  const value = input[key]
  if (value === undefined || value === null || value === '') return ''
  if (!isText(value)) refuse(`${key} must be the name of an effort`)
  return value
}
const EXTRACT_EFFORT = effortOf('extract_effort') || 'high'
const JUDGE_EFFORT = effortOf('judge_effort')

const CORPUS = input.corpus.replace(/\/+$/, '')
const GRAPH = input.graph.replace(/\/+$/, '')
const batches = input.batches
const usedNames = new Set()
const usedFiles = new Set()
for (const batch of batches) {
  if (!batch || !isText(batch.name) || !isTexts(batch.files, 1)) {
    throw new Error(`derive-workflow: each batch needs name and files: ${JSON.stringify(batch)}`)
  }
  // A name is the start of each candidate id, and a second review of a file costs 1 more agent.
  if (usedNames.has(batch.name)) {
    throw new Error(`derive-workflow: each batch needs name and files: 2 batches have the name ${batch.name}`)
  }
  // A batch that runs again with its old name gives its new candidates the ids of settled ones.
  const settledId = input.settled.map(item => item.id).find(id => id.startsWith(`${batch.name}-c`) && /^\d+$/.test(id.slice(batch.name.length + 2)))
  if (settledId) {
    throw new Error(`derive-workflow: each batch needs name and files: the name ${batch.name} is the name of the settled candidate ${settledId}`)
  }
  usedNames.add(batch.name)
  for (const file of batch.files) {
    // The prompt gives each spec as `<corpus>/<file>`, so a full path gives a path with no file.
    if (file.startsWith('/') || file.startsWith(`${CORPUS}/`)) {
      throw new Error(`derive-workflow: each batch needs name and files: the file ${file} must be relative to the corpus folder ${CORPUS}`)
    }
    if (usedFiles.has(file)) {
      throw new Error(`derive-workflow: each batch needs name and files: the file ${file} is in the batches 2 times`)
    }
    usedFiles.add(file)
  }
}

const RECORDS = [GRAPH, ...input.records]
// A place of the graph or of the settled list has no / and no :, or it is a path in the graph
// folder, or a page link of the graph (/components/COMPONENT-NN.md). A path or a reference of
// another record (docs/adr/..., adr:/...) is none of these. The folders are those of the schema.
const PAGE_LINK = /^\/(system\.md|(areas|components|interfaces|data|scenarios|conventions|risks|deferred|assumptions|nodes|glossary)\/)/
const inGraph = place => place === GRAPH || place.startsWith(`${GRAPH}/`) || PAGE_LINK.test(place) || !/[/:]/.test(place)
// A drop by these tests says that a record holds the fact, and recorded_in names the record.
const RECORDED = ['1', 'duplicate']
const TESTS = 'Test 0 (true today), Test 1 (recorded already), Test 2 (type fit), Test 3 (height), Test 4 (stability)'

const PATHS = 'A path in this prompt that does not start with / is relative to the root of this repository. Stay in this checkout: another checkout can hold other specs and other code.'

const RULE_FILES = [
  'Read these files in the same turn, each in full:',
  ...input.bar.map((path, index) => `${index + 1}. ${path}: the bar${input.bar.length > 1 ? `, part ${index + 1} of ${input.bar.length}` : ''}. It says what belongs in the graph.`),
  `${input.bar.length + 1}. ${input.method}: the method of this review. Its section "The tests" gives the tests 0 to 4.`,
  `${input.bar.length + 2}. ${input.index}: the graph index. It says what the graph holds today, with 1 short line for each page and each decision row.`,
  `The bar and the method decide what belongs in the graph. This prompt gives only the number and the short name of each test: ${TESTS}. When this prompt and those files disagree, those files win.`,
  'When you cannot read 1 of these files, stop and return empty lists, because a review with no bar is a guess.',
].join('\n')

const oneLine = value => value.replace(/\s+/g, ' ').trim()
const SETTLED = [
  '## The settled list',
  '',
  'A judge kept each candidate of this list from a newer batch. Each line is: id | type | title.',
  ...(input.settled.length
    ? input.settled.map(item => `- ${oneLine(item.id)} | ${oneLine(item.type)} | ${oneLine(item.title)}`)
    : ['- The list is empty.']),
].join('\n')

const tools = review => [
  '## Tools',
  '',
  'Use the Read tool for the files of Step 1 and the spec files. When a Read call returns only the first part of a long file, read the rest in the next turn, with all such files in that 1 turn. Use Bash for the checks: grep -n, grep -rln, sed -n with a line range, ls, wc. You can join some commands in 1 Bash call with ";".',
  'Put each pattern that has * or ? in quotes (for example --include="*.md"), because some shells stop a command when an open pattern matches no file.',
  'This task needs no library documentation and no web search, so call no documentation tool and no web tool, and start no subagent.',
  `Do not call the advisor tool, because a call sends your full context to another model with no cache, and ${review}.`,
  'Change no file.',
].join('\n')

const TYPE_FIELDS = [
  '## Candidate types and the fields of each',
  '',
  'Put the type fields in the object "fields". Use these forms:',
  '- a component that the graph has: /components/COMPONENT-NN.md. A component with no page: a short name, and say that it has no page.',
  '- an ADR: adr:/<file name of the ADR>. A PRD capability: prd:/capabilities/CAPABILITY-NN.md.',
  '- an area: 1 of the 8 area slugs (quality, context, strategy, building-blocks, data, contracts, conventions, deployment).',
  '- resource and definition: a path of the repository. The session that saves the finding makes the URL.',
  '',
  '- Component: kind (service, ui, cli, library, job, data-store, queue or external), areas (list of area slugs), resource, uses (list of {to, style: sync|async|event, technology}), realizes (PRD capability IDs, only when you read the capability page), governed_by (ADR file names).',
  '- Interface: direction (inbound, outbound or internal), mechanism (cli, file, library-call, event-schema, openapi, asyncapi, graphql, grpc or other), style (sync, async or event), provided_by (1 component), consumed_by (list), definition (the path of the file that defines the contract), versioning (when the code states it).',
  '- DataEntity: owned_by (1 component), stored_in (a component of kind data-store or queue), accessed_by (list of {component, access: read|write}).',
  '- Convention: rule (the rule in 1 to 3 sentences, in the imperative), applies_to (list of components), governed_by (ADR file names).',
  '- TechnicalRisk: risk_kind (risk, tech-debt or non-risk), failure (the failure that a test can show), and mitigation or acceptance (exactly 1 of the 2), about (components or ADRs).',
  '- Deferred: area, reason, trigger.',
  '- Assumption: area, decision (the decision that the code shows), inferred_from (1 path of the repository that exists).',
  '- DeploymentNode: environment (production, staging, development or other), node_kind (host, vm, container-runtime, serverless, managed-service or infrastructure), technology, regions (list).',
  '- GlossaryTerm: only a technical term that the domain model of the repository does not hold. Give same_as when a domain term is close.',
  '- decision-row: area, binds (the choice in 1 line, with no | character), and provenance ({kind: adr | decision-judge | human, ref: the ADR file name, the decision ID or the login of the person, date: YYYY-MM-DD, quote: the words of the spec that attribute the decision}). With no real provenance this type is not permitted.',
  '- open-row: area, text (the open question in 1 line). A quality scenario is an open-row of the area quality, because its page needs a citation of the PRD and an importance rating of a person.',
  '- update-existing: change (the exact correction: the old words and the new words) and reason. Put the page ID or the row key in existing_page.',
  '- adr-needed: decision (the decision sentence), alternatives (those that the spec names), and cost (why it is expensive to undo). Use it only when the bar says that such a decision earns an ADR, and only when no ADR records the decision.',
].join('\n')

function extractPrompt(batch) {
  return [
    `You review old spec files of this repository. For each spec, you decide which part of it, if any, belongs in the system-design graph (${GRAPH}/). You return 1 result at the end.`,
    '',
    PATHS,
    '',
    '## Cost rule: read this first',
    '',
    'The cost of your run is the number of your turns multiplied by the size of your context. So you work in the 5 steps below:',
    '- Put all the tool calls of a step into the same turn (parallel calls).',
    '- Finish in 8 turns or less. A run of more than 12 turns is a fault.',
    '- Read code only in Step 4, and only for the survivors. Never read a full code file of more than 300 lines, because each later turn pays for that text again: use grep -n, or sed -n with a line range.',
    '- Check each thing 1 time. Do not polish the result, because an adversarial judge checks each candidate in depth after you.',
    '',
    '## Step 1 (1 turn): read the bar, the method and the graph index',
    '',
    RULE_FILES,
    'The settled list at the end of this prompt holds the candidates that a judge kept from newer batches. Do not propose them again, because the graph gets each fact 1 time.',
    '',
    '## Step 2 (1 turn): read each spec',
    '',
    `The spec files of batch ${batch.name}, ${batch.files.length} in all:`,
    ...batch.files.map(file => `- ${CORPUS}/${file}`),
    'In the same turn, read each spec file in full with the Read tool.',
    '',
    '## Step 3 (no tool call): decide from the text',
    '',
    'For each spec, find the design facts that it states: a building block and its responsibility, a boundary or an owner, a contract between 2 components, a shared data entity, a rule that applies across components, a deployment fact, a risk, a design choice that it leaves open.',
    'Apply the tests to each fact, from the spec text and the files of Step 1, in this order:',
    '- Test 1 (recorded already): the fact is in the graph index, in the settled list, or in a record that the spec cites. Then it is recorded.',
    '- Test 3 (height) and Test 2 (type fit). Most specs are small fixes or follow-ups of 1 change, and they fail here.',
    '- Test 4 (stability).',
    '- Test 0 (true today), first part: the text of a spec can say that its design is cancelled, replaced or not built. Then the spec gives no fact that is true today.',
    'A fact that passes each of these is a survivor. A batch with 0 survivors is a normal result. Do not lower the bar to find something, because a small detail in the graph makes the design harder to read. Also do not raise the bar to save work, because the judge can drop a candidate, but nobody sees a fact that you drop.',
    '',
    'Look also at the building block that each spec changes. When that building block fits the definition of a Component, other components use it or an ADR binds it, and the graph index has no Component page for it, it is a survivor 1 time for the batch. Keep its text to its responsibility, its boundary and its edges. The same holds for an open row of an area that the spec answers: the survivor is an update-existing that removes the row.',
    'When several specs of the batch give the same fact, make 1 survivor and list each spec in it.',
    '',
    'For a spec with no survivor, the disposition is final now, with no code read. When you cannot tell superseded or not-built from below-bar without the code, use below-bar and say so in the reason.',
    '',
    '## Step 4 (1 turn; a second turn only when the first shows a fault): check the survivors',
    '',
    'Skip this step when there is no survivor. Else make 1 Bash call for each survivor, all calls in the same turn. Join the commands of a survivor with "; echo ---; ":',
    `- Test 0 (true today): 4 commands or less that show the fact in the code of today: ls of the file, grep -n of the command, the function or the key words, sed -n of the 10 to 40 lines that show it. The code is in: ${input.code.join(', ')}. A spec can be stale: the code of today decides, not the spec.`,
    `- Test 1 (recorded already): grep -rln with 2 different search words in ${RECORDS.join(' ')}, each with "| head -8". Print the lines of a hit (grep -n) only when its file name does not tell you enough.`,
    `- For an update-existing: sed -n of the lines of the page or the row that you correct (the decision rows and the open rows are in ${GRAPH}/areas/).`,
    'Then drop a survivor that the code does not show (its spec gets superseded or not-built) or that a record holds (its spec gets in-system-design or in-other-record). Use the names of the code in the claim of each survivor that stays. Each survivor that stays is a candidate.',
    '',
    '## Dispositions (exactly 1 for each spec)',
    '',
    '- candidate: 1 or more facts of the spec are candidates.',
    '- in-system-design: the graph or the settled list holds the design facts of the spec already.',
    '- in-other-record: another record holds its design facts: an ADR, the PRD or the domain model.',
    '- superseded: a newer spec, an ADR or the code replaced its design.',
    '- not-built: the code does not have it. When the spec leaves a design choice open, 1 open-row candidate or 1 Deferred candidate is permitted.',
    '- below-bar: no fact of the spec passes the tests. The code and its tests hold what the spec built.',
    '',
    TYPE_FIELDS,
    '',
    '## Step 5 (1 turn): return the result',
    '',
    'Return 1 object with the lists "specs" and "candidates". Write no file, because the script that started you reads only the object that you return.',
    '',
    '"specs" has exactly 1 entry for each spec file of the batch. When you cannot read a spec file, give no entry for it: the script then lists the file as not run.',
    `- file: the file name, as Step 2 lists it after ${CORPUS}/.`,
    '- disposition: 1 of the 6 dispositions.',
    '- where: for in-system-design, the page IDs, the row keys or the ids of the settled list. For in-other-record, the path of the record. For superseded, what replaced the design: a spec file name, an ADR, or code: <path>. Else an empty list.',
    '- reason: 1 or 2 sentences: what the spec changes, and why this disposition.',
    '- candidates: the ids of the candidates from this spec. Else an empty list.',
    '',
    '"candidates" has 1 entry for each candidate:',
    `- id: ${batch.name}-c1, ${batch.name}-c2 and so on, in the order of the list.`,
    '- type: 1 of the candidate types.',
    '- title: a short title.',
    '- claim: the design fact in 1 to 4 plain sentences, true today.',
    '- fields: the fields of the type.',
    '- evidence: 1 entry for each code path that your Step 4 showed to exist, as "<path>: <the symbol, the line or the words that show the claim>".',
    '- specs: the file names of the specs that give the fact.',
    '- later_change: 1 sentence: the concrete later change that Test 3 (height) asks for.',
    '- existing_page: the page ID or the row key that the candidate extends, corrects or links. Else an empty string.',
    '',
    'Rules for the text of a candidate:',
    '- State the fact, not the history. Do not write an argument for why it belongs in the design, because the judge decides that.',
    `- Name no path below ${CORPUS}/ in title, claim or fields, because the graph must stand with no specs folder. The field "specs" holds the file names.`,
    '- Use plain words and short sentences. Say target for a thing that is not built.',
    '',
    tools('the judge checks each candidate after you'),
    '',
    SETTLED,
  ].join('\n')
}

function judgePrompt(batch, candidates) {
  return [
    `You are the adversarial judge of proposed additions to the system-design graph of this repository (${GRAPH}/). Another agent read old spec files and proposed the candidates of batch ${batch.name}. Your job is to refute them.`,
    '',
    'The default verdict is drop. A candidate survives only when you checked each test by yourself, with your own reads of the code and of the graph. The other agent made only a light check of the code. Do not trust a sentence of a candidate that you did not check, because the other agent can be wrong. When you are not sure, drop.',
    '',
    'The risk that you guard against: small details get into the system design. The goal is a graph with the few facts that later work needs: the building blocks, their boundaries and owners, the contracts between them, the shared data, and the rules that apply across them. A wrong drop costs little, because the code and its tests keep the behavior. A wrong keep makes the design harder to read for each later reader.',
    '',
    PATHS,
    '',
    '## Cost rule: read this first',
    '',
    'The cost of your run is the number of your turns multiplied by the size of your context. So you work in rounds:',
    '- Step 1 (1 turn): read the files that the section "Step 1" below lists, each in full, all in the same turn.',
    '- Step 2 (1 turn): round 1 of the checks. Make 1 Bash call for each candidate, all calls in the same turn. Join the commands of a candidate with "; echo ---; ". The call runs the Test 1 searches of the candidate and prints the lines of each evidence path that show the claim (grep -n, or sed -n with a line range). For an update-existing it also prints the lines of the page or the row. For a decision-row it also prints the lines of the spec that give the provenance.',
    '- Step 3 (1 or 2 turns): round 2. Only the follow-up checks that round 1 made necessary: the lines of a search hit, a search for newer code that contradicts a claim, the definition that an Interface names, the callers that give a Component its edges. Again all calls in the same turn.',
    '- Step 4 (1 turn): return the verdicts.',
    'Finish in 10 turns or less. After Step 1, never read a full file of more than 300 lines, because each later turn pays for that text again: use grep -n, or sed -n with a line range. Do not lower your standard to save turns, because a wrong keep costs more than a turn: when 1 candidate needs more checks, use 1 more round for that candidate only.',
    '',
    '## Step 1: the bar, the method and the graph index',
    '',
    RULE_FILES,
    'The settled list at the end of this prompt holds the candidates that a judge kept from newer batches.',
    '',
    `## The candidates of batch ${batch.name}`,
    '',
    `Judge each entry of this list. The spec files of a candidate are in ${CORPUS}/, and its "specs" list gives the file names.`,
    '',
    JSON.stringify(candidates, null, 1),
    '',
    '## The tests, for each candidate, in this order',
    '',
    `- Test 1 (recorded already). Search ${RECORDS.join(', ')} for the fact, with 2 or more different search words. The decision rows and the open rows are in ${GRAPH}/areas/. When a record holds the fact and no link is missing: drop, and name the place in recorded_in. When a record holds the fact and only a typed link of the graph is missing (for example governed_by to an accepted ADR): link-only. A candidate that states the same fact as a line of the settled list is a duplicate: drop it.`,
    `- Test 0 (true today). Each evidence path must exist, and the code must show the claim today. The code is in: ${input.code.join(', ')}. Check also that no newer code there contradicts the claim. A claim about each member of a set (each skill, each suite, each role) is true only when each member shows it: list the members, count them, and drop the claim when 1 member does not show it. For an open-row or a Deferred candidate, check that the code of today does not make the choice. When the evidence fails: drop.`,
    '- Test 2 (type fit). Compare the candidate with the definition of its type in the files of Step 1. When the fact passes each other test and only the type is wrong: keep, and give the right type and the right fields in corrected.',
    '- Test 3 (height). The field later_change of the candidate is its answer to this test. Check that answer against the test. When the answer is wrong and you can give a right one, give it in corrected. When you can give no right answer: drop.',
    '- Test 4 (stability).',
    '- provenance, for a decision-row. Find in the spec files of the candidate the words that attribute this exact decision to the ADR, the decision ID or the person. When no real provenance is left, the candidate cannot be a decision-row. Then, when it passes each other test: keep, and change it in corrected to a page type, to an Assumption with inferred_from, or to an open-row. Else drop.',
    '- adr-bar, for an adr-needed candidate. It passes only when the bar says that such a decision earns an ADR, and no ADR records it. Expect very few.',
    '- update, for an update-existing candidate. It passes only when you read the existing page or row and the code, and the correction is right.',
    `- Form. The text names no path below ${CORPUS}/. It says target for a thing that is not built. Remove from the claim each detail that is below the bar. When the fact passes and only the form is wrong: keep, and give the right text in corrected.`,
    '- duplicate. When 2 candidates of this batch state the same fact, keep 1 and drop the other.',
    '',
    '## Verdicts',
    '',
    '- keep: the candidate passes each test, as it is written or with your correction in corrected.',
    '- link-only: a record holds the fact already, and only a link of the graph is missing.',
    '- drop: the candidate fails a test, or you are not sure.',
    '',
    TYPE_FIELDS,
    'The other agent wrote each candidate with this list. Use the same list when you give a type or fields in corrected.',
    '',
    '## Step 4: return the verdicts',
    '',
    'Return 1 object with the list "verdicts". Write no file, because the script that started you reads only the object that you return.',
    '',
    '"verdicts" has exactly 1 entry for each candidate of the batch:',
    '- id: the id of the candidate.',
    '- verdict: keep, link-only or drop.',
    `- test: for a drop or a link-only, the test or the check that decided: ${DROP_TESTS.slice(0, -1).join(', ')} or ${DROP_TESTS[DROP_TESTS.length - 1]}. For a keep, an empty string.`,
    '- reason: 1 to 3 sentences: what you checked and what you found. For a link-only, name the page or the row that gets the link, the link field and its target.',
    '- checked: the lines that you read for this candidate, each as "<path>:<line or line range>".',
    '- recorded_in: for a link-only and for a drop by Test 1, where the fact is recorded. For a duplicate, the id of the other candidate. Else an empty list.',
    `- corrected: null when you change nothing. Else an object with only the keys of the candidate that you change: ${CORRECTABLE.join(', ')}. The value of a key replaces the full value of the candidate, so give each field again when you change fields.`,
    '',
    tools('the session that started this review reads each verdict after you'),
    '',
    SETTLED,
  ].join('\n')
}

async function pool(items, width, fn) {
  const out = new Array(items.length)
  let next = 0
  async function worker() {
    while (next < items.length) {
      const i = next
      next = next + 1
      try {
        out[i] = await fn(items[i], i)
      } catch (e) {
        out[i] = { error: String(e && e.message ? e.message : e) }
      }
    }
  }
  const workers = []
  for (let k = 0; k < Math.min(width, items.length); k = k + 1) workers.push(worker())
  await Promise.all(workers)
  return out
}

// agent() returns null when the agent dies, and it throws when the token budget of the turn
// is used up. Each case gives no result for this call, and `why` says which case it is. The
// other batches go on.
async function ask(prompt, opts) {
  let why = 'returned no result'
  try {
    const value = (await agent(prompt, opts)) || null
    if (value) return { value }
  } catch (e) {
    why = `failed: ${e && e.message ? e.message : e}`
  }
  log(`${opts.label} ${why}`)
  return { value: null, why }
}

// An extractor can give `<corpus>/a.md` where the batch has `a.md`.
function fileName(value) {
  const name = typeof value === 'string' ? value.trim() : ''
  return name.startsWith(`${CORPUS}/`) ? name.slice(CORPUS.length + 1) : name
}

// 1 chain for each batch: the extractor, and then the judge of its candidates. The script
// gives each candidate its id by its position, so each id is `<batch name>-c<n>` and no 2
// candidates of a run have the same id. `renamed` maps the id of the extractor to that id.
// An id that the extractor gave to 2 candidates names neither of them.
async function review(batch) {
  const extracted = await ask(extractPrompt(batch),
    { label: `extract:${batch.name}`, phase: 'Extract', schema: EXTRACT_SCHEMA, effort: EXTRACT_EFFORT })
  const extract = extracted.value
  if (!extract) return { extract: null, why: `the extractor ${extracted.why}` }
  const proposed = list(extract.candidates).filter(item => item && typeof item === 'object')
  const renamed = new Map()
  const candidates = proposed.map((item, index) => {
    const id = `${batch.name}-c${index + 1}`
    if (isText(item.id) && proposed.filter(other => other.id === item.id).length === 1) renamed.set(item.id, id)
    return {
      id,
      type: item.type,
      title: item.title || '',
      claim: item.claim || '',
      fields: item.fields && typeof item.fields === 'object' ? item.fields : {},
      evidence: list(item.evidence),
      specs: list(item.specs).map(fileName),
      later_change: item.later_change || '',
      existing_page: item.existing_page || '',
    }
  })
  if (!candidates.length) return { extract, candidates, renamed, judge: null }
  const opts = { label: `judge:${batch.name}`, phase: 'Judge', schema: JUDGE_SCHEMA }
  if (JUDGE_EFFORT) opts.effort = JUDGE_EFFORT
  const judged = await ask(judgePrompt(batch, candidates), opts)
  return { extract, candidates, renamed, judge: judged.value, why: judged.value ? '' : `the judge ${judged.why}` }
}

const specCount = batches.reduce((sum, batch) => sum + batch.files.length, 0)
log(`${batches.length} batches, ${specCount} spec files, width ${WIDTH}`)
const rows = await pool(batches, WIDTH, review)

const kept = []
const link_only = []
const dropped = []
const unverified = []
const not_run = []
const ledger = []
let candidateCount = 0
let specsNotRun = 0

batches.forEach((batch, index) => {
  const row = rows[index] || {}
  if (!row.extract) {
    // A row with `error` is from the pool: the chain of the batch threw outside an agent call.
    if (row.error) log(`batch ${batch.name} stopped: ${row.error}`)
    not_run.push({ batch: batch.name, files: batch.files, why: row.why || `the chain of the batch stopped: ${row.error}` })
    specsNotRun += batch.files.length
    return
  }
  candidateCount += row.candidates.length

  // The first verdict of the judge for an id counts. A verdict for an id that the batch does
  // not have matches no candidate.
  const verdicts = new Map()
  for (const item of list(row.judge && row.judge.verdicts)) {
    if (item && VERDICTS.includes(item.verdict) && !verdicts.has(item.id)) verdicts.set(item.id, item)
  }
  const results = new Map()
  for (const candidate of row.candidates) {
    const verdict = verdicts.get(candidate.id)
    const entry = { ...candidate, batch: batch.name }
    if (!verdict) {
      // A missing verdict is not a refutation, and it is not a keep.
      const why = row.judge ? 'the judge gave no verdict for this candidate' : row.why
      unverified.push({ ...entry, why_unverified: why })
      results.set(candidate.id, { verdict: 'unverified', recorded_in: [], note: `${candidate.id} has no verdict: ${why}.` })
      continue
    }
    const reason = verdict.reason || ''
    const recorded_in = list(verdict.recorded_in)
    if (verdict.verdict === 'drop') {
      const test = verdict.test || ''
      dropped.push({ id: candidate.id, batch: batch.name, title: candidate.title, test, reason })
      results.set(candidate.id, { verdict: 'drop', test, recorded_in, note: `The judge dropped ${candidate.id}${test ? ` (test ${test})` : ''}: ${reason}` })
      continue
    }
    const corrected = verdict.corrected && typeof verdict.corrected === 'object' ? verdict.corrected : {}
    for (const key of CORRECTABLE) {
      if (corrected[key] !== undefined && corrected[key] !== null) entry[key] = corrected[key]
    }
    entry.reason = reason
    entry.checked = list(verdict.checked)
    if (verdict.verdict === 'keep') kept.push(entry)
    else link_only.push({ ...entry, recorded_in })
    results.set(candidate.id, { verdict: verdict.verdict, recorded_in, note: `The judge gave ${candidate.id} the verdict ${verdict.verdict}: ${reason}` })
  }

  // The first entry of the extractor for a file of the batch counts.
  const named = new Map()
  for (const spec of list(row.extract.specs)) {
    const file = fileName(spec && spec.file)
    if (batch.files.includes(file) && !named.has(file) && DISPOSITIONS.includes(spec.disposition)) named.set(file, spec)
  }
  for (const file of batch.files) {
    const spec = named.get(file)
    if (!spec) {
      not_run.push({ batch: batch.name, file, why: 'the extractor gave no entry with a known disposition for this file' })
      specsNotRun += 1
      continue
    }
    const listed = new Set(list(spec.candidates).map(id => row.renamed.get(id)))
    const mine = row.candidates.filter(candidate => listed.has(candidate.id) || candidate.specs.includes(file))
    let disposition = spec.disposition
    let where = list(spec.where)
    let reason = spec.reason || ''
    if (disposition === 'candidate') {
      // The judge decides what a spec with candidates gives. `candidate` stays only with a keep.
      const judged = mine.map(candidate => results.get(candidate.id))
      const has = verdict => judged.some(result => result.verdict === verdict)
      if (!has('keep')) {
        const placed = judged.filter(result => result.verdict === 'link-only' ||
          (result.verdict === 'drop' && RECORDED.includes(result.test))).flatMap(result => result.recorded_in)
        const droppedAll = judged.length > 0 && judged.every(result => result.verdict === 'drop')
        if (has('link-only') || (droppedAll && placed.length)) {
          disposition = placed.length && !placed.some(inGraph) ? 'in-other-record' : 'in-system-design'
        } else if (droppedAll) disposition = 'below-bar'
        else disposition = 'unverified'
        where = [...new Set([...where, ...judged.flatMap(result => result.recorded_in)])]
        const notes = judged.length ? judged.map(result => result.note) : ['The extractor gave no candidate for this spec.']
        reason = [reason, ...notes].filter(Boolean).join(' ')
      }
    }
    ledger.push({ file, batch: batch.name, disposition, where, reason, candidates: mine.map(candidate => candidate.id) })
  }
})

const dispositions = Object.fromEntries([...DISPOSITIONS, 'unverified'].map(name => [name, 0]))
for (const entry of ledger) dispositions[entry.disposition] += 1
const counts = {
  batches: batches.length,
  specs: specCount,
  candidates: candidateCount,
  kept: kept.length,
  link_only: link_only.length,
  dropped: dropped.length,
  unverified: unverified.length,
  specs_not_run: specsNotRun,
  dispositions,
}
const judged = counts.kept + counts.link_only + counts.dropped + counts.unverified
if (judged !== counts.candidates) {
  throw new Error(`derive-workflow: the candidate counts add up to ${judged}, not to ${counts.candidates}`)
}
const filed = Object.values(dispositions).reduce((sum, count) => sum + count, 0) + counts.specs_not_run
if (filed !== counts.specs) {
  throw new Error(`derive-workflow: the spec counts add up to ${filed}, not to ${counts.specs}`)
}
log(`${counts.kept} kept, ${counts.link_only} link-only, ${counts.dropped} dropped, ${counts.unverified} unverified, `
  + `${counts.specs_not_run} of ${counts.specs} spec files not run`)

return { counts, kept, link_only, dropped, ledger, unverified, not_run }
