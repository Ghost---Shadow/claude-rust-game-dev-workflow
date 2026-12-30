export const meta = {
  name: 'lane',
  description: 'One box of the todo in one lane: a builder, one reviewer who plays and looks, one mend',
  whenToUse: 'For a box that is ready to build, after `bash tools/process/lane.sh start NAME --in DIR`. Args: {lane, dir, area, ids, ticket, work, look?, cameras?, port?, model?, before?, built?}',
  phases: [{ title: 'Build' }, { title: 'Review' }, { title: 'Mend' }],
}
// Three agents, not five or six: a second look after the mend is the coordinator's at the merge, who opens every picture anyway.
// ticket: the user's own words. work: only what is particular to this box. look: what the reviewer should try to break.
// built: a builder's report that is there already; the lane then starts at the review.
// before: every earlier attempt and why it was wrong (then model is the top one, with high effort).
const { lane, dir, area, ids, ticket, work, look = '', cameras = [], port = 7890, model = 'sonnet', before = '' } = args
let built = args.built || null
const run = `. ${dir}/wt/${lane}.env &&` // from lane.sh: the worktree, the target folder and the lane's one core
const effort = model === 'sonnet' ? undefined : 'high'
const read = `Read docs/agents/common-knowledge-and-mistakes.md ("Time" first), docs/agents/builder-brief.md, docs/agents/${area}/knowledge.md, and ${ids} in todo.md with what it links. For anything seen or read by the player also docs/art-and-taste.md.`
const place = `Work only in the git worktree ${dir}/wt/${lane} (branch ${lane}); start every shell command with "${run}" (it goes there and holds you to your lane's one core). Stop only processes you started, by their id, and never end your turn while one of them runs.`
const commits = `Scratch files go to ${dir}/ag-${lane}/. Commit in small steps, exact paths, don't push. Brief files may grow while you work: before your last commit read them again, and name in the report what was added and whether it is built.`
const views = cameras.length ? `Pictures from these cameras, all in one call: ${cameras.join('; ')}, and others where they show more.` : 'Pictures of what changed, all cameras in one call.'
const BUILT = { type: 'object', required: ['how', 'head', 'checks', 'pictures', 'open'], properties: {
  how: { type: 'string', description: 'what was built and how, short' }, head: { type: 'string', description: 'commit' },
  checks: { type: 'string', description: 'what ran on which commit, last lines verbatim' },
  pictures: { type: 'array', items: { type: 'string' }, description: 'path, camera, what it shows' },
  open: { type: 'string', description: 'assumed, not checked, still weak; the wrap-up checklist' } } }
const REVIEW = { type: 'object', required: ['verdict', 'ran', 'findings'], properties: {
  verdict: { type: 'string' }, ran: { type: 'string', description: 'what was tried, so that nobody tries it again' },
  findings: { type: 'array', items: { type: 'object', required: ['problem', 'evidence', 'must_fix'], properties: {
    problem: { type: 'string' }, evidence: { type: 'string' }, must_fix: { type: 'boolean' } } } } } }

phase('Build')
if (!built) built = await agent(`You are the builder "${area}: ${ids}".
The user: ${ticket}
${work}
${before ? `Earlier attempts, and why they were wrong: ${before}` : ''}
${read}
Named tests and check.sh while you work; the tests of the packages you touched once, before the last commit; replays only if the simulation changed (then say why the hash moved). ${views} Open each at full size, one at a time, and mend what looks wrong before you report. Before/after pairs go on the day's page in docs/human-review/.
${place} ${commits}`, { label: `build:${lane}`, phase: 'Build', model, effort, schema: BUILT })
if (!built) return null

phase('Review')
const review = await agent(`Review the branch ${lane} against main, and try to refute that this is done.
The user: ${ticket}
What was asked for: ${work}
${read}
Read the diff, play it with key and mouse events (over MCP if the game serves it, port ${port}; saves in ${dir}/ad-${lane}/saves), and look at pictures of your own at full size, one at a time. ${views} ${look}
Don't run again what the report shows as run on this commit; try what nobody tried. Edit no tracked file; scratch in ${dir}/ad-${lane}/. must_fix only for a wrong result, a missing part, something the user would send back, a broken rule of CLAUDE.md, or a test that passes without the change. ${place}
The builder's report: ${JSON.stringify(built)}`, { label: `review:${lane}`, phase: 'Review', model: 'sonnet', schema: REVIEW })
const must = review ? review.findings.filter(f => f.must_fix) : []
if (!must.length) { log(review ? 'Nothing that must be mended' : 'The reviewer handed in nothing: NOT REVIEWED'); return { built, review, mended: null } }

phase('Mend')
const mended = await agent(`You are the builder "${area}: mend ${ids}".
The user: ${ticket}
${read}
A reviewer found what stands below. Check each first: mend what is right, say with evidence what is not. Try each mended thing the way the reviewer did, and look at each changed picture at full size. Then check.sh and the tests of the packages you touched, once; put the new pictures in place of the old ones on the review page; commit.
${place} ${commits}
Findings: ${JSON.stringify(must)}
The builder's report: ${JSON.stringify(built)}`, { label: `mend:${lane}`, phase: 'Mend', model, effort, schema: BUILT })
return { built, review, mended }
