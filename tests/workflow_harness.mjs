// Runs a Claude Code workflow script offline, with every agent() answered from a scenario file, for
// tests/test_run_plan_workflow.py. Usage: node tests/workflow_harness.mjs SCRIPT.js SCENARIO.json
//
// The scenario is {"args": ..., "responses": {"<agent label>": answer or [answer, ...]}}: a list is answered in turn
// and its last answer repeats; null stands for an agent that died. An agent whose label has no answer fails the run.
// Like the workflow runtime, the script gets agent, parallel, pipeline, phase, log, args, budget and workflow, a thrown
// thunk in parallel() becomes null, and Date.now() and Math.random() throw. Prints JSON: the script's result, its
// meta, every agent call in order (label, phase, agentType, effort, whether it had a schema, its prompt), the logs and
// the phases.
import { readFileSync } from 'node:fs'

const [scriptPath, scenarioPath] = process.argv.slice(2)
const source = readFileSync(scriptPath, 'utf8')
const scenario = JSON.parse(readFileSync(scenarioPath, 'utf8'))
if (!/^export const meta = \{/.test(source)) throw new Error('the script must begin with export const meta = {...}')

const queues = Object.fromEntries(
  Object.entries(scenario.responses || {}).map(([label, answer]) => [label, Array.isArray(answer) ? [...answer] : [answer]]),
)
const calls = []
const logs = []
const phases = []
const hold = {}

async function agent(prompt, opts = {}) {
  const label = opts.label || '(no label)'
  calls.push({
    label,
    phase: opts.phase || null,
    agentType: opts.agentType || null,
    effort: opts.effort || null,
    schema: Boolean(opts.schema),
    prompt,
  })
  const queue = queues[label]
  if (!queue) throw new Error(`no answer for the agent ${JSON.stringify(label)}`)
  return queue.length > 1 ? queue.shift() : queue[0]
}

async function parallel(thunks) {
  return Promise.all(thunks.map(thunk => thunk().catch(() => null)))
}

async function pipeline(items, ...stages) {
  return Promise.all(
    items.map(async (item, index) => {
      let value = item
      try {
        for (const stage of stages) value = await stage(value, item, index)
        return value
      } catch {
        return null
      }
    }),
  )
}

const budget = { total: null, spent: () => 0, remaining: () => Infinity }
async function workflow() {
  throw new Error('workflow() is not used by this script')
}

Date.now = () => {
  throw new Error('Date.now() is not available in a workflow script')
}
Math.random = () => {
  throw new Error('Math.random() is not available in a workflow script')
}

const body = source.replace(/^export const meta = /, 'const meta = hold.meta = ')
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor
const run = new AsyncFunction('agent', 'parallel', 'pipeline', 'phase', 'log', 'args', 'budget', 'workflow', 'hold', body)
let result
let error = null
try {
  result = await run(agent, parallel, pipeline, t => phases.push(t), m => logs.push(m), scenario.args, budget, workflow, hold)
} catch (exc) {
  error = String(exc && exc.stack ? exc.stack : exc)
}
process.stdout.write(JSON.stringify({ result: result === undefined ? null : result, error, meta: hold.meta || null, calls, logs, phases }))
