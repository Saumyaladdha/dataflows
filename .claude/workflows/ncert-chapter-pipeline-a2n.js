export const meta = {
  name: 'ncert-chapter-pipeline-a2n',
  description: 'Build one NCERT physics/chemistry chapter end to end (A2, A2N, A2S, A2L, FIGP, A3, A4) with checks and one retry, builds serialised by a machine-wide lock, then exact HTML + JSON + MD, CDN links and compare',
  whenToUse: 'Physics chapter build with the A2N notation step. args: {chapter_id, pdf?}',
  phases: [
    { title: 'Prepare', detail: 'copy the PDF into source_pdfs, refuse a printed copy, build page inputs' },
    { title: 'Read', detail: 'A2 page reads, then A2N notation fixes' },
    { title: 'Special', detail: 'A2S tables/equations/figures and A2L printed layout, together' },
    { title: 'Build', detail: 'first chapter.json, so figures and sections exist' },
    { title: 'Structure', detail: 'FIGP figure redraws and A3 passages, together; then A4 subtopics' },
    { title: 'Publish', detail: 'final build: exact HTML + JSON + MD, CDN links, rows, compare with the book' },
  ],
}

const ROOT = 'C:/Users/vitth/OneDrive/Desktop/NCERT extraction and NEET PYQ mapping/data_flow/ncert_extractions'
const LOCK = 'C:/Users/vitth/OneDrive/Desktop/NCERT extraction and NEET PYQ mapping/.claude/workflows/ncert_build/buildlock.py'
const CID = args.chapter_id
const PDF = args.pdf || null
const MAX_RETRIES = 1
const PY = 'python -X utf8'
const MODEL = args.model ? { model: args.model } : {}   // e.g. 'sonnet' while the default model is rate-limited

const SELF_CHECK = {
  A2: (o, i) => `${PY} -c "import json,sys; sys.path.insert(0,'code'); from checks import A2; print(A2.check(json.load(open('${o}',encoding='utf-8')), {'input_data': json.load(open('${i}',encoding='utf-8'))}))"`,
  A2N: (o, i) => `${PY} -c "import json,sys; sys.path.insert(0,'code'); from checks import A2N; print(A2N.check(json.load(open('${o}',encoding='utf-8')), {'input_data': json.load(open('${i}',encoding='utf-8'))}))"`,
  A2S: (o, i) => `${PY} -c "import json,sys; sys.path.insert(0,'code'); from checks import A2S; print(A2S.check(json.load(open('${o}',encoding='utf-8')), {'input_data': json.load(open('${i}',encoding='utf-8'))}))"`,
  A2L: (o, i) => `${PY} -c "import json,sys; sys.path.insert(0,'code'); import runner_core as rc; from checks import A2L; out=json.load(open('${o}',encoding='utf-8')); print(rc.validate_schema('A2L', out), A2L.check(out, {'blocks': json.load(open('${i}',encoding='utf-8'))['blocks']}))"`,
  FIGP: (o, i) => `${PY} code/figp_bridge.py check ${i} ${o} steps/FIGP/drawn/_selfcheck.svg`,
  A3: (o, i) => `${PY} -c "import json,sys; sys.path.insert(0,'code'); from checks import A3; print(A3.check(json.load(open('${o}',encoding='utf-8')), {'input_data': json.load(open('${i}',encoding='utf-8'))}))"`,
  A4: (o, i) => `${PY} -c "import json,sys; sys.path.insert(0,'code'); from checks import A4; print(A4.check(json.load(open('${o}',encoding='utf-8')), {'input_data': json.load(open('${i}',encoding='utf-8'))}))"`,
}

const TRAPS = {
  A2: 'One page only. List every removed running header/footer line, including the "2024-25" / "Reprint 2026-27" foot stamp.',
  A2N: 'Fix notation only (exponents, subscripts, roots, bars, hats, Greek letters as printed); never change, add or drop a word. Keep symbols as symbols: Ω stays Ω, ρ stays ρ, never spelled out. Chemistry: formula subscripts (CaCO3 -> CaCO₃, H2O -> H₂O), charges (Na+ -> Na⁺, Cl– -> Cl⁻), mass numbers (12C -> ¹²C), exponents (6.022×1023 -> 6.022×10²³, mol–1 -> mol⁻¹); keep any typo exactly as the book prints it. An inline stacked fraction the layer scrambled (`( 2 54 1 . cm in`) is rewritten as printed (`(2.54 cm / 1 in`): the same tokens, reordered -- never left no_change. When unsure about a block, use "no_change": true.',
  A2S: 'A figure with no printed labels or caption inside the box must have a `note` starting with "unsure:". Copy every character as printed; equations in LaTeX exactly as printed, EVERY row of a multi-row display to its last `= ...` row even where the target box cuts it, and a whole scheme line (`mass \rightleftharpoons moles \rightleftharpoons no. of molecules`), never its first word. `target_box_in_crop` is your block; the rest of the crop is context.',
  A2L: 'The field is `font`, never `face`; `page_kind` goes inside `page`. The "2024-25" / "Reprint 2026-27" foot stamp is NOT a page_number. A block continuing into the other column keeps its `n` where it starts and `n: null` on the continuation.',
  FIGP: 'The caption is not part of the drawing. Every word in `printed_text` is a label or in `excluded_text` with why. If the check says "labels the print does not have", those words are outlined art in the PDF: drop them as labels and say so in note.',
  A3: 'Ignore the input key `_fingerprints`.',
  A4: '',
}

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
    'A command may wait for a build lock held by another build and then run a long build. If the Bash tool cuts a command off at its timeout, run that same command again with run_in_background: true, wait for it to finish, and read its full output.',
    'Do not fix, retry for any other reason, or skip anything. Report the combined stdout and stderr of all commands verbatim (the tail of a very long output is enough: keep at least the last 300 lines), and the exit code of the last one.',
    '',
    ...commands.map((c, i) => `${i + 1}. ${c}`),
  ].join('\n')
  const result = await agent(prompt, { label, phase: phaseName, schema: RUN, agentType: 'general-purpose', ...MODEL })
  return result || { stdout: '', exit_code: 1 }
}

// A list/check that crashed must never read as "nothing to do" (2026-10-30: crashed A2 checks
// left 28 pages without status and the run carried on). Retry the command twice, then stop.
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

function dispatch(step, lines, phaseName) {
  return parallel(lines.map(line => () => agent([
    `You are the ${line.agentName} agent of an NCERT textbook extraction pipeline (step ${step}).`,
    `Your instructions are the brief at: ${ROOT}/agents/${line.agentName}.md -- read it first and follow it exactly, including its universal rules and its output shape.`,
    `Your input file: ${ROOT}/${line.input}`,
    `Write exactly ONE JSON object (no markdown, no code fences) to: ${ROOT}/${line.output}`,
    'Write it with the Write tool, never through a shell heredoc: Git Bash halves backslashes and corrupts LaTeX and JSON.',
    `Any relative path inside the input file (images, the PDF) is relative to ${ROOT}. Use the Read tool to look at image files.`,
    TRAPS[step] ? `Known traps for this step: ${TRAPS[step]}` : '',
    'If the input carries PREVIOUS OUTPUT / PREVIOUS ATTEMPT FAILED (or previous_attempt_failed), fix exactly what the failure names and keep the rest.',
    `Then check your output from ${ROOT}: ${SELF_CHECK[step](line.output, line.input)}`,
    'If the check fails, fix what it names and check again (at most 3 rounds). Report the final check result.',
    'Do this one item only. Read only the brief, the input file and the files it names. Do not open, create or edit any other project file.',
  ].filter(Boolean).join('\n'), { label: `${step} ${line.item}`, phase: phaseName, schema: DONE, agentType: 'general-purpose', ...MODEL })))
}

// listCmd/checkCmd: chapter_steps for the standard steps, run_step for A2N (not in chapter_steps).
function cmds(name) {
  if (name === 'A2N') return {
    list: `${PY} code/run_step.py A2N --list --chapters ${CID}-`,
    check: `${PY} code/run_step.py A2N --check --chapters ${CID}-`,
  }
  return {
    list: `${PY} code/chapter_steps.py list ${name} ${CID}`,
    check: `${PY} code/chapter_steps.py check ${name} ${CID}`,
  }
}

async function step(name, phaseName) {
  const c = cmds(name)
  const listed = await safeRunner(`${name} list`, [c.list], phaseName)
  const lines = parseLines(listed.stdout)
  log(`${CID} ${name}: ${lines.length} item(s) to run`)
  if (lines.length) await dispatch(name, lines, phaseName)
  for (let attempt = 0; attempt <= MAX_RETRIES; attempt++) {
    const checked = await safeRunner(`${name} check`, [c.check], phaseName)
    const retries = parseLines(checked.stdout)
    if (!retries.length) {
      log(`${CID} ${name}: DONE`)
      return { step: name, ok: true, check_tail: (checked.stdout || '').slice(-600) }
    }
    if (attempt === MAX_RETRIES) {
      log(`${CID} ${name}: ${retries.length} item(s) still failing after retry -- left for review`)
      return { step: name, ok: false, failing: retries.map(r => r.item) }
    }
    log(`${CID} ${name}: retrying ${retries.length} item(s)`)
    await dispatch(name, retries, phaseName)
  }
}

if (!CID) throw new Error('pass args.chapter_id')
const report = []
const JOB = LOCK.replace('buildlock.py', 'buildjob.py')

// A build runs as a detached job (buildjob.py: under the machine-wide build lock, outliving the
// runner agent); the runner only polls `wait`, which returns within ~8 minutes. A build is never
// started inside a runner's own Bash call, so a 10-minute cut-off or a backgrounded command that
// dies with its agent cannot kill it half-way (peer ch02, 2026-10-30).
async function build(label, extra, phaseName) {
  const name = `${CID}-${label.replace(/\W+/g, '_')}-j4`
  const started = await runner(`${label} start`, [`${PY} "${JOB}" start ${name} python -X utf8 code/run_chapter.py ${CID} --allow-unmeasured${extra}`], phaseName)
  if (!/STARTED/.test(started.stdout || '')) throw new Error(`${CID} ${label} did not start:\n${(started.stdout || '').slice(-800)}`)
  // 40 waits (~5h): the shared lock is not FIFO, and with peer sessions queued a build
  // waited 2.5h (CHE12O-ch06 passages, 2026-11-18); 20 waits gave up on a live job
  for (let i = 1; i <= 40; i++) {
    const w = await runner(`${label} wait ${i}`, [`${PY} "${JOB}" wait ${name}`], phaseName)
    const m = /EXIT (-?\d+)\s*$/.exec((w.stdout || '').trim())
    if (m) {
      const code = Number(m[1])
      if (code) log(`${CID} ${label} exit ${code}: ${(w.stdout || '').slice(-800)}`)
      return { stdout: w.stdout, exit_code: code }
    }
  }
  throw new Error(`${CID} ${label} still running after 40 waits`)
}

phase('Prepare')
const prep = await safeRunner('prepare', [`${PY} code/chapter_steps.py prepare ${CID}${PDF ? ` --pdf "${PDF}"` : ''}`], 'Prepare')
if (prep.exit_code) throw new Error(`prepare failed:\n${prep.stdout.slice(-1500)}`)
log(prep.stdout.slice(-400))

phase('Read')
report.push(await step('A2', 'Read'))
report.push(await step('A2N', 'Read'))

phase('Special')
report.push(...(await parallel([() => step('A2S', 'Special'), () => step('A2L', 'Special')])).filter(Boolean))

phase('Build')
const b1 = await build('first build', ' --no-cdn --no-compare', 'Build')
if (b1.exit_code) throw new Error(`${CID} first build failed (exit ${b1.exit_code}):
${(b1.stdout || '').slice(-1500)}`)

phase('Structure')
report.push(...(await parallel([() => step('FIGP', 'Structure'), () => step('A3', 'Structure')])).filter(Boolean))
const b2 = await build('passages build', ' --no-cdn --no-compare', 'Structure')
if (b2.exit_code) throw new Error(`${CID} passages build failed (exit ${b2.exit_code}):
${(b2.stdout || '').slice(-1500)}`)
report.push(await step('A4', 'Structure'))

phase('Publish')
const publish = await build('final build', '', 'Publish')
const status = await safeRunner('status', [`${PY} code/chapter_steps.py status ${CID}`], 'Publish')

const failing = report.filter(r => r && !r.ok)
log(failing.length ? `${CID} steps with items left for review: ${failing.map(r => r.step).join(', ')}` : `${CID} every step DONE`)
return { chapter_id: CID, steps: report, publish_tail: (publish.stdout || '').slice(-3000), publish_exit: publish.exit_code, status: (status.stdout || '').slice(-2000) }
