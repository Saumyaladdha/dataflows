export const meta = {
  name: 'ncert-figc',
  description: 'SMILES cards for the structure figures of one PUBLISHED organic NCERT chapter (step FIGC: agent reads, code checks with RDKit + OPSIN, one retry), then attach them to the chapter (JSON + MD, drawings on the CDN) under the build lock',
  whenToUse: 'Organic chemistry chapter that is already published. args: {chapter_id}',
  phases: [
    { title: 'Read', detail: 'FIGC structure cards, checked, one retry' },
    { title: 'Attach', detail: 'cards on the figure nodes, drawings uploaded, MD/exact/rows re-rendered from the JSON' },
  ],
}

// User, 2026-11-19: "for organic part of our ncerts extracted ... draw their smiles as we did in
// paper extraction". Same runner / dispatch / retry machinery as ncert-chapter-pipeline-a2n.js.
const ROOT = 'C:/Users/vitth/OneDrive/Desktop/NCERT extraction and NEET PYQ mapping/data_flow/ncert_extractions'
const LOCK = 'C:/Users/vitth/OneDrive/Desktop/NCERT extraction and NEET PYQ mapping/.claude/workflows/ncert_build/buildlock.py'
const JOB = LOCK.replace('buildlock.py', 'buildjob.py')
const CID = args.chapter_id
const MAX_RETRIES = 1
const PY = 'python -X utf8'
const MODEL = args.model ? { model: args.model } : {}

const SELF_CHECK = (o, i) => `${PY} code/figc_bridge.py check ${i} ${o} steps/FIGC/drawn/_selfcheck`
const TRAPS = 'One card for the one figure, figure_id "figure". An apparatus, an orbital or energy picture, a graph or a photograph is "not_a_structure" -- never a SMILES read from the caption. Write what is DRAWN: a complete structural formula keeps every drawn H (`explicit_h`), an open bond or R is [*] with a note. The check prints JSON: fix only what its "msg" names when "ok" is false.'

const RUN = {
  type: 'object',
  properties: {
    stdout: { type: 'string', description: 'the complete stdout+stderr of the commands, verbatim' },
    exit_code: { type: 'integer', description: 'exit code of the LAST command' },
  },
  required: ['stdout', 'exit_code'],
}
const DONE = {
  type: 'object',
  properties: { written: { type: 'boolean' }, check: { type: 'string' }, note: { type: 'string' } },
  required: ['written', 'check', 'note'],
}

async function runner(label, commands, phaseName) {
  const prompt = [
    'You run shell commands for a data pipeline and report their output. You decide nothing and change nothing else.',
    `Working directory: ${ROOT}`,
    'Run EACH command below, in order, from that directory (cd into it first; quote the path, it has spaces). Use the Bash tool with its timeout set to 600000 ms.',
    'If the Bash tool cuts a command off at its timeout, run that same command again with run_in_background: true, wait for it to finish, and read its full output.',
    'Do not fix, retry for any other reason, or skip anything. Report the combined stdout and stderr of all commands verbatim (the tail of a very long output is enough: keep at least the last 300 lines), and the exit code of the last one.',
    '',
    ...commands.map((c, i) => `${i + 1}. ${c}`),
  ].join('\n')
  const result = await agent(prompt, { label, phase: phaseName, schema: RUN, agentType: 'general-purpose', ...MODEL })
  return result || { stdout: '', exit_code: 1 }
}

function crashed(r) { return !r || r.exit_code !== 0 || /Traceback \(most recent call last\)/.test(r.stdout || '') }
async function safeRunner(label, commands, phaseName) {
  let r
  for (let i = 0; i < 3; i++) {
    r = await runner(i ? `${label} (rerun ${i})` : label, commands, phaseName)
    if (!crashed(r)) return r
    log(`${CID} ${label} crashed (exit ${r.exit_code}); ${i < 2 ? 'running it again' : 'giving up'}`)
  }
  throw new Error(`${CID} ${label} kept crashing:\n${(r.stdout || '').slice(-1500)}`)
}

function parseLines(stdout) {
  return (stdout || '').split(/\r?\n/).filter(l => l.split(' | ').length === 5).map(l => {
    const [item, agentName, input, output, run] = l.split(' | ').map(s => s.trim().replace(/\\/g, '/'))
    return { item, agentName, input, output, run }
  })
}

function dispatch(lines, phaseName) {
  return parallel(lines.map(line => () => agent([
    `You are the ${line.agentName} agent of an NCERT textbook extraction pipeline (step FIGC).`,
    `Your instructions are the brief at: ${ROOT}/agents/${line.agentName}.md -- read it first and follow it exactly, including its universal rules and its output shape.`,
    `Your input file: ${ROOT}/${line.input}`,
    `Write exactly ONE JSON object (no markdown, no code fences) to: ${ROOT}/${line.output}`,
    'Write it with the Write tool, never through a shell heredoc: Git Bash halves backslashes and corrupts JSON.',
    `Any relative path inside the input file (images, the PDF) is relative to ${ROOT}. Use the Read tool to look at image files.`,
    `Known traps for this step: ${TRAPS}`,
    'If the input carries PREVIOUS OUTPUT / PREVIOUS ATTEMPT FAILED, fix exactly what the failure names and keep the rest.',
    `Then check your output from ${ROOT}: ${SELF_CHECK(line.output, line.input)}`,
    'If the check fails, fix what it names and check again (at most 3 rounds). Never change a SMILES away from what is drawn just to pass. Report the final check result.',
    'Do this one item only. Read only the brief, the input file and the files it names. Do not open, create or edit any other project file.',
  ].join('\n'), { label: `FIGC ${line.item}`, phase: phaseName, schema: DONE, agentType: 'general-purpose', ...MODEL })))
}

if (!CID) throw new Error('pass args.chapter_id')

phase('Read')
const listed = await safeRunner('FIGC list', [`${PY} code/chapter_steps.py list FIGC ${CID}`], 'Read')
const lines = parseLines(listed.stdout)
log(`${CID} FIGC: ${lines.length} figure(s) to read`)
if (lines.length) await dispatch(lines, 'Read')
let checkTail = ''
let failing = []
for (let attempt = 0; attempt <= MAX_RETRIES; attempt++) {
  const checked = await safeRunner('FIGC check', [`${PY} code/chapter_steps.py check FIGC ${CID}`], 'Read')
  checkTail = (checked.stdout || '').slice(-600)
  const retries = parseLines(checked.stdout)
  if (!retries.length) break
  if (attempt === MAX_RETRIES) { failing = retries.map(r => r.item); break }
  log(`${CID} FIGC: retrying ${retries.length} card(s)`)
  await dispatch(retries, 'Read')
}
if (failing.length) {
  // the last check flagged them; one more check records the flag
  await safeRunner('FIGC check (record flags)', [`${PY} code/chapter_steps.py check FIGC ${CID}`], 'Read')
}

phase('Attach')
const name = `${CID}-figc_attach-j4`
const started = await runner('attach start', [`${PY} "${JOB}" start ${name} python -X utf8 code/attach_structures.py ${CID}`], 'Attach')
if (!/STARTED/.test(started.stdout || '')) throw new Error(`${CID} attach did not start:\n${(started.stdout || '').slice(-800)}`)
let attach = null
for (let i = 1; i <= 40; i++) {
  const w = await runner(`attach wait ${i}`, [`${PY} "${JOB}" wait ${name}`], 'Attach')
  const m = /EXIT (-?\d+)\s*$/.exec((w.stdout || '').trim())
  if (m) { attach = { stdout: w.stdout, exit_code: Number(m[1]) }; break }
}
if (!attach) throw new Error(`${CID} attach still running after 40 waits`)
return { chapter_id: CID, figures_read: lines.length, left_flagged: failing, check_tail: checkTail,
         attach_tail: (attach.stdout || '').slice(-1500), attach_exit: attach.exit_code }
