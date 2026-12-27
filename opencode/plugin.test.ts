import { describe, expect, test } from "bun:test"
import { execFileSync } from "node:child_process"
import fs from "node:fs"
import os from "node:os"
import path from "node:path"
import workspaceShim from "../.opencode/plugins/story-to-ship.ts"
import plugin, {
  HookDenyError,
  createPluginSetup,
  discoverSkills,
  parsePatchOperations,
  translateToolCall,
  type DiscoveredSkill,
  type HookRunner,
  type OpenCodePluginContext,
} from "./plugin.ts"

const REPO_ROOT = path.resolve(import.meta.dir, "..")
const REAL_HOOKS_DIR = path.join(REPO_ROOT, "hooks")

interface CapturedPutCall {
  sessionID: string
  key: string
  value: string
}

interface CapturedRemoveCall {
  sessionID: string
  id: string
}

interface MockSkillEntry {
  id: string
  name: string
  description: string
  path?: string
  content: string
  [key: string]: unknown
}

interface SkillTransformResult {
  skills: MockSkillEntry[]
  addCalls: MockSkillEntry[]
  updateCalls: Array<{ id: string; patch: Partial<MockSkillEntry> }>
  removeCalls: string[]
}

interface MockContextOptions {
  workDir: string
  projectDir: string
  location?: OpenCodePluginContext["location"]
  asyncSubscribe?: boolean
  sessionGetImpl?: (sessionID: string) => Promise<Record<string, unknown> | undefined>
  putImpl?: (entry: CapturedPutCall) => Promise<void> | void
}

interface EventQueueItem {
  value: unknown
  onConsumed?: () => void
}

function createTempDir(prefix: string): string {
  const raw = fs.mkdtempSync(path.join(os.tmpdir(), prefix))
  return fs.realpathSync(raw)
}

function initGitRepo(repoDir: string): void {
  fs.mkdirSync(repoDir, { recursive: true })
  execFileSync("git", ["init", "-q"], { cwd: repoDir })
}

function initTrackedGitRepo(repoDir: string, files: Record<string, string>): void {
  initGitRepo(repoDir)
  execFileSync("git", ["config", "user.email", "test@example.com"], { cwd: repoDir })
  execFileSync("git", ["config", "user.name", "Test User"], { cwd: repoDir })
  for (const [relPath, content] of Object.entries(files)) {
    const absPath = path.join(repoDir, relPath)
    fs.mkdirSync(path.dirname(absPath), { recursive: true })
    fs.writeFileSync(absPath, content)
  }
  execFileSync("git", ["add", "."], { cwd: repoDir })
  execFileSync("git", ["commit", "-q", "-m", "initial tracked files"], { cwd: repoDir })
}

function computeLineDiffCount(oldLines: string[], newLines: string[]): number {
  const m = oldLines.length
  const n = newLines.length
  const dp: number[][] = Array.from({ length: m + 1 }, () => Array(n + 1).fill(0))
  for (let i = 1; i <= m; i += 1) {
    for (let j = 1; j <= n; j += 1) {
      if (oldLines[i - 1] === newLines[j - 1]) {
        dp[i][j] = dp[i - 1][j - 1] + 1
      } else {
        dp[i][j] = Math.max(dp[i - 1][j], dp[i][j - 1])
      }
    }
  }
  return m + n - 2 * dp[m][n]
}

async function runToolBefore(
  mockCtx: ReturnType<typeof createMockOpenCodeContext>,
  sessionID: string,
  tool: string,
  input: unknown,
): Promise<unknown> {
  return mockCtx
    .triggerToolHook("execute.before", { sessionID, tool, input })
    .then(
      () => null,
      (err) => err,
    )
}

async function completeSkillTool(
  mockCtx: ReturnType<typeof createMockOpenCodeContext>,
  sessionID: string,
  id: string,
): Promise<void> {
  await mockCtx.triggerToolHook("execute.after", {
    sessionID,
    tool: "skill",
    input: { id },
    status: "completed",
  })
}

const RELOAD_HOLD_SKILLS = ["session-bootstrap", "honesty", "communication"]

interface ReloadHoldFixture {
  mockCtx: ReturnType<typeof createMockOpenCodeContext>
  sessionID: string
  stateDir: string
  debugLogPath: string
  tmpDir: string
}

interface ReloadHoldOptions {
  sessionGetImpl?: MockContextOptions["sessionGetImpl"]
  compactionDedupMs?: number
}

async function startReloadHoldFixture(
  prefix: string,
  sessionID: string,
  options: ReloadHoldOptions = {},
): Promise<ReloadHoldFixture> {
  const tmpDir = createTempDir(prefix)
  const projectDir = path.join(tmpDir, "repo")
  const stateDir = path.join(tmpDir, "state")
  const skillsDir = path.join(tmpDir, "skills")
  const debugLogPath = path.join(stateDir, ".opencode-debug.jsonl")
  const mockCtx = createMockOpenCodeContext({
    workDir: projectDir,
    projectDir,
    sessionGetImpl: options.sessionGetImpl,
  })
  initGitRepo(projectDir)
  fs.mkdirSync(skillsDir, { recursive: true })

  const setup = createPluginSetup({
    hooksDir: REAL_HOOKS_DIR,
    skillsDir,
    stateDir,
    debugLogPath,
    compactionDedupMs: options.compactionDedupMs,
  })
  await setup(mockCtx.ctx)
  await mockCtx.triggerSessionHook("prompt", { sessionID })
  return { mockCtx, sessionID, stateDir, debugLogPath, tmpDir }
}

function disposeReloadHoldFixture(fx: ReloadHoldFixture): void {
  fx.mockCtx.closeEvents()
  fs.rmSync(fx.tmpDir, { recursive: true, force: true })
}

function reloadGateMessage(missing: string[]): string {
  const count = missing.length
  const noun = count === 1 ? "skill" : "skills"
  const verb = count === 1 ? "is" : "are"
  return `reload-gate: ${count} ${noun} needed after the last compaction or resume ${verb} not re-invoked yet: ${missing.join(", ")}. Invoke each with the Skill tool, then retry.`
}

function expectReloadGateDenial(err: unknown, missing: string[]): void {
  expect(err).toBeInstanceOf(HookDenyError)
  expect((err as Error).message).toBe(reloadGateMessage(missing))
}

async function emitCompactionEnded(fx: ReloadHoldFixture): Promise<void> {
  await fx.mockCtx.pushEventAndFlush({
    type: "session.compaction.ended",
    data: { sessionID: fx.sessionID, reason: "auto" },
  })
}

async function runHeldBefore(
  fx: ReloadHoldFixture,
  payload: Record<string, unknown>,
): Promise<unknown> {
  return fx.mockCtx
    .triggerToolHook("execute.before", { sessionID: fx.sessionID, ...payload })
    .then(
      () => null,
      (err) => err,
    )
}

async function reloadSkills(fx: ReloadHoldFixture, ids: string[]): Promise<void> {
  for (const id of ids) {
    await completeSkillTool(fx.mockCtx, fx.sessionID, id)
  }
}

function reloadGateDenials(fx: ReloadHoldFixture): Array<Record<string, unknown>> {
  return readDebugLogEvents(fx.debugLogPath).filter(
    (entry) => entry.event === "tool_denied" && entry.hook === "reload-gate",
  )
}

function runHeldExecute(fx: ReloadHoldFixture): Promise<unknown> {
  return runHeldBefore(fx, { tool: "execute", input: { command: "echo hi" } })
}

function readDebugLogEvents(debugLogPath: string): Array<Record<string, unknown>> {
  return readDebugLogRaw(debugLogPath)
    .split("\n")
    .filter((line) => line.length > 0)
    .map((line) => JSON.parse(line) as Record<string, unknown>)
}

function readDebugLogRaw(debugLogPath: string): string {
  return fs.existsSync(debugLogPath) ? fs.readFileSync(debugLogPath, "utf8") : ""
}

function sleepMs(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms))
}

function writeExecutableScript(filePath: string, body: string): void {
  fs.mkdirSync(path.dirname(filePath), { recursive: true })
  fs.writeFileSync(filePath, body, { mode: 0o755 })
}

function extractSessionID(arg: unknown): string {
  if (typeof arg === "string") return arg
  if (arg && typeof arg === "object") {
    const obj = arg as Record<string, unknown>
    if (typeof obj.sessionID === "string") return obj.sessionID
    if (typeof obj.id === "string") return obj.id
    if (obj.path && typeof obj.path === "object") {
      const p = obj.path as Record<string, unknown>
      if (typeof p.id === "string") return p.id
    }
  }
  return ""
}

function createMockOpenCodeContext(options: MockContextOptions) {
  const skillTransforms: Array<(...args: any[]) => any> = []
  const sessionHooks = new Map<string, Array<(...args: any[]) => any>>()
  const toolHooks = new Map<string, Array<(...args: any[]) => any>>()
  const sessionGetCalls: string[] = []
  const putCalls: CapturedPutCall[] = []
  const removeCalls: CapturedRemoveCall[] = []
  const instructionsStore = new Map<string, Map<string, string>>()

  const queue: EventQueueItem[] = []
  let waitingNext: ((result: IteratorResult<unknown>) => void) | null = null
  let pendingOnConsumed: (() => void) | null = null
  let streamClosed = false
  let loopExited = false
  let resolveLoopExit: (() => void) | null = null
  const loopExitPromise = new Promise<void>((resolve) => {
    resolveLoopExit = resolve
  })

  function markExited(): void {
    if (!loopExited) {
      loopExited = true
      resolveLoopExit?.()
    }
  }

  function pushToStream(value: unknown, onConsumed?: () => void): void {
    if (streamClosed || loopExited) {
      onConsumed?.()
      return
    }
    if (waitingNext) {
      const resolve = waitingNext
      waitingNext = null
      pendingOnConsumed = onConsumed ?? null
      resolve({ value, done: false })
      return
    }
    queue.push({ value, onConsumed })
  }

  const eventStream: AsyncIterable<unknown> = {
    [Symbol.asyncIterator](): AsyncIterator<unknown> {
      return {
        async next(): Promise<IteratorResult<unknown>> {
          if (pendingOnConsumed) {
            const cb = pendingOnConsumed
            pendingOnConsumed = null
            cb()
          }
          if (queue.length > 0) {
            const item = queue.shift()!
            pendingOnConsumed = item.onConsumed ?? null
            return { value: item.value, done: false }
          }
          if (streamClosed) {
            markExited()
            return { value: undefined, done: true }
          }
          return await new Promise<IteratorResult<unknown>>((resolve) => {
            waitingNext = resolve
          })
        },
        async return(): Promise<IteratorResult<unknown>> {
          streamClosed = true
          if (pendingOnConsumed) {
            const cb = pendingOnConsumed
            pendingOnConsumed = null
            cb()
          }
          while (queue.length > 0) {
            const item = queue.shift()!
            item.onConsumed?.()
          }
          if (waitingNext) {
            const resolve = waitingNext
            waitingNext = null
            resolve({ value: undefined, done: true })
          }
          markExited()
          return { value: undefined, done: true }
        },
      }
    },
  }

  function ensureSessionEntries(sessionID: string): Map<string, string> {
    let entries = instructionsStore.get(sessionID)
    if (!entries) {
      entries = new Map<string, string>()
      instructionsStore.set(sessionID, entries)
    }
    return entries
  }

  const ctx: OpenCodePluginContext = {
    location:
      options.location !== undefined
        ? options.location
        : ({
            directory: options.workDir,
            project: { directory: options.projectDir },
          } as any),
    skill: {
      transform: (fn: (...args: any[]) => any) => {
        skillTransforms.push(fn)
      },
    },
    session: {
      hook: (name: string, fn: (...args: any[]) => any) => {
        const list = sessionHooks.get(name) ?? []
        list.push(fn)
        sessionHooks.set(name, list)
      },
      get: async (arg: unknown) => {
        const sessionID = extractSessionID(arg)
        sessionGetCalls.push(sessionID)
        if (options.sessionGetImpl) {
          return await options.sessionGetImpl(sessionID)
        }
        return { id: sessionID }
      },
      instructions: {
        entry: {
          put: async (arg: unknown) => {
            if (!arg || typeof arg !== "object") {
              throw new TypeError("instructions.entry.put requires an object argument")
            }
            const obj = arg as Record<string, unknown>
            if (
              typeof obj.sessionID !== "string" ||
              !obj.sessionID ||
              typeof obj.key !== "string" ||
              !obj.key ||
              typeof obj.value !== "string"
            ) {
              throw new TypeError(
                "instructions.entry.put requires string sessionID, key, and value",
              )
            }
            const entry: CapturedPutCall = {
              sessionID: obj.sessionID,
              key: obj.key,
              value: obj.value,
            }
            if (options.putImpl) {
              await options.putImpl(entry)
            }
            putCalls.push(entry)
            ensureSessionEntries(entry.sessionID).set(entry.key, entry.value)
          },
          list: async (arg: unknown) => {
            const sessionID = extractSessionID(arg)
            const entries = instructionsStore.get(sessionID)
            if (!entries) return []
            return Array.from(entries.entries()).map(([id, content]) => ({ id, content }))
          },
          remove: async (arg1: unknown, arg2?: unknown) => {
            const call: CapturedRemoveCall =
              typeof arg1 === "string"
                ? { sessionID: arg1, id: String(arg2 ?? "") }
                : {
                    sessionID: String((arg1 as Record<string, unknown>)?.sessionID ?? ""),
                    id: String(
                      (arg1 as Record<string, unknown>)?.id ??
                        (arg1 as Record<string, unknown>)?.key ??
                        (arg1 as Record<string, unknown>)?.name ??
                        "",
                    ),
                  }
            removeCalls.push(call)
            instructionsStore.get(call.sessionID)?.delete(call.id)
          },
        },
      },
    },
    tool: {
      hook: (name: string, fn: (...args: any[]) => any) => {
        const list = toolHooks.get(name) ?? []
        list.push(fn)
        toolHooks.set(name, list)
      },
    },
    event: {
      subscribe: (_filter: Record<string, unknown>) =>
        options.asyncSubscribe ? Promise.resolve(eventStream) : eventStream,
    },
  }

  return {
    ctx,
    async runSkillTransform(initialSkills: MockSkillEntry[]): Promise<SkillTransformResult> {
      const entries = new Map<string, MockSkillEntry>()
      for (const item of initialSkills) {
        entries.set(item.id, { ...item })
      }
      const addCalls: MockSkillEntry[] = []
      const updateCalls: Array<{ id: string; patch: Partial<MockSkillEntry> }> = []
      const removeCalls: string[] = []

      const registry = {
        list: (): MockSkillEntry[] => Array.from(entries.values()).map((s) => ({ ...s })),
        get: (id: string): MockSkillEntry | undefined => {
          const found = entries.get(id)
          return found ? { ...found } : undefined
        },
        add: (skill: MockSkillEntry): void => {
          if (!skill || typeof skill.id !== "string" || !skill.id) {
            throw new TypeError("registry.add requires string id")
          }
          if (typeof skill.name !== "string" || !skill.name) {
            throw new TypeError("registry.add requires string name")
          }
          if (typeof skill.description !== "string") {
            throw new TypeError("registry.add requires string description")
          }
          if (typeof skill.path !== "string" || !skill.path) {
            throw new TypeError("registry.add requires string path")
          }
          if (typeof skill.content !== "string") {
            throw new TypeError("registry.add requires string content")
          }
          if (entries.has(skill.id)) {
            throw new Error(`Duplicate skill id: ${skill.id}`)
          }
          const stored = { ...skill }
          entries.set(skill.id, stored)
          addCalls.push(stored)
        },
        update: (id: string, patch: Partial<MockSkillEntry>): void => {
          const existing = entries.get(id)
          if (!existing) {
            throw new Error(`Unknown skill id: ${id}`)
          }
          const updated = { ...existing, ...patch, id }
          entries.set(id, updated)
          updateCalls.push({ id, patch: { ...patch } })
        },
        remove: (id: string): boolean => {
          removeCalls.push(id)
          return entries.delete(id)
        },
      }

      for (const fn of skillTransforms) {
        await fn(registry)
      }

      return {
        skills: registry.list(),
        addCalls,
        updateCalls,
        removeCalls,
      }
    },
    async triggerSessionHook(name: string, payload: Record<string, unknown>): Promise<void> {
      const handlers = sessionHooks.get(name) ?? []
      for (const fn of handlers) {
        await fn(payload)
      }
    },
    async triggerToolHook(name: string, payload: Record<string, unknown>): Promise<void> {
      const handlers = toolHooks.get(name) ?? []
      for (const fn of handlers) {
        await fn(payload)
      }
    },
    pushEvent(ev: unknown): void {
      pushToStream(ev)
    },
    async pushEventAndFlush(ev: unknown, timeoutMs = 2000): Promise<void> {
      await Promise.race([
        new Promise<void>((resolve) => {
          pushToStream(ev, resolve)
        }),
        sleepMs(timeoutMs).then(() => {
          throw new Error(`Timed out waiting for event consumption after ${timeoutMs}ms`)
        }),
      ])
    },
    closeEvents(): void {
      streamClosed = true
      if (pendingOnConsumed) {
        const cb = pendingOnConsumed
        pendingOnConsumed = null
        cb()
      }
      while (queue.length > 0) {
        const item = queue.shift()!
        item.onConsumed?.()
      }
      if (waitingNext) {
        const resolve = waitingNext
        waitingNext = null
        resolve({ value: undefined, done: true })
      }
    },
    async waitForEventLoopExit(timeoutMs = 2000): Promise<boolean> {
      await Promise.race([
        loopExitPromise,
        sleepMs(timeoutMs).then(() => {
          throw new Error(`Timed out waiting for event loop exit after ${timeoutMs}ms`)
        }),
      ])
      return loopExited
    },
    isEventLoopExited(): boolean {
      return loopExited
    },
    getSessionGetCalls(): string[] {
      return [...sessionGetCalls]
    },
    getPutCalls(): CapturedPutCall[] {
      return [...putCalls]
    },
    getRemoveCalls(): CapturedRemoveCall[] {
      return [...removeCalls]
    },
    getInstructions(sessionID: string): Array<{ id: string; content: string }> {
      const entries = instructionsStore.get(sessionID)
      if (!entries) return []
      return Array.from(entries.entries()).map(([id, content]) => ({ id, content }))
    },
    getToolHooks(name: string): Array<(...args: any[]) => any> {
      return [...(toolHooks.get(name) ?? [])]
    },
  }
}

describe("OpenCode v2 plugin lifecycle", () => {
  test("DefaultExport_ModuleImport_ExposesOpenCodeV2Contract", () => {
    // Arrange
    const expectedId = "story-to-ship"
    const expectedModuleType = "object"
    const expectedSetupType = "function"

    // Act
    const exportedType = typeof plugin
    const exportedId = plugin.id
    const exportedSetupType = typeof plugin.setup

    // Assert
    expect(exportedType).toBe(expectedModuleType)
    expect(exportedId).toBe(expectedId)
    expect(exportedSetupType).toBe(expectedSetupType)
  })

  test("WorkspaceShim_DefaultExport_ReExportsCanonicalPlugin", () => {
    // Arrange
    const expectedId = "story-to-ship"

    // Act
    const exportedShim = workspaceShim

    // Assert
    expect(exportedShim).toBe(plugin)
    expect(exportedShim.id).toBe(expectedId)
    expect(exportedShim.setup).toBe(plugin.setup)
  })

  test("DiscoverSkills_ValidSkillsDirectory_ParsesFrontmatterAndSorts", () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-skills-")
    try {
      const skillsDir = path.join(tmpDir, "skills")
      const zebraDir = path.join(skillsDir, "zebra-skill")
      const alphaDir = path.join(skillsDir, "alpha-skill")
      const midDir = path.join(skillsDir, "mid-skill")
      const emptyDir = path.join(skillsDir, "not-a-skill")
      fs.mkdirSync(zebraDir, { recursive: true })
      fs.mkdirSync(alphaDir, { recursive: true })
      fs.mkdirSync(midDir, { recursive: true })
      fs.mkdirSync(emptyDir, { recursive: true })

      const zebraPath = path.join(zebraDir, "SKILL.md")
      const alphaPath = path.join(alphaDir, "SKILL.md")
      const midPath = path.join(midDir, "SKILL.md")

      fs.writeFileSync(
        zebraPath,
        [
          "---",
          "name: zebra-skill",
          "description: Single line zebra description.",
          "---",
          "",
          "Zebra body content.",
          "",
        ].join("\n"),
      )
      fs.writeFileSync(
        alphaPath,
        [
          "---",
          "name: alpha-skill",
          "description: >",
          "  First folded line",
          "  second folded line.",
          "---",
          "",
          "Alpha body content.",
          "",
        ].join("\n"),
      )
      fs.writeFileSync(midPath, "# Mid Skill\n\nBody without frontmatter.\n")
      fs.writeFileSync(path.join(skillsDir, "README.md"), "Ignore non-directory file\n")

      const expectedSortedIds = ["alpha-skill", "mid-skill", "zebra-skill"]
      const expectedAlphaDesc = "First folded line second folded line."
      const expectedZebraDesc = "Single line zebra description."
      const expectedMidName = "mid-skill"
      const expectedAlphaBody = "Alpha body content."
      const expectedMidBody = "Body without frontmatter."

      // Act
      const discovered = discoverSkills(skillsDir)

      // Assert
      expect(discovered.map((skill) => skill.id)).toEqual(expectedSortedIds)
      expect(discovered[0].name).toBe(expectedSortedIds[0])
      expect(discovered[0].description).toBe(expectedAlphaDesc)
      expect(discovered[0].path).toBe(alphaPath)
      expect(discovered[0].content).toContain(expectedAlphaBody)

      expect(discovered[1].id).toBe(expectedMidName)
      expect(discovered[1].name).toBe(expectedMidName)
      expect(discovered[1].path).toBe(midPath)
      expect(discovered[1].content).toContain(expectedMidBody)

      expect(discovered[2].id).toBe(expectedSortedIds[2])
      expect(discovered[2].description).toBe(expectedZebraDesc)
      expect(discovered[2].path).toBe(zebraPath)
    } finally {
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("DiscoverSkills_MissingDirectory_ReturnsEmptyList", () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-missing-")
    try {
      const missingDir = path.join(tmpDir, "does-not-exist")
      const expectedResult: DiscoveredSkill[] = []

      // Act
      const discovered = discoverSkills(missingDir)

      // Assert
      expect(discovered).toEqual(expectedResult)
    } finally {
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("DiscoverSkills_DoubleQuotedEscapedBackslashN_StaysLiteralBackslashN", () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-yaml-esc-")
    try {
      const skillsDir = path.join(tmpDir, "skills")
      const escDir = path.join(skillsDir, "escaped-skill")
      fs.mkdirSync(escDir, { recursive: true })
      fs.writeFileSync(
        path.join(escDir, "SKILL.md"),
        [
          "---",
          "name: escaped-skill",
          'description: "Keep \\\\n literal, real \\n newline, \\\\t tab, \\"quote\\", slash \\\\\\\\ end"',
          "---",
          "",
          "Body.",
          "",
        ].join("\n"),
      )
      const expectedCount = 1
      const expectedLiteralToken = "\\n"
      const expectedDescription =
        'Keep \\n literal, real \n newline, \\t tab, "quote", slash \\\\ end'

      // Act
      const discovered = discoverSkills(skillsDir)

      // Assert
      expect(discovered.length).toBe(expectedCount)
      expect(discovered[0].description).toContain(expectedLiteralToken)
      expect(discovered[0].description).toBe(expectedDescription)
    } finally {
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("SkillTransform_WithExistingSkillId_SkipsDuplicatesAndAddsMissing", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-xform-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(path.join(skillsDir, "alpha-skill"), { recursive: true })
      fs.mkdirSync(path.join(skillsDir, "beta-skill"), { recursive: true })
      const alphaPath = path.join(skillsDir, "alpha-skill", "SKILL.md")
      const betaPath = path.join(skillsDir, "beta-skill", "SKILL.md")
      fs.writeFileSync(
        alphaPath,
        "---\nname: alpha-skill\ndescription: Repo alpha description\n---\nRepo alpha body\n",
      )
      fs.writeFileSync(
        betaPath,
        "---\nname: beta-skill\ndescription: Repo beta description\n---\nRepo beta body\n",
      )

      const existingSkills: MockSkillEntry[] = [
        {
          id: "alpha-skill",
          name: "alpha-skill",
          description: "Existing user alpha",
          path: "/user/alpha/SKILL.md",
          content: "Existing user content",
        },
      ]
      const expectedTotalCount = 2
      const expectedAddCount = 1
      const expectedAlphaId = "alpha-skill"
      const expectedAlphaCount = 1
      const expectedExistingAlphaDesc = "Existing user alpha"
      const expectedBetaId = "beta-skill"
      const expectedBetaDesc = "Repo beta description"
      const expectedBetaBody = "Repo beta body"
      const expectedEmptyUpdateCalls: SkillTransformResult["updateCalls"] = []
      const expectedEmptyRemoveCalls: string[] = []

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      const result = await mockCtx.runSkillTransform(existingSkills)

      // Assert
      const alphaMatches = result.skills.filter((s) => s.id === expectedAlphaId)
      const betaMatch = result.skills.find((s) => s.id === expectedBetaId)
      expect(result.skills.length).toBe(expectedTotalCount)
      expect(result.addCalls.length).toBe(expectedAddCount)
      expect(result.addCalls[0].id).toBe(expectedBetaId)
      expect(result.addCalls[0].name).toBe(expectedBetaId)
      expect(result.addCalls[0].description).toBe(expectedBetaDesc)
      expect(result.addCalls[0].path).toBe(betaPath)
      expect(result.addCalls[0].content).toContain(expectedBetaBody)
      expect(result.updateCalls).toEqual(expectedEmptyUpdateCalls)
      expect(result.removeCalls).toEqual(expectedEmptyRemoveCalls)
      expect(alphaMatches.length).toBe(expectedAlphaCount)
      expect(alphaMatches[0].description).toBe(expectedExistingAlphaDesc)
      expect(betaMatch).toBeDefined()
      expect(betaMatch?.id).toBe(expectedBetaId)
      expect(betaMatch?.name).toBe(expectedBetaId)
      expect(betaMatch?.path).toBe(betaPath)
      expect(betaMatch?.description).toBe(expectedBetaDesc)
      expect(String(betaMatch?.content ?? "")).toContain(expectedBetaBody)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("PromptHook_MainSessionFirstPrompt_StampsFlagsAndInjectsStartupAndGates", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-prompt-")
    const projectDir = path.join(tmpDir, "repo")
    const workDir = path.join(projectDir, ".worktrees", "wt-1")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const sessionID = "ses-main-1"
    const mockCtx = createMockOpenCodeContext({ workDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(workDir, { recursive: true })
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedTrue = true
      const expectedFalse = false
      const expectedSource = "startup"
      const expectedStartupId = "sts-startup"
      const expectedGatesId = "sts-gates"
      const expectedBootstrapMarker = "## Bootstrap Gate"
      const expectedHonestyMarker = "## Honesty Gate"
      const expectedMinStartupLength = 0
      const expectedCwdKey = "cwd"
      const expectedSessionIdKey = "session_id"

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID })

      const bootstrapFlag = path.join(stateDir, `.bootstrap-pending-${sessionID}`)
      const honestyFlag = path.join(stateDir, `.honesty-pending-${sessionID}`)
      const communicationFlag = path.join(stateDir, `.communication-pending-${sessionID}`)

      const flagsAfterFirstPrompt = {
        bootstrap: fs.existsSync(bootstrapFlag),
        honesty: fs.existsSync(honestyFlag),
        communication: fs.existsSync(communicationFlag),
        repoClaudeDir: fs.existsSync(path.join(projectDir, ".claude")),
      }
      const entriesAfterFirstPrompt = mockCtx.getInstructions(sessionID)
      const payloadLogRaw = fs.readFileSync(
        path.join(stateDir, ".session-start-payload-log.jsonl"),
        "utf8",
      )
      const payloadLogEntry = JSON.parse(payloadLogRaw.trim().split("\n")[0])

      fs.unlinkSync(bootstrapFlag)
      fs.unlinkSync(honestyFlag)
      fs.unlinkSync(communicationFlag)

      await mockCtx.triggerSessionHook("prompt", { sessionID })

      const flagsAfterSecondPrompt = {
        bootstrap: fs.existsSync(bootstrapFlag),
        honesty: fs.existsSync(honestyFlag),
        communication: fs.existsSync(communicationFlag),
      }
      const removeCalls = mockCtx.getRemoveCalls()
      const entriesAfterSecondPrompt = mockCtx.getInstructions(sessionID)

      // Assert
      expect(flagsAfterFirstPrompt.bootstrap).toBe(expectedTrue)
      expect(flagsAfterFirstPrompt.honesty).toBe(expectedTrue)
      expect(flagsAfterFirstPrompt.communication).toBe(expectedTrue)
      expect(flagsAfterFirstPrompt.repoClaudeDir).toBe(expectedFalse)

      const startupEntry = entriesAfterFirstPrompt.find((e) => e.id === expectedStartupId)
      const gatesEntry = entriesAfterFirstPrompt.find((e) => e.id === expectedGatesId)
      expect(startupEntry).toBeDefined()
      expect(startupEntry?.content.length ?? 0).toBeGreaterThan(expectedMinStartupLength)
      expect(gatesEntry).toBeDefined()
      expect(gatesEntry?.content).toContain(expectedBootstrapMarker)
      expect(gatesEntry?.content).toContain(expectedHonestyMarker)

      expect(payloadLogEntry.source).toBe(expectedSource)
      expect(payloadLogEntry.cwd_in_worktrees).toBe(expectedTrue)
      expect(payloadLogEntry.keys).toContain(expectedCwdKey)
      expect(payloadLogEntry.keys).toContain(expectedSessionIdKey)

      expect(flagsAfterSecondPrompt.bootstrap).toBe(expectedFalse)
      expect(flagsAfterSecondPrompt.honesty).toBe(expectedFalse)
      expect(flagsAfterSecondPrompt.communication).toBe(expectedFalse)
      expect(
        removeCalls.some((c) => c.sessionID === sessionID && c.id === expectedGatesId),
      ).toBe(expectedTrue)
      expect(entriesAfterSecondPrompt.some((e) => e.id === expectedGatesId)).toBe(expectedFalse)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("PromptHook_WorktreeDirectory_PassesGitRepoRootAsClaudeProjectDir", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-gitroot-")
    const projectDir = path.join(tmpDir, "repo")
    const workDir = path.join(projectDir, ".worktrees", "wt-2")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const recordedHooks: Array<{
      scriptName: string
      payload: Record<string, unknown>
      env: Record<string, string>
      cwd: string
    }> = []

    const spyRunHook: HookRunner = async (scriptName, payload, env, cwd) => {
      recordedHooks.push({
        scriptName,
        payload: (payload ?? {}) as Record<string, unknown>,
        env: { ...env },
        cwd,
      })
      return JSON.stringify({
        hookSpecificOutput: { additionalContext: "ok" },
      })
    }

    const mockCtx = createMockOpenCodeContext({
      workDir,
      projectDir: workDir,
    })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(workDir, { recursive: true })
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedProjectRoot = projectDir
      const expectedWorkDir = workDir
      const expectedScript = "session-start.sh"

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        runHook: spyRunHook,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID: "ses-root-1" })

      // Assert
      const startCall = recordedHooks.find((h) => h.scriptName === expectedScript)
      expect(startCall).toBeDefined()
      expect(startCall?.env.CLAUDE_PROJECT_DIR).toBe(expectedProjectRoot)
      expect(startCall?.payload.cwd).toBe(expectedWorkDir)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("PromptHook_StringLocationOutsideGitRepo_FallsBackToWorkDirAsProjectDir", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-strloc-")
    const nonGitDir = path.join(tmpDir, "plain-dir")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const recordedHooks: Array<{
      scriptName: string
      payload: Record<string, unknown>
      env: Record<string, string>
      cwd: string
    }> = []

    const spyRunHook: HookRunner = async (scriptName, payload, env, cwd) => {
      recordedHooks.push({
        scriptName,
        payload: (payload ?? {}) as Record<string, unknown>,
        env: { ...env },
        cwd,
      })
      return JSON.stringify({
        hookSpecificOutput: { additionalContext: "ok" },
      })
    }

    const mockCtx = createMockOpenCodeContext({
      workDir: nonGitDir,
      projectDir: nonGitDir,
      location: nonGitDir,
    })

    try {
      fs.mkdirSync(nonGitDir, { recursive: true })
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedProjectDir = nonGitDir
      const expectedWorkDir = nonGitDir
      const expectedScript = "session-start.sh"

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        runHook: spyRunHook,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID: "ses-strloc-1" })

      // Assert
      const startCall = recordedHooks.find((h) => h.scriptName === expectedScript)
      expect(startCall).toBeDefined()
      expect(startCall?.env.CLAUDE_PROJECT_DIR).toBe(expectedProjectDir)
      expect(startCall?.payload.cwd).toBe(expectedWorkDir)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("PromptHook_AndCompaction_SubagentSessionSkipsInjectionAndStamping", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-subagent-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const subagentSessionID = "ses-sub-1"
    const mockCtx = createMockOpenCodeContext({
      workDir: projectDir,
      projectDir,
      sessionGetImpl: async (sid) => ({ id: sid, parentID: "main-1" }),
    })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedPutCount = 0
      const expectedFalse = false
      const expectedEmptyInstructions: Array<{ id: string; content: string }> = []

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID: subagentSessionID })
      await mockCtx.triggerSessionHook("compacted", { sessionID: subagentSessionID })
      await mockCtx.pushEventAndFlush({
        type: "session.compacted",
        properties: { sessionID: subagentSessionID },
      })

      // Assert
      expect(mockCtx.getPutCalls().length).toBe(expectedPutCount)
      expect(mockCtx.getInstructions(subagentSessionID)).toEqual(expectedEmptyInstructions)
      expect(fs.existsSync(path.join(stateDir, `.bootstrap-pending-${subagentSessionID}`))).toBe(
        expectedFalse,
      )
      expect(fs.existsSync(path.join(stateDir, `.honesty-pending-${subagentSessionID}`))).toBe(
        expectedFalse,
      )
      expect(
        fs.existsSync(path.join(stateDir, `.communication-pending-${subagentSessionID}`)),
      ).toBe(expectedFalse)
      expect(fs.existsSync(path.join(stateDir, `.reload-pending-${subagentSessionID}`))).toBe(
        expectedFalse,
      )
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("SubagentLookup_TransientSessionGetError_DoesNotCacheFalse", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-transient-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const sessionID = "ses-transient-1"
    const pendingFlagPath = path.join(stateDir, `.reload-pending-${sessionID}`)
    const freshFlagPath = path.join(stateDir, `.reload-fresh-${sessionID}`)
    let attempt = 0

    const mockCtx = createMockOpenCodeContext({
      workDir: projectDir,
      projectDir,
      sessionGetImpl: async (sid) => {
        attempt += 1
        if (attempt === 1) {
          throw new Error("transient session.get failure")
        }
        return { id: sid, parentID: "main-1" }
      },
    })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedCallCountAfterRetry = 2
      const expectedMinInitialPuts = 0
      const expectedFalse = false
      const expectedTrue = true

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID })
      const putsAfterFirstPrompt = mockCtx.getPutCalls().length
      const pendingExistsAfterFirstPrompt = fs.existsSync(pendingFlagPath)
      const freshExistsAfterFirstPrompt = fs.existsSync(freshFlagPath)
      fs.unlinkSync(pendingFlagPath)

      await mockCtx.triggerSessionHook("compacted", { sessionID })
      const putsAfterCompaction = mockCtx.getPutCalls().length

      // Assert
      expect(pendingExistsAfterFirstPrompt).toBe(expectedTrue)
      expect(freshExistsAfterFirstPrompt).toBe(expectedTrue)
      expect(putsAfterFirstPrompt).toBeGreaterThan(expectedMinInitialPuts)
      expect(mockCtx.getSessionGetCalls().length).toBe(expectedCallCountAfterRetry)
      expect(putsAfterCompaction).toBe(putsAfterFirstPrompt)
      expect(fs.existsSync(pendingFlagPath)).toBe(expectedFalse)
      expect(fs.existsSync(freshFlagPath)).toBe(expectedTrue)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("CompactionEvent_NestedAndTopLevelSessionID_RearmsCompactAndDeduplicatesWindow", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-compact-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const nestedSessionID = "ses-compact-nested"
    const topLevelSessionID = "ses-compact-top"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedStartupId = "sts-startup"
      const expectedContinuationMarker = "[CONTINUATION: source=compact]"
      const expectedCompactSource = "compact"
      const expectedCompactCountAfterDedup = 1
      const expectedCompactCountAfterWindow = 2
      const expectedTrue = true

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        compactionDedupMs: 150,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID: nestedSessionID })

      fs.unlinkSync(path.join(stateDir, `.bootstrap-pending-${nestedSessionID}`))
      fs.unlinkSync(path.join(stateDir, `.honesty-pending-${nestedSessionID}`))
      fs.unlinkSync(path.join(stateDir, `.communication-pending-${nestedSessionID}`))

      await mockCtx.triggerSessionHook("compacted", { sessionID: nestedSessionID })
      await mockCtx.pushEventAndFlush({
        type: "session.compacted",
        properties: { sessionID: nestedSessionID },
      })

      const logPath = path.join(stateDir, ".session-start-payload-log.jsonl")
      const compactLinesAfterDedup = fs
        .readFileSync(logPath, "utf8")
        .trim()
        .split("\n")
        .map((line) => JSON.parse(line))
        .filter((rec) => rec.source === expectedCompactSource)

      const reloadFlagAfterFirstCompact = fs.existsSync(
        path.join(stateDir, `.reload-pending-${nestedSessionID}`),
      )
      const bootstrapFlagAfterFirstCompact = fs.existsSync(
        path.join(stateDir, `.bootstrap-pending-${nestedSessionID}`),
      )
      const nestedStartupEntry = mockCtx
        .getInstructions(nestedSessionID)
        .find((entry) => entry.id === expectedStartupId)

      await sleepMs(180)
      fs.unlinkSync(path.join(stateDir, `.reload-pending-${nestedSessionID}`))

      await mockCtx.pushEventAndFlush({
        type: "session.compacted",
        properties: { sessionID: nestedSessionID },
      })

      const compactLinesAfterSecondCompact = fs
        .readFileSync(logPath, "utf8")
        .trim()
        .split("\n")
        .map((line) => JSON.parse(line))
        .filter((rec) => rec.source === expectedCompactSource)
      const reloadFlagAfterSecondCompact = fs.existsSync(
        path.join(stateDir, `.reload-pending-${nestedSessionID}`),
      )

      await mockCtx.pushEventAndFlush({
        type: "session.compacted",
        sessionID: topLevelSessionID,
      })

      const topLevelReloadFlag = fs.existsSync(
        path.join(stateDir, `.reload-pending-${topLevelSessionID}`),
      )
      const topLevelStartupEntry = mockCtx
        .getInstructions(topLevelSessionID)
        .find((entry) => entry.id === expectedStartupId)

      // Assert
      expect(compactLinesAfterDedup.length).toBe(expectedCompactCountAfterDedup)
      expect(reloadFlagAfterFirstCompact).toBe(expectedTrue)
      expect(bootstrapFlagAfterFirstCompact).toBe(expectedTrue)
      expect(nestedStartupEntry?.content).toContain(expectedContinuationMarker)

      expect(compactLinesAfterSecondCompact.length).toBe(expectedCompactCountAfterWindow)
      expect(reloadFlagAfterSecondCompact).toBe(expectedTrue)

      expect(topLevelReloadFlag).toBe(expectedTrue)
      expect(topLevelStartupEntry?.content).toContain(expectedContinuationMarker)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("CompactionEndedEvent_AutoReason_CountsAsCompactionAndLogsPendingReload", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-cend-auto-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const debugLogPath = path.join(stateDir, ".opencode-debug.jsonl")
    const sessionID = "ses-cend-auto"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedCompactSource = "compact"
      const expectedCompactionEvent = "compaction"
      const expectedEndedSource = "session.compaction.ended"
      const expectedReason = "auto"
      const expectedReload = "pending"
      const expectedLineCount = 1
      const expectedTrue = true

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        debugLogPath,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID })
      await mockCtx.pushEventAndFlush({
        type: "session.compaction.ended",
        data: { sessionID, reason: expectedReason },
      })

      const compactPayloadLines = fs
        .readFileSync(path.join(stateDir, ".session-start-payload-log.jsonl"), "utf8")
        .trim()
        .split("\n")
        .map((line) => JSON.parse(line))
        .filter((rec) => rec.source === expectedCompactSource)
      const reloadFlag = fs.existsSync(path.join(stateDir, `.reload-pending-${sessionID}`))
      const compactionLines = readDebugLogEvents(debugLogPath).filter(
        (entry) => entry.event === expectedCompactionEvent,
      )

      // Assert
      expect(compactPayloadLines.length).toBe(expectedLineCount)
      expect(reloadFlag).toBe(expectedTrue)
      expect(compactionLines.length).toBe(expectedLineCount)
      expect(compactionLines[0].sessionID).toBe(sessionID)
      expect(compactionLines[0].source).toBe(expectedEndedSource)
      expect(compactionLines[0].reason).toBe(expectedReason)
      expect(compactionLines[0].reload).toBe(expectedReload)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("CompactionEndedEvent_RepeatInsideDedupWindow_LogsDedupedOnly", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-cend-dedup-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const debugLogPath = path.join(stateDir, ".opencode-debug.jsonl")
    const sessionID = "ses-cend-dedup"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedCompactionEvent = "compaction"
      const expectedDedupedEvent = "compaction_deduped"
      const expectedLineCount = 1

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        debugLogPath,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID })
      await mockCtx.pushEventAndFlush({
        type: "session.compaction.ended",
        data: { sessionID, reason: "auto" },
      })
      await mockCtx.pushEventAndFlush({
        type: "session.compaction.ended",
        data: { sessionID, reason: "auto" },
      })

      const events = readDebugLogEvents(debugLogPath)
      const compactionLines = events.filter((entry) => entry.event === expectedCompactionEvent)
      const dedupedLines = events.filter((entry) => entry.event === expectedDedupedEvent)

      // Assert
      expect(compactionLines.length).toBe(expectedLineCount)
      expect(dedupedLines.length).toBe(expectedLineCount)
      expect(dedupedLines[0].sessionID).toBe(sessionID)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("CompactionEndedEvent_SubagentSession_LogsSkippedSubagentOnly", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-cend-sub-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const debugLogPath = path.join(stateDir, ".opencode-debug.jsonl")
    const subagentSessionID = "ses-cend-sub"
    const mockCtx = createMockOpenCodeContext({
      workDir: projectDir,
      projectDir,
      sessionGetImpl: async (sid) => ({ id: sid, parentID: "main-1" }),
    })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedSkippedEvent = "compaction_skipped_subagent"
      const expectedCompactionEvent = "compaction"
      const expectedLineCount = 1
      const expectedNoLines = 0

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        debugLogPath,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.pushEventAndFlush({
        type: "session.compaction.ended",
        data: { sessionID: subagentSessionID, reason: "auto" },
      })

      const events = readDebugLogEvents(debugLogPath)
      const skippedLines = events.filter((entry) => entry.event === expectedSkippedEvent)
      const compactionLines = events.filter((entry) => entry.event === expectedCompactionEvent)

      // Assert
      expect(skippedLines.length).toBe(expectedLineCount)
      expect(skippedLines[0].sessionID).toBe(subagentSessionID)
      expect(compactionLines.length).toBe(expectedNoLines)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("CompactionEndedEvent_MissingOrOtherReason_StillCountsAsCompactionWithoutReasonField", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-cend-reason-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const debugLogPath = path.join(stateDir, ".opencode-debug.jsonl")
    const missingReasonSessionID = "ses-cend-noreason"
    const otherReasonSessionID = "ses-cend-otherreason"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedCompactionEvent = "compaction"
      const expectedLineCount = 2
      const expectedTrue = true

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        debugLogPath,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.pushEventAndFlush({
        type: "session.compaction.ended",
        data: { sessionID: missingReasonSessionID },
      })
      await mockCtx.pushEventAndFlush({
        type: "session.compaction.ended",
        data: { sessionID: otherReasonSessionID, reason: "unknown-value" },
      })

      const compactionLines = readDebugLogEvents(debugLogPath).filter(
        (entry) => entry.event === expectedCompactionEvent,
      )
      const sessionIDs = compactionLines.map((entry) => entry.sessionID)

      // Assert
      expect(compactionLines.length).toBe(expectedLineCount)
      expect(sessionIDs).toContain(missingReasonSessionID)
      expect(sessionIDs).toContain(otherReasonSessionID)
      expect(compactionLines.every((entry) => !("reason" in entry))).toBe(expectedTrue)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("SessionRetryScheduled_VerifiedEvent_LogsOneProviderRetryLine", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-retry-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const debugLogPath = path.join(stateDir, ".opencode-debug.jsonl")
    const sessionID = "ses-retry-1"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedLineCount = 1
      const expectedEvent = "provider_retry"
      const expectedAttempt = 2
      const expectedAt = 1767225600000
      const expectedErrorType = "provider.rate-limit"
      const expectedStatus = 429

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        debugLogPath,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.pushEventAndFlush({
        type: "session.retry.scheduled",
        data: {
          sessionID,
          assistantMessageID: "msg-retry-1",
          attempt: expectedAttempt,
          at: expectedAt,
          error: { type: expectedErrorType, message: "slow down", status: expectedStatus },
        },
      })

      const retryLines = readDebugLogEvents(debugLogPath).filter(
        (entry) => entry.event === expectedEvent,
      )

      // Assert
      expect(retryLines.length).toBe(expectedLineCount)
      expect(retryLines[0].sessionID).toBe(sessionID)
      expect(retryLines[0].attempt).toBe(expectedAttempt)
      expect(retryLines[0].at).toBe(expectedAt)
      expect(retryLines[0].errorType).toBe(expectedErrorType)
      expect(retryLines[0].status).toBe(expectedStatus)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("SessionRetryScheduled_NonIntegerErrorStatus_LogsLineWithoutStatusField", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-retry-status-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const debugLogPath = path.join(stateDir, ".opencode-debug.jsonl")
    const sessionID = "ses-retry-status"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedLineCount = 1
      const expectedEvent = "provider_retry"
      const expectedAbsent = false
      const nonIntegerStatus = "429"

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        debugLogPath,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.pushEventAndFlush({
        type: "session.retry.scheduled",
        data: {
          sessionID,
          assistantMessageID: "msg-retry-status",
          attempt: 1,
          at: 1767225600000,
          error: { type: "provider.rate-limit", message: "slow down", status: nonIntegerStatus },
        },
      })

      const retryLines = readDebugLogEvents(debugLogPath).filter(
        (entry) => entry.event === expectedEvent,
      )

      // Assert
      expect(retryLines.length).toBe(expectedLineCount)
      expect("status" in retryLines[0]).toBe(expectedAbsent)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("SessionExecutionFailed_LimitErrorTypes_LogsOneUsageLimitLinePerEvent", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-usage-limit-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const debugLogPath = path.join(stateDir, ".opencode-debug.jsonl")
    const sessionID = "ses-usage-limit"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const limitErrorTypes = [
        "provider.quota",
        "provider.rate-limit",
        "provider.free-limit",
        "provider.model-budget-limit",
      ]
      const expectedLineCount = limitErrorTypes.length
      const expectedEvent = "usage_limit"
      const expectedStatus = 429
      const expectedTrue = true

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        debugLogPath,
      })

      // Act
      await setup(mockCtx.ctx)
      for (const errorType of limitErrorTypes) {
        await mockCtx.pushEventAndFlush({
          type: "session.execution.failed",
          data: {
            sessionID,
            error: { type: errorType, message: "limit reached", status: expectedStatus },
          },
        })
      }

      const limitLines = readDebugLogEvents(debugLogPath).filter(
        (entry) => entry.event === expectedEvent,
      )

      // Assert
      expect(limitLines.length).toBe(expectedLineCount)
      expect(limitLines.map((entry) => entry.errorType)).toEqual(limitErrorTypes)
      expect(
        limitLines.every(
          (entry) => entry.sessionID === sessionID && entry.status === expectedStatus,
        ),
      ).toBe(expectedTrue)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("SessionExecutionFailed_ProviderAuthErrorType_WritesNoUsageLimitLine", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-usage-auth-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const debugLogPath = path.join(stateDir, ".opencode-debug.jsonl")
    const sessionID = "ses-usage-auth"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedLineCount = 0
      const expectedEvent = "usage_limit"

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        debugLogPath,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.pushEventAndFlush({
        type: "session.execution.failed",
        data: { sessionID, error: { type: "provider.auth", message: "bad key", status: 401 } },
      })

      const limitLines = readDebugLogEvents(debugLogPath).filter(
        (entry) => entry.event === expectedEvent,
      )

      // Assert
      expect(limitLines.length).toBe(expectedLineCount)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("RetryAndExecutionFailed_MalformedPayloads_WriteNoLineAndKeepHandlingEvents", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-malformed-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const debugLogPath = path.join(stateDir, ".opencode-debug.jsonl")
    const validSessionID = "ses-malformed-ok"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedRetryLineCount = 1
      const expectedUsageLineCount = 0
      const expectedAt = 1767225600000
      const validRateLimitError = { type: "provider.rate-limit", message: "m" }
      const malformedEvents: unknown[] = [
        {
          type: "session.retry.scheduled",
          data: {
            sessionID: "../x",
            assistantMessageID: "m1",
            attempt: 1,
            at: expectedAt,
            error: validRateLimitError,
          },
        },
        {
          type: "session.retry.scheduled",
          data: {
            assistantMessageID: "m2",
            attempt: 1,
            at: expectedAt,
            error: validRateLimitError,
          },
        },
        {
          type: "session.retry.scheduled",
          data: {
            sessionID: validSessionID,
            assistantMessageID: "m3",
            attempt: 1.5,
            at: expectedAt,
            error: validRateLimitError,
          },
        },
        {
          type: "session.retry.scheduled",
          data: {
            sessionID: validSessionID,
            assistantMessageID: "m4",
            attempt: "2",
            at: expectedAt,
            error: validRateLimitError,
          },
        },
        {
          type: "session.retry.scheduled",
          data: {
            sessionID: validSessionID,
            assistantMessageID: "m5",
            attempt: 1,
            at: "soon",
            error: validRateLimitError,
          },
        },
        {
          type: "session.retry.scheduled",
          data: {
            sessionID: validSessionID,
            assistantMessageID: "m6",
            attempt: 1,
            at: expectedAt,
            error: { type: "", message: "m" },
          },
        },
        {
          type: "session.retry.scheduled",
          data: {
            sessionID: validSessionID,
            assistantMessageID: "m7",
            attempt: 1,
            at: expectedAt,
            error: { message: "m" },
          },
        },
        {
          type: "session.retry.scheduled",
          data: { sessionID: validSessionID, assistantMessageID: "m8", attempt: 1, at: expectedAt },
        },
        { type: "session.retry.scheduled" },
        {
          type: "session.execution.failed",
          data: { sessionID: "../x", error: { type: "provider.quota", message: "m" } },
        },
        {
          type: "session.execution.failed",
          data: { sessionID: validSessionID },
        },
        { type: "session.execution.failed" },
      ]

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        debugLogPath,
      })

      // Act
      await setup(mockCtx.ctx)
      for (const malformed of malformedEvents) {
        await mockCtx.pushEventAndFlush(malformed)
      }
      await mockCtx.pushEventAndFlush({
        type: "session.retry.scheduled",
        data: {
          sessionID: validSessionID,
          assistantMessageID: "m-valid",
          attempt: 1,
          at: expectedAt,
          error: { type: "provider.rate-limit", message: "ok" },
        },
      })

      const events = readDebugLogEvents(debugLogPath)
      const retryLines = events.filter((entry) => entry.event === "provider_retry")
      const usageLines = events.filter((entry) => entry.event === "usage_limit")

      // Assert
      expect(retryLines.length).toBe(expectedRetryLineCount)
      expect(retryLines[0].sessionID).toBe(validSessionID)
      expect(usageLines.length).toBe(expectedUsageLineCount)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("RetryAndExecutionFailed_ErrorMessageAndResponseBody_MarkerTextNeverReachesDebugLog", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-markers-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const debugLogPath = path.join(stateDir, ".opencode-debug.jsonl")
    const sessionID = "ses-markers"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const markerMessage = "sts-marker-message-4d2b"
      const markerBody = "sts-marker-body-8e1f"
      const expectedLineCount = 1
      const expectedUsageLineCount = 1

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        debugLogPath,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.pushEventAndFlush({
        type: "session.retry.scheduled",
        data: {
          sessionID,
          assistantMessageID: "msg-markers",
          attempt: 1,
          at: 1767225600000,
          error: {
            type: "provider.rate-limit",
            message: markerMessage,
            status: 429,
            response: { body: markerBody },
          },
        },
      })
      await mockCtx.pushEventAndFlush({
        type: "session.execution.failed",
        data: {
          sessionID,
          error: {
            type: "provider.quota",
            message: markerMessage,
            response: { body: markerBody },
          },
        },
      })

      const events = readDebugLogEvents(debugLogPath)
      const retryLines = events.filter((entry) => entry.event === "provider_retry")
      const usageLines = events.filter((entry) => entry.event === "usage_limit")
      const rawLog = readDebugLogRaw(debugLogPath)

      // Assert
      expect(retryLines.length).toBe(expectedLineCount)
      expect(usageLines.length).toBe(expectedUsageLineCount)
      expect(rawLog.includes(markerMessage)).toBe(false)
      expect(rawLog.includes(markerBody)).toBe(false)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("RetryAndExecutionFailed_SubagentSession_LogsRetryAndUsageLimitLines", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-subagent-retry-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const debugLogPath = path.join(stateDir, ".opencode-debug.jsonl")
    const sessionID = "ses-subagent-retry"
    const mockCtx = createMockOpenCodeContext({
      workDir: projectDir,
      projectDir,
      sessionGetImpl: async (sid) => ({ id: sid, parentID: "main-1" }),
    })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedLineCount = 1
      const expectedRetryEvent = "provider_retry"
      const expectedUsageEvent = "usage_limit"

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        debugLogPath,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.pushEventAndFlush({
        type: "session.retry.scheduled",
        data: {
          sessionID,
          assistantMessageID: "msg-subagent",
          attempt: 1,
          at: 1767225600000,
          error: { type: "provider.rate-limit", message: "slow down", status: 429 },
        },
      })
      await mockCtx.pushEventAndFlush({
        type: "session.execution.failed",
        data: {
          sessionID,
          error: { type: "provider.free-limit", message: "limit reached", status: 429 },
        },
      })

      const events = readDebugLogEvents(debugLogPath)
      const retryLines = events.filter((entry) => entry.event === expectedRetryEvent)
      const usageLines = events.filter((entry) => entry.event === expectedUsageEvent)

      // Assert
      expect(retryLines.length).toBe(expectedLineCount)
      expect(retryLines[0].sessionID).toBe(sessionID)
      expect(usageLines.length).toBe(expectedLineCount)
      expect(usageLines[0].sessionID).toBe(sessionID)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("SessionIdleEvent_ValidSession_DelegatesStopTurnLogIntoStateDir", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-idle-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const idleSessionID = "ses-idle-1"
    const execSessionID = "ses-exec-1"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedLogPath = path.join(stateDir, ".stop-turn-log.jsonl")
      const expectedRepoLogPath = path.join(projectDir, ".claude", ".stop-turn-log.jsonl")
      const expectedSessionIds = [idleSessionID, execSessionID]
      const expectedTrue = true
      const expectedFalse = false

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.pushEventAndFlush({
        type: "session.idle",
        properties: { sessionID: idleSessionID },
      })
      await mockCtx.pushEventAndFlush({
        type: "session.execution.succeeded",
        sessionID: execSessionID,
      })

      const logExists = fs.existsSync(expectedLogPath)
      const repoLogExists = fs.existsSync(expectedRepoLogPath)
      const records = logExists
        ? fs
            .readFileSync(expectedLogPath, "utf8")
            .trim()
            .split("\n")
            .map((line) => JSON.parse(line))
        : []

      // Assert
      expect(logExists).toBe(expectedTrue)
      expect(repoLogExists).toBe(expectedFalse)
      expect(records.map((r) => r.session_id)).toEqual(expectedSessionIds)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("EventStream_LocationShutdownAndSessionDeleted_ExitsCleanlyAndPrunesState", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-shutdown-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const sessionID = "ses-prune-1"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedInitialGetCount = 1
      const expectedPrunedGetCount = 2
      const expectedFalse = false
      const expectedTrue = true

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      const exitedImmediatelyAfterSetup = mockCtx.isEventLoopExited()

      await mockCtx.triggerSessionHook("prompt", { sessionID })
      const getCountBeforeDelete = mockCtx.getSessionGetCalls().length

      await mockCtx.pushEventAndFlush({
        type: "session.deleted",
        properties: { sessionID },
      })

      await mockCtx.triggerSessionHook("prompt", { sessionID })
      const getCountAfterDelete = mockCtx.getSessionGetCalls().length

      mockCtx.pushEvent({ type: "location.shutdown" })
      const exitedAfterShutdown = await mockCtx.waitForEventLoopExit()

      // Assert
      expect(exitedImmediatelyAfterSetup).toBe(expectedFalse)
      expect(getCountBeforeDelete).toBe(expectedInitialGetCount)
      expect(getCountAfterDelete).toBe(expectedPrunedGetCount)
      expect(exitedAfterShutdown).toBe(expectedTrue)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("EventStream_AsyncSubscribePromise_ConsumesIdleAndExitsOnShutdown", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-async-sub-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const sessionID = "ses-async-sub-1"
    const mockCtx = createMockOpenCodeContext({
      workDir: projectDir,
      projectDir,
      asyncSubscribe: true,
    })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedLogPath = path.join(stateDir, ".stop-turn-log.jsonl")
      const expectedSessionIds = [sessionID]
      const expectedTrue = true

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.pushEventAndFlush({
        type: "session.idle",
        properties: { sessionID },
      })
      mockCtx.pushEvent({ type: "location.shutdown" })
      const exitedAfterShutdown = await mockCtx.waitForEventLoopExit()

      const records = fs
        .readFileSync(expectedLogPath, "utf8")
        .trim()
        .split("\n")
        .map((line) => JSON.parse(line))

      // Assert
      expect(exitedAfterShutdown).toBe(expectedTrue)
      expect(records.map((r) => r.session_id)).toEqual(expectedSessionIds)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("LifecycleFailOpen_UnsafeSessionIdAndMissingHooks_NeverThrowAndWriteNothing", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-fail-missing-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const missingHooksDir = path.join(tmpDir, "hooks-missing")
    const unsafeSessionID = "../escape"
    const missingCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })
      fs.mkdirSync(stateDir, { recursive: true })

      const expectedFalse = false
      const expectedNull = null
      const expectedEmptyPuts: CapturedPutCall[] = []

      const setup = createPluginSetup({
        hooksDir: missingHooksDir,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(missingCtx.ctx)
      const promptErr = await missingCtx
        .triggerSessionHook("prompt", { sessionID: unsafeSessionID })
        .then(
          () => null,
          (err) => err,
        )
      const idleErr = await missingCtx
        .pushEventAndFlush({
          type: "session.idle",
          properties: { sessionID: unsafeSessionID },
        })
        .then(
          () => null,
          (err) => err,
        )

      // Assert
      expect(promptErr).toBe(expectedNull)
      expect(idleErr).toBe(expectedNull)
      expect(missingCtx.getPutCalls()).toEqual(expectedEmptyPuts)
      expect(fs.existsSync(path.join(tmpDir, ".bootstrap-pending-escape"))).toBe(expectedFalse)
    } finally {
      missingCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("LifecycleFailOpen_NonZeroHookExit_DoesNotInjectAndNeverThrows", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-fail-exit-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const badExitHooksDir = path.join(tmpDir, "hooks-bad-exit")
    const badExitCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })
      fs.mkdirSync(stateDir, { recursive: true })

      writeExecutableScript(
        path.join(badExitHooksDir, "session-start.sh"),
        '#!/usr/bin/env bash\nprintf \'{"hookSpecificOutput":{"additionalContext":"MUST_NOT_INJECT"}}\'\nexit 1\n',
      )
      writeExecutableScript(
        path.join(badExitHooksDir, "pre-message-gates.sh"),
        '#!/usr/bin/env bash\nprintf \'{"hookSpecificOutput":{"additionalContext":"MUST_NOT_INJECT"}}\'\nexit 1\n',
      )
      writeExecutableScript(
        path.join(badExitHooksDir, "pre-message.sh"),
        "#!/usr/bin/env bash\nexit 1\n",
      )

      const expectedNull = null
      const expectedEmptyPuts: CapturedPutCall[] = []
      const expectedInjectedMarker = "MUST_NOT_INJECT"

      const setup = createPluginSetup({
        hooksDir: badExitHooksDir,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(badExitCtx.ctx)
      const promptErr = await badExitCtx
        .triggerSessionHook("prompt", { sessionID: "ses-bad-exit" })
        .then(
          () => null,
          (err) => err,
        )
      const putCalls = badExitCtx.getPutCalls()
      const allContent = putCalls.map((c) => c.value).join("\n")

      // Assert
      expect(promptErr).toBe(expectedNull)
      expect(putCalls).toEqual(expectedEmptyPuts)
      expect(allContent).not.toContain(expectedInjectedMarker)
    } finally {
      badExitCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("LifecycleFailOpen_MalformedJsonHookOutput_DoesNotInjectAndResolvesCleanly", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-fail-json-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const malformedHooksDir = path.join(tmpDir, "hooks-malformed")
    const sessionID = "ses-malformed"
    const malformedCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })
      fs.mkdirSync(stateDir, { recursive: true })

      writeExecutableScript(
        path.join(malformedHooksDir, "session-start.sh"),
        "#!/usr/bin/env bash\nprintf 'not-valid-json{{{'\nexit 0\n",
      )
      writeExecutableScript(
        path.join(malformedHooksDir, "pre-message-gates.sh"),
        "#!/usr/bin/env bash\nprintf 'still-not-json{{{'\nexit 0\n",
      )

      const expectedNull = null
      const expectedEmptyPuts: CapturedPutCall[] = []
      const expectedEmptyInstructions: Array<{ id: string; content: string }> = []

      const setup = createPluginSetup({
        hooksDir: malformedHooksDir,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(malformedCtx.ctx)
      const promptErr = await malformedCtx
        .triggerSessionHook("prompt", { sessionID })
        .then(
          () => null,
          (err) => err,
        )

      // Assert
      expect(promptErr).toBe(expectedNull)
      expect(malformedCtx.getPutCalls()).toEqual(expectedEmptyPuts)
      expect(malformedCtx.getInstructions(sessionID)).toEqual(expectedEmptyInstructions)
    } finally {
      malformedCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("LifecycleFailOpen_SlowHooks_TimesOutBoundedAndNeverWedges", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-fail-slow-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const slowHooksDir = path.join(tmpDir, "hooks-slow")
    const slowCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })
      fs.mkdirSync(stateDir, { recursive: true })

      writeExecutableScript(
        path.join(slowHooksDir, "session-start.sh"),
        "#!/usr/bin/env bash\nsleep 2\nexit 0\n",
      )
      writeExecutableScript(
        path.join(slowHooksDir, "pre-message-gates.sh"),
        "#!/usr/bin/env bash\nsleep 2\nexit 0\n",
      )

      const expectedNull = null
      const expectedMaxTimeoutElapsedMs = 1500
      const expectedEmptyPuts: CapturedPutCall[] = []

      const setup = createPluginSetup({
        hooksDir: slowHooksDir,
        skillsDir,
        stateDir,
        hookTimeoutMs: 50,
      })

      // Act
      await setup(slowCtx.ctx)
      const timeoutStartMs = Date.now()
      const promptErr = await slowCtx
        .triggerSessionHook("prompt", { sessionID: "ses-slow" })
        .then(
          () => null,
          (err) => err,
        )
      const timeoutElapsedMs = Date.now() - timeoutStartMs

      // Assert
      expect(promptErr).toBe(expectedNull)
      expect(timeoutElapsedMs).toBeLessThan(expectedMaxTimeoutElapsedMs)
      expect(slowCtx.getPutCalls()).toEqual(expectedEmptyPuts)
    } finally {
      slowCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("LifecycleFailOpen_ThrowingInstructionPut_CompletesPromptAndStampsFlags", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-fail-put-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const sessionID = "ses-put-throw"
    let putAttempts = 0

    const throwingPutCtx = createMockOpenCodeContext({
      workDir: projectDir,
      projectDir,
      putImpl: () => {
        putAttempts += 1
        throw new Error("put failed")
      },
    })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })
      fs.mkdirSync(stateDir, { recursive: true })

      const expectedNull = null
      const expectedTrue = true
      const expectedMinPutAttempts = 2
      const expectedEmptyPuts: CapturedPutCall[] = []

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(throwingPutCtx.ctx)
      const promptErr = await throwingPutCtx
        .triggerSessionHook("prompt", { sessionID })
        .then(
          () => null,
          (err) => err,
        )

      const bootstrapStamped = fs.existsSync(
        path.join(stateDir, `.bootstrap-pending-${sessionID}`),
      )
      const honestyStamped = fs.existsSync(path.join(stateDir, `.honesty-pending-${sessionID}`))
      const communicationStamped = fs.existsSync(
        path.join(stateDir, `.communication-pending-${sessionID}`),
      )

      // Assert
      expect(promptErr).toBe(expectedNull)
      expect(putAttempts).toBeGreaterThanOrEqual(expectedMinPutAttempts)
      expect(throwingPutCtx.getPutCalls()).toEqual(expectedEmptyPuts)
      expect(bootstrapStamped).toBe(expectedTrue)
      expect(honestyStamped).toBe(expectedTrue)
      expect(communicationStamped).toBe(expectedTrue)
    } finally {
      throwingPutCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("DebugLogging_EnabledWithStateDir_WritesJsonlDiagnostics", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-debug-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const debugLogPath = path.join(stateDir, ".opencode-debug.jsonl")
    const prevDebugEnv = process.env.STS_OPENCODE_DEBUG
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })
      process.env.STS_OPENCODE_DEBUG = "1"

      const expectedTrue = true
      const expectedFalse = false
      const expectedMinLines = 1

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        debugLogPath,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID: "ses-debug-1" })

      const debugLogExists = fs.existsSync(debugLogPath)
      const repoClaudeExists = fs.existsSync(path.join(projectDir, ".claude"))
      const lines = debugLogExists
        ? fs
            .readFileSync(debugLogPath, "utf8")
            .trim()
            .split("\n")
            .filter((line) => line.length > 0)
        : []
      const parsedLines = lines.map((line) => JSON.parse(line))

      // Assert
      expect(debugLogExists).toBe(expectedTrue)
      expect(repoClaudeExists).toBe(expectedFalse)
      expect(parsedLines.length).toBeGreaterThanOrEqual(expectedMinLines)
    } finally {
      mockCtx.closeEvents()
      if (prevDebugEnv === undefined) {
        delete process.env.STS_OPENCODE_DEBUG
      } else {
        process.env.STS_OPENCODE_DEBUG = prevDebugEnv
      }
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("TranslateToolCall_AllOpenCodeV2Tools_MapsFieldsAndPreservesEmptyPath", () => {
    // Arrange
    const workDir = "/tmp/sts-oc-workdir"
    const expectedSkillTool = "Skill"
    const expectedBashTool = "Bash"
    const expectedEditTool = "Edit"
    const expectedWriteTool = "Write"
    const expectedReadTool = "Read"
    const expectedAgentTool = "Agent"
    const expectedUnknownTool = "custom_lint"
    const expectedSkillFromId = "session-bootstrap"
    const expectedSkillFromName = "honesty"
    const expectedSkillFromSkill = "communication"
    const expectedCommand = "git status --short"
    const expectedEditPath = path.resolve(workDir, "src/app.ts")
    const expectedWritePath = path.resolve(workDir, "out/notes.txt")
    const expectedReadPath = path.resolve(workDir, "docs/README.md")
    const expectedEmptyPath = ""
    const expectedOldString = "before"
    const expectedNewString = "after"
    const expectedTrue = true
    const expectedContent = "hello world"
    const expectedSubagentPrompt = "Implement task"
    const expectedUnknownTarget = "all"

    // Act
    const skillById = translateToolCall("skill", { id: expectedSkillFromId }, workDir)
    const skillByName = translateToolCall("skill", { name: expectedSkillFromName }, workDir)
    const skillBySkill = translateToolCall("skill", { skill: expectedSkillFromSkill }, workDir)
    const shellCall = translateToolCall("shell", { command: expectedCommand }, workDir)
    const editCall = translateToolCall(
      "edit",
      {
        path: "src/app.ts",
        oldString: expectedOldString,
        newString: expectedNewString,
        replaceAll: expectedTrue,
      },
      workDir,
    )
    const editEmptyPathCall = translateToolCall(
      "edit",
      { path: "", oldString: expectedOldString, newString: expectedNewString },
      workDir,
    )
    const writeCall = translateToolCall(
      "write",
      { path: "out/notes.txt", content: expectedContent },
      workDir,
    )
    const writeEmptyPathCall = translateToolCall(
      "write",
      { path: "", content: expectedContent },
      workDir,
    )
    const readCall = translateToolCall("read", { path: "docs/README.md" }, workDir)
    const readEmptyPathCall = translateToolCall("read", { path: "" }, workDir)
    const subagentCall = translateToolCall(
      "subagent",
      { prompt: expectedSubagentPrompt },
      workDir,
    )
    const unknownCall = translateToolCall(
      expectedUnknownTool,
      { target: expectedUnknownTarget },
      workDir,
    )

    // Assert
    expect(skillById).toEqual({
      tool_name: expectedSkillTool,
      tool_input: { skill: expectedSkillFromId },
    })
    expect(skillByName).toEqual({
      tool_name: expectedSkillTool,
      tool_input: { skill: expectedSkillFromName },
    })
    expect(skillBySkill).toEqual({
      tool_name: expectedSkillTool,
      tool_input: { skill: expectedSkillFromSkill },
    })
    expect(shellCall).toEqual({
      tool_name: expectedBashTool,
      tool_input: { command: expectedCommand },
    })
    expect(editCall).toEqual({
      tool_name: expectedEditTool,
      tool_input: {
        file_path: expectedEditPath,
        old_string: expectedOldString,
        new_string: expectedNewString,
        replace_all: expectedTrue,
      },
    })
    expect(editEmptyPathCall.tool_name).toBe(expectedEditTool)
    expect(editEmptyPathCall.tool_input.file_path).toBe(expectedEmptyPath)
    expect(writeCall).toEqual({
      tool_name: expectedWriteTool,
      tool_input: {
        file_path: expectedWritePath,
        content: expectedContent,
      },
    })
    expect(writeEmptyPathCall.tool_name).toBe(expectedWriteTool)
    expect(writeEmptyPathCall.tool_input.file_path).toBe(expectedEmptyPath)
    expect(readCall).toEqual({
      tool_name: expectedReadTool,
      tool_input: { file_path: expectedReadPath },
    })
    expect(readEmptyPathCall.tool_name).toBe(expectedReadTool)
    expect(readEmptyPathCall.tool_input.file_path).toBe(expectedEmptyPath)
    expect(subagentCall.tool_name).toBe(expectedAgentTool)
    expect(subagentCall.tool_input.prompt).toBe(expectedSubagentPrompt)
    expect(unknownCall).toEqual({
      tool_name: expectedUnknownTool,
      tool_input: { target: expectedUnknownTarget },
    })
  })

  test("ExecuteBefore_BootstrapPending_DeniesShellAndAllowsBootstrapSkill", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-before-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const sessionID = "ses-before-1"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedBootstrapMarker = "session-bootstrap"
      const expectedNull = null

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID })

      const shellError = await mockCtx
        .triggerToolHook("execute.before", {
          sessionID,
          tool: "shell",
          input: { command: "echo hello" },
        })
        .then(
          () => null,
          (err) => err,
        )

      const skillError = await mockCtx
        .triggerToolHook("execute.before", {
          sessionID,
          tool: "skill",
          input: { id: "session-bootstrap" },
        })
        .then(
          () => null,
          (err) => err,
        )

      // Assert
      expect(shellError).toBeInstanceOf(HookDenyError)
      expect((shellError as Error).message).toContain(expectedBootstrapMarker)
      expect(skillError).toBe(expectedNull)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ExecuteBefore_PeerSkillsBothPending_DeniesReadAndNonPeerSkill", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-peer-both-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const sessionID = "ses-peer-both-1"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedHonestyMarker = "honesty"
      const expectedCommunicationMarker = "communication"
      const expectedBootstrapPrefix = "bootstrap-gate:"
      const expectedInstructionMarker = "Invoke each with the Skill tool, then retry."
      const expectedTrue = true

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID })
      await completeSkillTool(mockCtx, sessionID, "session-bootstrap")

      const readErr = await runToolBefore(mockCtx, sessionID, "read", {
        path: "README.md",
      })
      const nonPeerSkillErr = await runToolBefore(mockCtx, sessionID, "skill", {
        id: "brainstorming",
      })

      // Assert
      expect(readErr).toBeInstanceOf(HookDenyError)
      expect((readErr as Error).message.startsWith(expectedBootstrapPrefix)).toBe(expectedTrue)
      expect((readErr as Error).message).toContain(expectedHonestyMarker)
      expect((readErr as Error).message).toContain(expectedCommunicationMarker)
      expect((readErr as Error).message).toContain(expectedInstructionMarker)

      expect(nonPeerSkillErr).toBeInstanceOf(HookDenyError)
      expect((nonPeerSkillErr as Error).message.startsWith(expectedBootstrapPrefix)).toBe(
        expectedTrue,
      )
      expect((nonPeerSkillErr as Error).message).toContain(expectedHonestyMarker)
      expect((nonPeerSkillErr as Error).message).toContain(expectedCommunicationMarker)
      expect((nonPeerSkillErr as Error).message).toContain(expectedInstructionMarker)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ExecuteBefore_SinglePeerSkillPending_DeniesReadNamingOnlyMissingSkill", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-peer-single-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const sessionMissingComm = "ses-peer-comm"
    const sessionMissingHonesty = "ses-peer-honesty"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedHonestyMarker = "honesty"
      const expectedCommunicationMarker = "communication"
      const expectedBootstrapPrefix = "bootstrap-gate:"
      const expectedSingleInstruction = "Invoke it with the Skill tool, then retry."
      const expectedTrue = true
      const expectedFalse = false

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID: sessionMissingComm })
      await completeSkillTool(mockCtx, sessionMissingComm, "session-bootstrap")
      await completeSkillTool(mockCtx, sessionMissingComm, "honesty")
      const readMissingCommErr = await runToolBefore(mockCtx, sessionMissingComm, "read", {
        path: "README.md",
      })

      await mockCtx.triggerSessionHook("prompt", { sessionID: sessionMissingHonesty })
      await completeSkillTool(mockCtx, sessionMissingHonesty, "session-bootstrap")
      await completeSkillTool(mockCtx, sessionMissingHonesty, "communication")
      const readMissingHonestyErr = await runToolBefore(
        mockCtx,
        sessionMissingHonesty,
        "read",
        { path: "README.md" },
      )

      // Assert
      expect(readMissingCommErr).toBeInstanceOf(HookDenyError)
      const missingCommMsg = (readMissingCommErr as Error).message
      expect(missingCommMsg.startsWith(expectedBootstrapPrefix)).toBe(expectedTrue)
      expect(missingCommMsg).toContain(expectedCommunicationMarker)
      expect(missingCommMsg.includes(expectedHonestyMarker)).toBe(expectedFalse)
      expect(missingCommMsg).toContain(expectedSingleInstruction)

      expect(readMissingHonestyErr).toBeInstanceOf(HookDenyError)
      const missingHonestyMsg = (readMissingHonestyErr as Error).message
      expect(missingHonestyMsg.startsWith(expectedBootstrapPrefix)).toBe(expectedTrue)
      expect(missingHonestyMsg).toContain(expectedHonestyMarker)
      expect(missingHonestyMsg.includes(expectedCommunicationMarker)).toBe(expectedFalse)
      expect(missingHonestyMsg).toContain(expectedSingleInstruction)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ExecuteBefore_PeerSkillsPending_AllowsBareAndPrefixedPeerSkillsInEitherOrder", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-peer-order-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const bareSessionID = "ses-peer-bare"
    const prefixedSessionID = "ses-peer-prefixed"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedNull = null
      const expectedFalse = false

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)

      await mockCtx.triggerSessionHook("prompt", { sessionID: bareSessionID })
      await completeSkillTool(mockCtx, bareSessionID, "session-bootstrap")
      const bareHonestyBeforeErr = await runToolBefore(mockCtx, bareSessionID, "skill", {
        id: "honesty",
      })
      const bareCommBeforeErr = await runToolBefore(mockCtx, bareSessionID, "skill", {
        id: "communication",
      })
      await completeSkillTool(mockCtx, bareSessionID, "honesty")
      const bareCommAfterHonestyErr = await runToolBefore(mockCtx, bareSessionID, "skill", {
        id: "communication",
      })
      await completeSkillTool(mockCtx, bareSessionID, "communication")
      const bareReadAfterBothErr = await runToolBefore(mockCtx, bareSessionID, "read", {
        path: "README.md",
      })
      const bareHonestyPendingExists = fs.existsSync(
        path.join(stateDir, `.honesty-pending-${bareSessionID}`),
      )
      const bareCommPendingExists = fs.existsSync(
        path.join(stateDir, `.communication-pending-${bareSessionID}`),
      )

      await mockCtx.triggerSessionHook("prompt", { sessionID: prefixedSessionID })
      await completeSkillTool(mockCtx, prefixedSessionID, "session-bootstrap")
      const prefixedCommBeforeErr = await runToolBefore(
        mockCtx,
        prefixedSessionID,
        "skill",
        { id: "story-to-ship:communication" },
      )
      await completeSkillTool(mockCtx, prefixedSessionID, "story-to-ship:communication")
      const prefixedHonestyAfterCommErr = await runToolBefore(
        mockCtx,
        prefixedSessionID,
        "skill",
        { id: "story-to-ship:honesty" },
      )
      await completeSkillTool(mockCtx, prefixedSessionID, "story-to-ship:honesty")
      const prefixedReadAfterBothErr = await runToolBefore(
        mockCtx,
        prefixedSessionID,
        "read",
        { path: "README.md" },
      )
      const prefixedHonestyPendingExists = fs.existsSync(
        path.join(stateDir, `.honesty-pending-${prefixedSessionID}`),
      )
      const prefixedCommPendingExists = fs.existsSync(
        path.join(stateDir, `.communication-pending-${prefixedSessionID}`),
      )

      // Assert
      expect(bareHonestyBeforeErr).toBe(expectedNull)
      expect(bareCommBeforeErr).toBe(expectedNull)
      expect(bareCommAfterHonestyErr).toBe(expectedNull)
      expect(bareReadAfterBothErr).toBe(expectedNull)
      expect(bareHonestyPendingExists).toBe(expectedFalse)
      expect(bareCommPendingExists).toBe(expectedFalse)

      expect(prefixedCommBeforeErr).toBe(expectedNull)
      expect(prefixedHonestyAfterCommErr).toBe(expectedNull)
      expect(prefixedReadAfterBothErr).toBe(expectedNull)
      expect(prefixedHonestyPendingExists).toBe(expectedFalse)
      expect(prefixedCommPendingExists).toBe(expectedFalse)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ExecuteBefore_PeerSkillsPending_AllowsBootstrapSkillWhenBootstrapCleared", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-peer-boot-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const sessionID = "ses-peer-boot-1"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedNull = null
      const expectedFalse = false
      const expectedTrue = true

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID })
      await completeSkillTool(mockCtx, sessionID, "session-bootstrap")

      const bootstrapPendingExists = fs.existsSync(
        path.join(stateDir, `.bootstrap-pending-${sessionID}`),
      )
      const bareBootstrapErr = await runToolBefore(mockCtx, sessionID, "skill", {
        id: "session-bootstrap",
      })
      const prefixedBootstrapErr = await runToolBefore(mockCtx, sessionID, "skill", {
        id: "story-to-ship:session-bootstrap",
      })
      const honestyStillPending = fs.existsSync(
        path.join(stateDir, `.honesty-pending-${sessionID}`),
      )
      const commStillPending = fs.existsSync(
        path.join(stateDir, `.communication-pending-${sessionID}`),
      )

      // Assert
      expect(bootstrapPendingExists).toBe(expectedFalse)
      expect(bareBootstrapErr).toBe(expectedNull)
      expect(prefixedBootstrapErr).toBe(expectedNull)
      expect(honestyStillPending).toBe(expectedTrue)
      expect(commStillPending).toBe(expectedTrue)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ExecuteBefore_PeerSkillsPending_DeniesTrailingColonAndAllowsOtherPluginPrefix", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-peer-colon-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const sessionID = "ses-peer-colon-1"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedNull = null
      const expectedTrue = true
      const expectedFalse = false
      const expectedBootstrapPrefix = "bootstrap-gate:"
      const expectedHonestyMarker = "honesty"
      const expectedCommunicationMarker = "communication"

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID })
      await completeSkillTool(mockCtx, sessionID, "session-bootstrap")

      const trailingHonestyErr = await runToolBefore(mockCtx, sessionID, "skill", {
        id: "honesty:",
      })
      const trailingCommErr = await runToolBefore(mockCtx, sessionID, "skill", {
        id: "communication:",
      })
      const otherPrefixHonestyErr = await runToolBefore(mockCtx, sessionID, "skill", {
        id: "other:honesty",
      })
      await completeSkillTool(mockCtx, sessionID, "other:honesty")
      const honestyPendingAfterOtherPrefix = fs.existsSync(
        path.join(stateDir, `.honesty-pending-${sessionID}`),
      )
      const commPendingAfterOtherPrefix = fs.existsSync(
        path.join(stateDir, `.communication-pending-${sessionID}`),
      )
      const readAfterOtherPrefixErr = await runToolBefore(mockCtx, sessionID, "read", {
        path: "README.md",
      })

      // Assert
      expect(trailingHonestyErr).toBeInstanceOf(HookDenyError)
      expect((trailingHonestyErr as Error).message.startsWith(expectedBootstrapPrefix)).toBe(
        expectedTrue,
      )
      expect(trailingCommErr).toBeInstanceOf(HookDenyError)
      expect((trailingCommErr as Error).message.startsWith(expectedBootstrapPrefix)).toBe(
        expectedTrue,
      )
      expect(otherPrefixHonestyErr).toBe(expectedNull)
      expect(honestyPendingAfterOtherPrefix).toBe(expectedFalse)
      expect(commPendingAfterOtherPrefix).toBe(expectedTrue)
      expect(readAfterOtherPrefixErr).toBeInstanceOf(HookDenyError)
      expect(
        (readAfterOtherPrefixErr as Error).message.startsWith(expectedBootstrapPrefix),
      ).toBe(expectedTrue)
      expect((readAfterOtherPrefixErr as Error).message).toContain(expectedCommunicationMarker)
      expect(
        (readAfterOtherPrefixErr as Error).message.includes(expectedHonestyMarker),
      ).toBe(expectedFalse)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ToolHooks_SubagentSession_ExemptWhenMainSessionPeerFlagsPending", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-subpeer-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const mainSessionID = "ses-main-peer"
    const subagentSessionID = "ses-sub-peer"
    const mockCtx = createMockOpenCodeContext({
      workDir: projectDir,
      projectDir,
      sessionGetImpl: async (sid) =>
        sid === subagentSessionID ? { id: sid, parentID: mainSessionID } : { id: sid },
    })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedNull = null
      const expectedTrue = true
      const expectedHonestyMarker = "honesty"
      const expectedCommunicationMarker = "communication"

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID: mainSessionID })
      await completeSkillTool(mockCtx, mainSessionID, "session-bootstrap")

      const subagentReadErr = await runToolBefore(mockCtx, subagentSessionID, "read", {
        path: "README.md",
      })
      const subagentSkillErr = await runToolBefore(mockCtx, subagentSessionID, "skill", {
        id: "brainstorming",
      })
      await completeSkillTool(mockCtx, subagentSessionID, "honesty")
      await completeSkillTool(mockCtx, subagentSessionID, "communication")

      const mainHonestyStillPending = fs.existsSync(
        path.join(stateDir, `.honesty-pending-${mainSessionID}`),
      )
      const mainCommStillPending = fs.existsSync(
        path.join(stateDir, `.communication-pending-${mainSessionID}`),
      )
      const mainReadErr = await runToolBefore(mockCtx, mainSessionID, "read", {
        path: "README.md",
      })

      // Assert
      expect(subagentReadErr).toBe(expectedNull)
      expect(subagentSkillErr).toBe(expectedNull)
      expect(mainHonestyStillPending).toBe(expectedTrue)
      expect(mainCommStillPending).toBe(expectedTrue)
      expect(mainReadErr).toBeInstanceOf(HookDenyError)
      expect((mainReadErr as Error).message).toContain(expectedHonestyMarker)
      expect((mainReadErr as Error).message).toContain(expectedCommunicationMarker)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ExecuteAfter_CompletedVsErroredSkill_ClearsGateOnlyOnCompletedAndRemovesStsGates", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-after-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const sessionID = "ses-after-1"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedTrue = true
      const expectedFalse = false
      const expectedNull = null
      const expectedGatesId = "sts-gates"
      const expectedBootstrapMarker = "session-bootstrap"
      const expectedPeerMarker = "honesty and communication"

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID })

      const bootstrapFlag = path.join(stateDir, `.bootstrap-pending-${sessionID}`)
      const honestyFlag = path.join(stateDir, `.honesty-pending-${sessionID}`)
      const communicationFlag = path.join(stateDir, `.communication-pending-${sessionID}`)
      const gatesPresentInitially = mockCtx
        .getInstructions(sessionID)
        .some((e) => e.id === expectedGatesId)

      await mockCtx.triggerToolHook("execute.after", {
        sessionID,
        tool: "skill",
        input: { id: "session-bootstrap" },
        status: "error",
      })
      const bootstrapExistsAfterError = fs.existsSync(bootstrapFlag)
      const shellErrAfterError = await mockCtx
        .triggerToolHook("execute.before", {
          sessionID,
          tool: "shell",
          input: { command: "echo blocked" },
        })
        .then(
          () => null,
          (err) => err,
        )

      await mockCtx.triggerToolHook("execute.after", {
        sessionID,
        tool: "skill",
        input: { id: "session-bootstrap" },
        status: "completed",
      })
      const bootstrapExistsAfterComplete = fs.existsSync(bootstrapFlag)
      const shellErrAfterBootstrap = await mockCtx
        .triggerToolHook("execute.before", {
          sessionID,
          tool: "shell",
          input: { command: "echo blocked-by-peer" },
        })
        .then(
          () => null,
          (err) => err,
        )

      await mockCtx.triggerToolHook("execute.after", {
        sessionID,
        tool: "skill",
        input: { id: "honesty" },
        status: "completed",
      })
      await mockCtx.triggerToolHook("execute.after", {
        sessionID,
        tool: "skill",
        input: { id: "communication" },
        status: "completed",
      })

      const honestyExistsAfterComplete = fs.existsSync(honestyFlag)
      const communicationExistsAfterComplete = fs.existsSync(communicationFlag)
      const shellErrAfterComplete = await mockCtx
        .triggerToolHook("execute.before", {
          sessionID,
          tool: "shell",
          input: { command: "echo ok" },
        })
        .then(
          () => null,
          (err) => err,
        )
      const removeCalls = mockCtx.getRemoveCalls()
      const gatesPresentAfterAllCleared = mockCtx
        .getInstructions(sessionID)
        .some((e) => e.id === expectedGatesId)

      // Assert
      expect(gatesPresentInitially).toBe(expectedTrue)
      expect(bootstrapExistsAfterError).toBe(expectedTrue)
      expect(shellErrAfterError).toBeInstanceOf(HookDenyError)
      expect((shellErrAfterError as Error).message).toContain(expectedBootstrapMarker)

      expect(bootstrapExistsAfterComplete).toBe(expectedFalse)
      expect(shellErrAfterBootstrap).toBeInstanceOf(HookDenyError)
      expect((shellErrAfterBootstrap as Error).message).toContain(expectedPeerMarker)
      expect(shellErrAfterComplete).toBe(expectedNull)

      expect(honestyExistsAfterComplete).toBe(expectedFalse)
      expect(communicationExistsAfterComplete).toBe(expectedFalse)
      expect(
        removeCalls.some((c) => c.sessionID === sessionID && c.id === expectedGatesId),
      ).toBe(expectedTrue)
      expect(gatesPresentAfterAllCleared).toBe(expectedFalse)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ExecuteAfter_ErroredPeerSkills_LeavesPeerFlagsPending", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-after-peer-err-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const sessionID = "ses-after-peer-err-1"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedTrue = true
      const expectedBootstrapPrefix = "bootstrap-gate:"
      const expectedPeerMarker = "honesty and communication"

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID })
      await completeSkillTool(mockCtx, sessionID, "session-bootstrap")

      await mockCtx.triggerToolHook("execute.after", {
        sessionID,
        tool: "skill",
        input: { id: "honesty" },
        status: "error",
      })
      await mockCtx.triggerToolHook("execute.after", {
        sessionID,
        tool: "skill",
        input: { id: "communication" },
        status: "error",
      })

      const honestyExistsAfterError = fs.existsSync(
        path.join(stateDir, `.honesty-pending-${sessionID}`),
      )
      const commExistsAfterError = fs.existsSync(
        path.join(stateDir, `.communication-pending-${sessionID}`),
      )
      const readErrAfterPeerErrors = await runToolBefore(mockCtx, sessionID, "read", {
        path: "README.md",
      })

      // Assert
      expect(honestyExistsAfterError).toBe(expectedTrue)
      expect(commExistsAfterError).toBe(expectedTrue)
      expect(readErrAfterPeerErrors).toBeInstanceOf(HookDenyError)
      expect((readErrAfterPeerErrors as Error).message.startsWith(expectedBootstrapPrefix)).toBe(
        expectedTrue,
      )
      expect((readErrAfterPeerErrors as Error).message).toContain(expectedPeerMarker)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ExecuteAfter_ErroredShellCall_DebugLogRecordsOneToolErrorLine", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-err-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const debugLogPath = path.join(stateDir, ".opencode-debug.jsonl")
    const sessionID = "ses-err-1"
    const prevDebugEnv = process.env.STS_OPENCODE_DEBUG
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })
      process.env.STS_OPENCODE_DEBUG = "1"

      const expectedCount = 1
      const expectedEvent = "tool_error"
      const expectedTool = "shell"

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        debugLogPath,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerToolHook("execute.after", {
        sessionID,
        tool: "shell",
        status: "error",
        input: { command: "make-believe-cmd" },
        error: { message: "made-up failure" },
      })

      const toolErrorLines = readDebugLogEvents(debugLogPath).filter(
        (entry) => entry.event === expectedEvent,
      )

      // Assert
      expect(toolErrorLines.length).toBe(expectedCount)
      expect(toolErrorLines[0].sessionID).toBe(sessionID)
      expect(toolErrorLines[0].tool).toBe(expectedTool)
    } finally {
      mockCtx.closeEvents()
      if (prevDebugEnv === undefined) {
        delete process.env.STS_OPENCODE_DEBUG
      } else {
        process.env.STS_OPENCODE_DEBUG = prevDebugEnv
      }
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ExecuteAfter_CompletedShellAndSkillCalls_AddNoToolErrorLine", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-ok-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const debugLogPath = path.join(stateDir, ".opencode-debug.jsonl")
    const sessionID = "ses-ok-1"
    const prevDebugEnv = process.env.STS_OPENCODE_DEBUG
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })
      process.env.STS_OPENCODE_DEBUG = "1"

      const expectedCount = 0
      const expectedEvent = "tool_error"

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        debugLogPath,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerToolHook("execute.after", {
        sessionID,
        tool: "shell",
        status: "completed",
        input: { command: "made-up-ok" },
      })
      await mockCtx.triggerToolHook("execute.after", {
        sessionID,
        tool: "skill",
        status: "completed",
        input: { id: "honesty" },
      })

      const toolErrorLines = readDebugLogEvents(debugLogPath).filter(
        (entry) => entry.event === expectedEvent,
      )

      // Assert
      expect(toolErrorLines.length).toBe(expectedCount)
    } finally {
      mockCtx.closeEvents()
      if (prevDebugEnv === undefined) {
        delete process.env.STS_OPENCODE_DEBUG
      } else {
        process.env.STS_OPENCODE_DEBUG = prevDebugEnv
      }
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ExecuteAfter_ErroredSubagentCall_DebugLogRecordsToolErrorLine", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-suberr-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const debugLogPath = path.join(stateDir, ".opencode-debug.jsonl")
    const mainSessionID = "ses-suberr-main"
    const subagentSessionID = "ses-suberr-sub"
    const prevDebugEnv = process.env.STS_OPENCODE_DEBUG
    const mockCtx = createMockOpenCodeContext({
      workDir: projectDir,
      projectDir,
      sessionGetImpl: async (sid) =>
        sid === subagentSessionID ? { id: sid, parentID: mainSessionID } : { id: sid },
    })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })
      process.env.STS_OPENCODE_DEBUG = "1"

      const expectedCount = 1
      const expectedEvent = "tool_error"

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        debugLogPath,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerToolHook("execute.after", {
        sessionID: subagentSessionID,
        tool: "shell",
        status: "error",
        input: { command: "made-up-sub-cmd" },
        error: { message: "made-up sub failure" },
      })

      const toolErrorLines = readDebugLogEvents(debugLogPath).filter(
        (entry) => entry.event === expectedEvent,
      )

      // Assert
      expect(toolErrorLines.length).toBe(expectedCount)
      expect(toolErrorLines[0].sessionID).toBe(subagentSessionID)
    } finally {
      mockCtx.closeEvents()
      if (prevDebugEnv === undefined) {
        delete process.env.STS_OPENCODE_DEBUG
      } else {
        process.env.STS_OPENCODE_DEBUG = prevDebugEnv
      }
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ExecuteAfter_ErroredCallWithMarkerText_DebugLogNeverStoresInputOrErrorText", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-marker-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const debugLogPath = path.join(stateDir, ".opencode-debug.jsonl")
    const sessionID = "ses-marker-1"
    const prevDebugEnv = process.env.STS_OPENCODE_DEBUG
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })
      process.env.STS_OPENCODE_DEBUG = "1"

      const expectedCount = 1
      const expectedEvent = "tool_error"
      const forbiddenMarker = "MARKER_X"

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        debugLogPath,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerToolHook("execute.after", {
        sessionID,
        tool: "shell",
        status: "error",
        input: { command: `echo ${forbiddenMarker}` },
        error: { message: `made-up failure containing ${forbiddenMarker}` },
      })

      const toolErrorLines = readDebugLogEvents(debugLogPath).filter(
        (entry) => entry.event === expectedEvent,
      )
      const rawLog = readDebugLogRaw(debugLogPath)

      // Assert
      expect(toolErrorLines.length).toBe(expectedCount)
      expect(rawLog.includes(forbiddenMarker)).toBe(false)
    } finally {
      mockCtx.closeEvents()
      if (prevDebugEnv === undefined) {
        delete process.env.STS_OPENCODE_DEBUG
      } else {
        process.env.STS_OPENCODE_DEBUG = prevDebugEnv
      }
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ExecuteBefore_DeniedShellCall_DebugLogRecordsToolDeniedWithoutToolError", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-deny-log-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const debugLogPath = path.join(stateDir, ".opencode-debug.jsonl")
    const sessionID = "ses-deny-1"
    const prevDebugEnv = process.env.STS_OPENCODE_DEBUG
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })
      process.env.STS_OPENCODE_DEBUG = "1"

      const expectedDenyCount = 1
      const expectedErrorCount = 0
      const expectedBootstrapMarker = "session-bootstrap"

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        debugLogPath,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID })
      const shellError = await runToolBefore(mockCtx, sessionID, "shell", {
        command: "echo denied",
      })

      // The host does not fire execute.after for a call denied in execute.before.

      const events = readDebugLogEvents(debugLogPath)
      const denyLines = events.filter((entry) => entry.event === "tool_denied")
      const errorLines = events.filter((entry) => entry.event === "tool_error")

      // Assert
      expect(shellError).toBeInstanceOf(HookDenyError)
      expect((shellError as Error).message).toContain(expectedBootstrapMarker)
      expect(denyLines.length).toBe(expectedDenyCount)
      expect(denyLines[0].sessionID).toBe(sessionID)
      expect(denyLines[0].tool).toBe("shell")
      expect(errorLines.length).toBe(expectedErrorCount)
    } finally {
      mockCtx.closeEvents()
      if (prevDebugEnv === undefined) {
        delete process.env.STS_OPENCODE_DEBUG
      } else {
        process.env.STS_OPENCODE_DEBUG = prevDebugEnv
      }
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ExecuteAfter_MalformedErroredArgs_DoNotThrowOrLogPayloadText", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-malformed-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const debugLogPath = path.join(stateDir, ".opencode-debug.jsonl")
    const prevDebugEnv = process.env.STS_OPENCODE_DEBUG
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })
      process.env.STS_OPENCODE_DEBUG = "1"

      const expectedNull = null
      const forbiddenMarker = "MARKER_MALFORMED"

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        debugLogPath,
      })

      // Act
      await setup(mockCtx.ctx)
      const missingIdsError = await mockCtx
        .triggerToolHook("execute.after", {
          status: "error",
          input: { command: forbiddenMarker },
          error: { message: forbiddenMarker },
        })
        .then(
          () => null,
          (err) => err,
        )
      const nonStringToolError = await mockCtx
        .triggerToolHook("execute.after", {
          sessionID: "ses-malformed-1",
          tool: 42,
          status: "error",
          input: { command: forbiddenMarker },
          error: { message: forbiddenMarker },
        })
        .then(
          () => null,
          (err) => err,
        )

      const rawLog = readDebugLogRaw(debugLogPath)
      const events = readDebugLogEvents(debugLogPath)
      const errorLines = events.filter((entry) => entry.event === "tool_error")

      // Assert
      expect(missingIdsError).toBe(expectedNull)
      expect(nonStringToolError).toBe(expectedNull)
      expect(rawLog.includes(forbiddenMarker)).toBe(false)
      expect(errorLines.length).toBe(0)
    } finally {
      mockCtx.closeEvents()
      if (prevDebugEnv === undefined) {
        delete process.env.STS_OPENCODE_DEBUG
      } else {
        process.env.STS_OPENCODE_DEBUG = prevDebugEnv
      }
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ExecuteAfter_CompletedSkillCall_StillWritesToolAfterSkillLine", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-skilllog-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const debugLogPath = path.join(stateDir, ".opencode-debug.jsonl")
    const sessionID = "ses-skilllog-1"
    const prevDebugEnv = process.env.STS_OPENCODE_DEBUG
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })
      process.env.STS_OPENCODE_DEBUG = "1"

      const expectedCount = 1
      const expectedErrorCount = 0
      const expectedEvent = "tool_after_skill"

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
        debugLogPath,
      })

      // Act
      await setup(mockCtx.ctx)
      await completeSkillTool(mockCtx, sessionID, "honesty")

      const events = readDebugLogEvents(debugLogPath)
      const skillLines = events.filter((entry) => entry.event === expectedEvent)
      const errorLines = events.filter((entry) => entry.event === "tool_error")

      // Assert
      expect(skillLines.length).toBe(expectedCount)
      expect(skillLines[0].sessionID).toBe(sessionID)
      expect(errorLines.length).toBe(expectedErrorCount)
    } finally {
      mockCtx.closeEvents()
      if (prevDebugEnv === undefined) {
        delete process.env.STS_OPENCODE_DEBUG
      } else {
        process.env.STS_OPENCODE_DEBUG = prevDebugEnv
      }
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ExecuteAfter_ErroredCallDebugLogOff_DoesNotThrowAndWritesNoFile", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-logoff-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const defaultLogPath = path.join(stateDir, ".opencode-plugin-debug.jsonl")
    const prevDebugEnv = process.env.STS_OPENCODE_DEBUG
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })
      delete process.env.STS_OPENCODE_DEBUG

      const expectedNull = null
      const expectedFileExists = false

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      const erroredError = await mockCtx
        .triggerToolHook("execute.after", {
          sessionID: "ses-logoff-1",
          tool: "shell",
          status: "error",
          input: { command: "made-up-off" },
          error: { message: "made-up off failure" },
        })
        .then(
          () => null,
          (err) => err,
        )

      // Assert
      expect(erroredError).toBe(expectedNull)
      expect(fs.existsSync(defaultLogPath)).toBe(expectedFileExists)
    } finally {
      mockCtx.closeEvents()
      if (prevDebugEnv === undefined) {
        delete process.env.STS_OPENCODE_DEBUG
      } else {
        process.env.STS_OPENCODE_DEBUG = prevDebugEnv
      }
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("CompactionReload_MainSessionActions_HoldsUntilRequiredReloadSkillsComplete", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-reload-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const sessionID = "ses-reload-1"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    async function runBefore(tool: string, input: Record<string, unknown>): Promise<unknown> {
      return mockCtx
        .triggerToolHook("execute.before", { sessionID, tool, input })
        .then(
          () => null,
          (err) => err,
        )
    }

    async function completeSkill(id: string): Promise<void> {
      await mockCtx.triggerToolHook("execute.after", {
        sessionID,
        tool: "skill",
        input: { id },
        status: "completed",
      })
    }

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedNull = null
      const expectedReloadMarker = "reload-gate"
      const expectedSubagentSkillA = "subagent-driven-development"
      const expectedSubagentSkillB = "using-git-worktrees"
      const expectedCommitSkillA = "versioning"
      const expectedCommitSkillB = "verification-before-completion"
      const expectedSkillEditSkill = "writing-skills"

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID })
      await completeSkill("session-bootstrap")
      await completeSkill("honesty")
      await completeSkill("communication")

      await mockCtx.pushEventAndFlush({
        type: "session.compacted",
        properties: { sessionID },
      })

      await completeSkill("session-bootstrap")
      await completeSkill("honesty")
      await completeSkill("communication")

      const subagentErrInitial = await runBefore("subagent", { prompt: "Run worker" })
      await completeSkill("subagent-driven-development")
      const subagentErrAfterFirst = await runBefore("subagent", { prompt: "Run worker" })
      await completeSkill("using-git-worktrees")
      const subagentErrAfterBoth = await runBefore("subagent", { prompt: "Run worker" })

      const commitErrInitial = await runBefore("shell", { command: 'git commit -m "x"' })
      await completeSkill("versioning")
      const commitErrAfterFirst = await runBefore("shell", { command: 'git commit -m "x"' })
      await completeSkill("verification-before-completion")
      const commitErrAfterBoth = await runBefore("shell", { command: 'git commit -m "x"' })

      const skillEditErrInitial = await runBefore("edit", {
        path: "skills/foo/SKILL.md",
        oldString: "a",
        newString: "b",
      })
      await completeSkill("writing-skills")
      const skillEditErrAfterLoad = await runBefore("edit", {
        path: "skills/foo/SKILL.md",
        oldString: "a",
        newString: "b",
      })

      // Assert
      expect(subagentErrInitial).toBeInstanceOf(HookDenyError)
      expect((subagentErrInitial as Error).message).toContain(expectedReloadMarker)
      expect((subagentErrInitial as Error).message).toContain(expectedSubagentSkillA)
      expect((subagentErrInitial as Error).message).toContain(expectedSubagentSkillB)
      expect(subagentErrAfterFirst).toBeInstanceOf(HookDenyError)
      expect((subagentErrAfterFirst as Error).message).toContain(expectedSubagentSkillB)
      expect(subagentErrAfterBoth).toBe(expectedNull)

      expect(commitErrInitial).toBeInstanceOf(HookDenyError)
      expect((commitErrInitial as Error).message).toContain(expectedCommitSkillA)
      expect((commitErrInitial as Error).message).toContain(expectedCommitSkillB)
      expect(commitErrAfterFirst).toBeInstanceOf(HookDenyError)
      expect((commitErrAfterFirst as Error).message).toContain(expectedCommitSkillB)
      expect(commitErrAfterBoth).toBe(expectedNull)

      expect(skillEditErrInitial).toBeInstanceOf(HookDenyError)
      expect((skillEditErrInitial as Error).message).toContain(expectedSkillEditSkill)
      expect(skillEditErrAfterLoad).toBe(expectedNull)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("CompactionReloadHold_NothingReloaded_DeniesSubagentWithThreeNameMessageAndLogs", async () => {
    // Arrange
    const fx = await startReloadHoldFixture("sts-oc-rhold-a-", "ses-rhold-a")

    try {
      const expectedMissing = RELOAD_HOLD_SKILLS
      const expectedDenyLineCount = 1
      const expectedTool = "subagent"

      // Act
      await emitCompactionEnded(fx)
      const subagentErr = await runHeldBefore(fx, {
        tool: "subagent",
        input: { prompt: "Run worker" },
      })
      const denials = reloadGateDenials(fx)

      // Assert
      expectReloadGateDenial(subagentErr, expectedMissing)
      expect(denials.length).toBe(expectedDenyLineCount)
      expect(denials[0].sessionID).toBe(fx.sessionID)
      expect(denials[0].tool).toBe(expectedTool)
    } finally {
      disposeReloadHoldFixture(fx)
    }
  })

  test("CompactionReloadHold_OnlyBootstrapReloaded_DeniesEveryHeldToolNamingRemainingSkills", async () => {
    // Arrange
    const fx = await startReloadHoldFixture("sts-oc-rhold-b-", "ses-rhold-b")

    try {
      const expectedMissing = ["honesty", "communication"]
      const expectedDeniedTools = [
        "subagent",
        "execute",
        "edit",
        "write",
        "patch",
        "shell",
        "shell",
        "shell",
      ]
      const readmePatch = [
        "*** Begin Patch",
        "*** Update File: README.md",
        "@@",
        " keep line",
        "-old line",
        "+new line",
        "*** End Patch",
      ].join("\n")

      // Act
      await emitCompactionEnded(fx)
      await reloadSkills(fx, ["session-bootstrap"])
      const subagentErr = await runHeldBefore(fx, {
        tool: "subagent",
        input: { prompt: "Run worker" },
      })
      const executeErr = await runHeldExecute(fx)
      const editErr = await runHeldBefore(fx, {
        tool: "edit",
        input: { path: "skills/demo/SKILL.md", oldString: "a", newString: "b" },
      })
      const writeErr = await runHeldBefore(fx, {
        tool: "write",
        input: { path: "notes.md", content: "wip" },
      })
      const patchErr = await runHeldBefore(fx, {
        tool: "patch",
        input: { patchText: readmePatch },
      })
      const shellCommitErr = await runHeldBefore(fx, {
        tool: "shell",
        input: { command: "git commit -m wip" },
      })
      const shellEchoErr = await runHeldBefore(fx, {
        tool: "shell",
        input: { command: "echo hi" },
      })
      const codemodeShellErr = await runHeldBefore(fx, {
        tool: "shell",
        input: { command: "echo hi" },
        codemode: true,
      })
      const deniedTools = reloadGateDenials(fx).map((entry) => entry.tool)

      // Assert
      expectReloadGateDenial(subagentErr, expectedMissing)
      expectReloadGateDenial(executeErr, expectedMissing)
      expectReloadGateDenial(editErr, expectedMissing)
      expectReloadGateDenial(writeErr, expectedMissing)
      expectReloadGateDenial(patchErr, expectedMissing)
      expectReloadGateDenial(shellCommitErr, expectedMissing)
      expectReloadGateDenial(shellEchoErr, expectedMissing)
      expectReloadGateDenial(codemodeShellErr, expectedMissing)
      expect(deniedTools).toEqual(expectedDeniedTools)
    } finally {
      disposeReloadHoldFixture(fx)
    }
  })

  test("CompactionReloadHold_AllHeldAndSubagentSkillsReloaded_SubagentRunsWithoutNewDenial", async () => {
    // Arrange
    const fx = await startReloadHoldFixture("sts-oc-rhold-d-", "ses-rhold-d")

    try {
      const expectedNull = null
      const expectedDenyLineCount = 0

      // Act
      await emitCompactionEnded(fx)
      await reloadSkills(fx, [
        "session-bootstrap",
        "honesty",
        "communication",
        "subagent-driven-development",
        "using-git-worktrees",
      ])
      const subagentErr = await runHeldBefore(fx, {
        tool: "subagent",
        input: { prompt: "Run worker" },
      })

      // Assert
      expect(subagentErr).toBe(expectedNull)
      expect(reloadGateDenials(fx).length).toBe(expectedDenyLineCount)
    } finally {
      disposeReloadHoldFixture(fx)
    }
  })

  test("CompactionReloadHold_SecondCompactionAfterRelease_HoldsAgain", async () => {
    // Arrange
    const fx = await startReloadHoldFixture("sts-oc-rhold-e-", "ses-rhold-e", {
      compactionDedupMs: 50,
    })

    try {
      const expectedMissing = RELOAD_HOLD_SKILLS
      const expectedNull = null
      const expectedWaitMs = 80

      // Act
      await emitCompactionEnded(fx)
      const firstHeldErr = await runHeldExecute(fx)
      await reloadSkills(fx, RELOAD_HOLD_SKILLS)
      const releasedErr = await runHeldExecute(fx)

      await sleepMs(expectedWaitMs)
      await emitCompactionEnded(fx)
      const secondHeldErr = await runHeldExecute(fx)

      // Assert
      expectReloadGateDenial(firstHeldErr, expectedMissing)
      expect(releasedErr).toBe(expectedNull)
      expectReloadGateDenial(secondHeldErr, expectedMissing)
    } finally {
      disposeReloadHoldFixture(fx)
    }
  })

  test("CompactionReloadHold_SessionDeleted_ReleasesHoldWhileFlagFilesRemain", async () => {
    // Arrange
    const fx = await startReloadHoldFixture("sts-oc-rhold-f-", "ses-rhold-f")

    try {
      const expectedMissing = RELOAD_HOLD_SKILLS
      const expectedTrue = true

      // Act
      await emitCompactionEnded(fx)
      const heldBeforeDeleteErr = await runHeldExecute(fx)
      await fx.mockCtx.pushEventAndFlush({
        type: "session.deleted",
        data: { sessionID: fx.sessionID },
      })
      const flagStillExists = fs.existsSync(
        path.join(fx.stateDir, `.reload-pending-${fx.sessionID}`),
      )
      const reloadDenialsBeforeRetry = reloadGateDenials(fx).length
      const releasedAfterDeleteErr = await runHeldExecute(fx)
      const releasedAfterDeleteMessage =
        releasedAfterDeleteErr === null ? null : (releasedAfterDeleteErr as Error).message
      const reloadDenialsAfterRetry = reloadGateDenials(fx).length

      // Assert
      expectReloadGateDenial(heldBeforeDeleteErr, expectedMissing)
      expect(flagStillExists).toBe(expectedTrue)
      expect(
        releasedAfterDeleteMessage === null ||
          !releasedAfterDeleteMessage.startsWith("reload-gate:"),
      ).toBe(expectedTrue)
      expect(reloadDenialsAfterRetry).toBe(reloadDenialsBeforeRetry)
    } finally {
      disposeReloadHoldFixture(fx)
    }
  })

  test("CompactionReloadHold_NeverCompacted_ExecuteAndSubagentNotHeld", async () => {
    // Arrange
    const fx = await startReloadHoldFixture("sts-oc-rhold-g-", "ses-rhold-g")

    try {
      const expectedNull = null
      const expectedFreshSubagentDenyMessage =
        "reload-gate: 2 skills required for this action in this session are not loaded yet: subagent-driven-development, using-git-worktrees. Invoke each with the Skill tool, then retry."

      // Act
      await reloadSkills(fx, RELOAD_HOLD_SKILLS)
      const executeErr = await runHeldExecute(fx)
      const subagentBeforeErr = await runHeldBefore(fx, {
        tool: "subagent",
        input: { prompt: "Run worker" },
      })
      await reloadSkills(fx, ["subagent-driven-development", "using-git-worktrees"])
      const subagentAfterErr = await runHeldBefore(fx, {
        tool: "subagent",
        input: { prompt: "Run worker" },
      })

      // Assert
      expect(executeErr).toBe(expectedNull)
      expect(subagentBeforeErr).toBeInstanceOf(HookDenyError)
      expect((subagentBeforeErr as Error).message).toBe(expectedFreshSubagentDenyMessage)
      expect(subagentAfterErr).toBe(expectedNull)
    } finally {
      disposeReloadHoldFixture(fx)
    }
  })

  test("CompactionReloadHold_SubagentSessionCompacts_EditNotHeld", async () => {
    // Arrange
    const mainSessionID = "main-rhold-h"
    const subagentSessionID = "ses-rhold-h-sub"
    const fx = await startReloadHoldFixture("sts-oc-rhold-h-", subagentSessionID, {
      sessionGetImpl: async (sid) =>
        sid === subagentSessionID ? { id: sid, parentID: mainSessionID } : { id: sid },
    })

    try {
      const expectedNull = null

      // Act
      await emitCompactionEnded(fx)
      const subagentEditErr = await runHeldBefore(fx, {
        tool: "edit",
        input: { path: "src/app.ts", oldString: "a", newString: "b" },
      })

      // Assert
      expect(subagentEditErr).toBe(expectedNull)
    } finally {
      disposeReloadHoldFixture(fx)
    }
  })

  test("CompactionReloadHold_SkillAndReadTools_NeverHeldByNewHold", async () => {
    // Arrange
    const fx = await startReloadHoldFixture("sts-oc-rhold-i-", "ses-rhold-i")

    try {
      const expectedNull = null

      // Act
      await emitCompactionEnded(fx)
      const skillErr = await runHeldBefore(fx, {
        tool: "skill",
        input: { id: "session-bootstrap" },
      })
      await reloadSkills(fx, RELOAD_HOLD_SKILLS)
      const readErr = await runHeldBefore(fx, {
        tool: "read",
        input: { path: "README.md" },
      })

      // Assert
      expect(skillErr).toBe(expectedNull)
      expect(readErr).toBe(expectedNull)
    } finally {
      disposeReloadHoldFixture(fx)
    }
  })

  test("CompactionReloadHold_OnlyPeerFlagsRemain_ReadAndNonPeerSkillDeniedByPeerSkillGate", async () => {
    // Arrange
    const fx = await startReloadHoldFixture("sts-oc-rhold-peer-", "ses-rhold-peer")

    try {
      const expectedTrue = true
      const expectedFalse = false
      const expectedDenyLineCount = 0
      const expectedBootstrapPrefix = "bootstrap-gate:"
      const expectedReloadPrefix = "reload-gate:"
      const expectedPeerMarker = "honesty and communication"

      // Act
      await emitCompactionEnded(fx)
      await reloadSkills(fx, ["session-bootstrap"])
      const readErr = await runHeldBefore(fx, {
        tool: "read",
        input: { path: "README.md" },
      })
      const nonPeerSkillErr = await runHeldBefore(fx, {
        tool: "skill",
        input: { id: "brainstorming" },
      })

      // Assert
      expect(readErr).toBeInstanceOf(HookDenyError)
      expect((readErr as Error).message.startsWith(expectedBootstrapPrefix)).toBe(expectedTrue)
      expect((readErr as Error).message).toContain(expectedPeerMarker)
      expect((readErr as Error).message.includes(expectedReloadPrefix)).toBe(expectedFalse)

      expect(nonPeerSkillErr).toBeInstanceOf(HookDenyError)
      expect((nonPeerSkillErr as Error).message.startsWith(expectedBootstrapPrefix)).toBe(
        expectedTrue,
      )
      expect((nonPeerSkillErr as Error).message).toContain(expectedPeerMarker)
      expect((nonPeerSkillErr as Error).message.includes(expectedReloadPrefix)).toBe(
        expectedFalse,
      )

      expect(reloadGateDenials(fx).length).toBe(expectedDenyLineCount)
    } finally {
      disposeReloadHoldFixture(fx)
    }
  })

  test("ToolHooks_SubagentSession_ExemptFromBootstrapGateAndCannotClearMainFlags", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-subtool-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const mainSessionID = "ses-main-gate"
    const subagentSessionID = "ses-sub-gate"
    const mockCtx = createMockOpenCodeContext({
      workDir: projectDir,
      projectDir,
      sessionGetImpl: async (sid) =>
        sid === subagentSessionID ? { id: sid, parentID: mainSessionID } : { id: sid },
    })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedNull = null
      const expectedTrue = true
      const expectedBootstrapMarker = "session-bootstrap"

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID: mainSessionID })

      const subagentReadErr = await mockCtx
        .triggerToolHook("execute.before", {
          sessionID: subagentSessionID,
          tool: "read",
          input: { path: "README.md" },
        })
        .then(
          () => null,
          (err) => err,
        )
      const subagentEditErr = await mockCtx
        .triggerToolHook("execute.before", {
          sessionID: subagentSessionID,
          tool: "edit",
          input: { path: "src/app.ts", oldString: "a", newString: "b" },
        })
        .then(
          () => null,
          (err) => err,
        )

      await mockCtx.triggerToolHook("execute.after", {
        sessionID: subagentSessionID,
        tool: "skill",
        input: { id: "session-bootstrap" },
        status: "completed",
      })

      const mainFlagStillExists = fs.existsSync(
        path.join(stateDir, `.bootstrap-pending-${mainSessionID}`),
      )
      const mainShellErr = await mockCtx
        .triggerToolHook("execute.before", {
          sessionID: mainSessionID,
          tool: "shell",
          input: { command: "echo still-blocked" },
        })
        .then(
          () => null,
          (err) => err,
        )

      // Assert
      expect(subagentReadErr).toBe(expectedNull)
      expect(subagentEditErr).toBe(expectedNull)
      expect(mainFlagStillExists).toBe(expectedTrue)
      expect(mainShellErr).toBeInstanceOf(HookDenyError)
      expect((mainShellErr as Error).message).toContain(expectedBootstrapMarker)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ToolHooks_WorkflowModelGuard_DeniesUnpinnedWorkflowScript", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-wf-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const sessionID = "ses-wf-1"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedGuardMarker = "workflow-model-guard"
      const expectedNull = null

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID })
      await completeSkillTool(mockCtx, sessionID, "session-bootstrap")
      await completeSkillTool(mockCtx, sessionID, "honesty")
      await completeSkillTool(mockCtx, sessionID, "communication")

      const unpinnedErr = await mockCtx
        .triggerToolHook("execute.before", {
          sessionID,
          tool: "workflow",
          input: { script: 'agent(prompt: "do unpinned task")' },
        })
        .then(
          () => null,
          (err) => err,
        )

      const pinnedErr = await mockCtx
        .triggerToolHook("execute.before", {
          sessionID,
          tool: "workflow",
          input: { script: 'agent(prompt: "do pinned task", model: "flash")' },
        })
        .then(
          () => null,
          (err) => err,
        )

      // Assert
      expect(unpinnedErr).toBeInstanceOf(HookDenyError)
      expect((unpinnedErr as Error).message).toContain(expectedGuardMarker)
      expect(pinnedErr).toBe(expectedNull)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ToolHooks_CapitalizedWorkflowTool_RoutesToWorkflowModelGuard", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-wf-cap-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const sessionID = "ses-wf-cap-1"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedToolName = "Workflow"
      const expectedGuardMarker = "workflow-model-guard"
      const expectedNull = null

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID })
      await completeSkillTool(mockCtx, sessionID, "session-bootstrap")
      await completeSkillTool(mockCtx, sessionID, "honesty")
      await completeSkillTool(mockCtx, sessionID, "communication")

      const translated = translateToolCall(
        "Workflow",
        { script: 'agent(prompt: "task", model: "flash")' },
        projectDir,
      )
      const unpinnedErr = await runToolBefore(mockCtx, sessionID, "Workflow", {
        script: 'agent(prompt: "do unpinned task")',
      })
      const pinnedErr = await runToolBefore(mockCtx, sessionID, "Workflow", {
        script: 'agent(prompt: "do pinned task", model: "flash")',
      })

      // Assert
      expect(translated.tool_name).toBe(expectedToolName)
      expect(unpinnedErr).toBeInstanceOf(HookDenyError)
      expect((unpinnedErr as Error).message).toContain(expectedGuardMarker)
      expect(pinnedErr).toBe(expectedNull)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ToolHooks_ConcurrentSessions_IsolatesBootstrapGateState", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-conc-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const sessionA = "ses-conc-a"
    const sessionB = "ses-conc-b"
    const concurrentCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })
      fs.mkdirSync(stateDir, { recursive: true })

      const expectedNull = null
      const expectedFalse = false
      const expectedTrue = true

      const concurrentSetup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await concurrentSetup(concurrentCtx.ctx)
      await concurrentCtx.triggerSessionHook("prompt", { sessionID: sessionA })
      await concurrentCtx.triggerSessionHook("prompt", { sessionID: sessionB })
      await completeSkillTool(concurrentCtx, sessionA, "session-bootstrap")
      await completeSkillTool(concurrentCtx, sessionA, "honesty")
      await completeSkillTool(concurrentCtx, sessionA, "communication")

      const sessionAFlagExists = fs.existsSync(
        path.join(stateDir, `.bootstrap-pending-${sessionA}`),
      )
      const sessionBFlagExists = fs.existsSync(
        path.join(stateDir, `.bootstrap-pending-${sessionB}`),
      )
      const sessionAShellErr = await runToolBefore(concurrentCtx, sessionA, "shell", {
        command: "echo ok",
      })
      const sessionBShellErr = await runToolBefore(concurrentCtx, sessionB, "shell", {
        command: "echo blocked",
      })

      // Assert
      expect(sessionAFlagExists).toBe(expectedFalse)
      expect(sessionBFlagExists).toBe(expectedTrue)
      expect(sessionAShellErr).toBe(expectedNull)
      expect(sessionBShellErr).toBeInstanceOf(HookDenyError)
    } finally {
      concurrentCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ToolHooks_HookAndContextFailures_FailOpenWhileRethrowingDeny", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-tool-failopen-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const missingHooksDir = path.join(tmpDir, "hooks-missing")
    const badExitHooksDir = path.join(tmpDir, "hooks-bad-exit")
    const malformedHooksDir = path.join(tmpDir, "hooks-malformed")
    const slowHooksDir = path.join(tmpDir, "hooks-slow")
    const denyHooksDir = path.join(tmpDir, "hooks-deny")
    const allowHooksDir = path.join(tmpDir, "hooks-allow")

    const missingCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })
    const badExitCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })
    const malformedCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })
    const slowCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })
    const sessionGetErrAllowCtx = createMockOpenCodeContext({
      workDir: projectDir,
      projectDir,
      sessionGetImpl: async () => {
        throw new Error("unexpected session.get error")
      },
    })
    const sessionGetErrDenyCtx = createMockOpenCodeContext({
      workDir: projectDir,
      projectDir,
      sessionGetImpl: async () => {
        throw new Error("unexpected session.get error")
      },
    })

    try {
      initGitRepo(projectDir)
      fs.mkdirSync(skillsDir, { recursive: true })
      fs.mkdirSync(stateDir, { recursive: true })

      writeExecutableScript(
        path.join(badExitHooksDir, "bootstrap-gate-pre.sh"),
        '#!/usr/bin/env bash\nprintf \'{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"MUST_NOT_DENY"}}\'\nexit 1\n',
      )
      writeExecutableScript(
        path.join(malformedHooksDir, "bootstrap-gate-pre.sh"),
        "#!/usr/bin/env bash\nprintf 'not-valid-json{{{'\nexit 0\n",
      )
      writeExecutableScript(
        path.join(slowHooksDir, "bootstrap-gate-pre.sh"),
        "#!/usr/bin/env bash\nsleep 2\nexit 0\n",
      )
      writeExecutableScript(
        path.join(denyHooksDir, "bootstrap-gate-pre.sh"),
        '#!/usr/bin/env bash\nprintf \'{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"legitimate-deny"}}\'\nexit 0\n',
      )
      writeExecutableScript(
        path.join(allowHooksDir, "bootstrap-gate-pre.sh"),
        "#!/usr/bin/env bash\nexit 0\n",
      )

      const expectedNull = null
      const expectedMaxTimeoutElapsedMs = 1500
      const expectedDenyReason = "legitimate-deny"

      // Act
      await createPluginSetup({ hooksDir: missingHooksDir, skillsDir, stateDir })(
        missingCtx.ctx,
      )
      const missingErr = await runToolBefore(missingCtx, "ses-missing", "shell", {
        command: "echo ok",
      })

      await createPluginSetup({ hooksDir: badExitHooksDir, skillsDir, stateDir })(
        badExitCtx.ctx,
      )
      const badExitErr = await runToolBefore(badExitCtx, "ses-bad-exit", "shell", {
        command: "echo ok",
      })

      await createPluginSetup({ hooksDir: malformedHooksDir, skillsDir, stateDir })(
        malformedCtx.ctx,
      )
      const malformedErr = await runToolBefore(malformedCtx, "ses-malformed", "shell", {
        command: "echo ok",
      })

      await createPluginSetup({
        hooksDir: slowHooksDir,
        skillsDir,
        stateDir,
        hookTimeoutMs: 50,
      })(slowCtx.ctx)
      const timeoutStartMs = Date.now()
      const slowErr = await runToolBefore(slowCtx, "ses-slow", "shell", {
        command: "echo ok",
      })
      const timeoutElapsedMs = Date.now() - timeoutStartMs

      await createPluginSetup({ hooksDir: allowHooksDir, skillsDir, stateDir })(
        sessionGetErrAllowCtx.ctx,
      )
      const sessionGetAllowErr = await runToolBefore(
        sessionGetErrAllowCtx,
        "ses-get-allow",
        "shell",
        { command: "echo ok" },
      )

      await createPluginSetup({ hooksDir: denyHooksDir, skillsDir, stateDir })(
        sessionGetErrDenyCtx.ctx,
      )
      const sessionGetDenyErr = await runToolBefore(
        sessionGetErrDenyCtx,
        "ses-get-deny",
        "shell",
        { command: "echo blocked" },
      )

      // Assert
      expect(missingErr).toBe(expectedNull)
      expect(badExitErr).toBe(expectedNull)
      expect(malformedErr).toBe(expectedNull)
      expect(slowErr).toBe(expectedNull)
      expect(timeoutElapsedMs).toBeLessThan(expectedMaxTimeoutElapsedMs)
      expect(sessionGetAllowErr).toBe(expectedNull)
      expect(sessionGetDenyErr).toBeInstanceOf(HookDenyError)
      expect((sessionGetDenyErr as Error).message).toContain(expectedDenyReason)
    } finally {
      missingCtx.closeEvents()
      badExitCtx.closeEvents()
      malformedCtx.closeEvents()
      slowCtx.closeEvents()
      sessionGetErrAllowCtx.closeEvents()
      sessionGetErrDenyCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ParsePatchOperations_AllLarkPatchForms_ExtractsTouchedFilesAndSimulatesContent", () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-parse-patch-")
    const workDir = path.join(tmpDir, "repo")
    const matchingRelPath = "docs/matching.md"
    const mismatchRelPath = "docs/mismatch.md"
    const moveSourceRelPath = "source.md"
    const diskMatchingText = "keep1\nold2\nkeep3\n"
    const diskMismatchText = "disk1\ndisk2\ndisk3\ndisk4\ndisk5\ndisk6\n"
    const diskMoveSourceText = "s1\ns2\n"

    try {
      fs.mkdirSync(path.join(workDir, "docs"), { recursive: true })
      fs.writeFileSync(path.join(workDir, matchingRelPath), diskMatchingText)
      fs.writeFileSync(path.join(workDir, mismatchRelPath), diskMismatchText)
      fs.writeFileSync(path.join(workDir, moveSourceRelPath), diskMoveSourceText)

      const patchText = [
        "*** Begin Patch",
        "*** Add File: sub/added.txt",
        "+alpha",
        "+beta",
        "*** End of File",
        `*** Update File: ${matchingRelPath}`,
        "@@ -1,3 +1,3 @@",
        " keep1",
        "-old2",
        "+new2",
        " keep3",
        "*** End of File",
        `*** Update File: ${mismatchRelPath}`,
        "@@ -1,2 +1,3 @@",
        " missing context",
        "-missing1",
        "-missing2",
        "+added1",
        "+added2",
        "+added3",
        "*** Delete File: old/deleted.txt",
        `*** Update File: ${moveSourceRelPath}`,
        "*** Move to: dest/moved.py",
        "@@",
        " s1",
        "-s2",
        "+s2_moved",
        "*** End of File",
        "*** End Patch",
      ].join("\n")

      const expectedAddPath = path.resolve(workDir, "sub/added.txt")
      const expectedMatchingPath = path.resolve(workDir, matchingRelPath)
      const expectedMismatchPath = path.resolve(workDir, mismatchRelPath)
      const expectedDeletePath = path.resolve(workDir, "old/deleted.txt")
      const expectedMovePath = path.resolve(workDir, "dest/moved.py")
      const expectedAddLines = ["alpha", "beta"]
      const expectedMatchingLines = ["keep1", "new2", "keep3"]
      const expectedMoveLines = ["s1", "s2_moved"]
      const expectedMinMismatchDiff = 5
      const expectedMinOpCount = 4
      const expectedTrue = true
      const expectedFalse = false

      // Act
      const ops = parsePatchOperations(patchText, workDir)

      // Assert
      const addOp = ops.find((op) => op.kind === "add")
      const matchingOp = ops.find(
        (op) => op.kind === "update" && op.filePath === expectedMatchingPath,
      )
      const mismatchOp = ops.find(
        (op) => op.kind === "update" && op.filePath === expectedMismatchPath,
      )
      const deleteOp = ops.find(
        (op) => op.kind === "delete" && op.filePath === expectedDeletePath,
      )
      const moveOp = ops.find((op) => op.kind === "move")

      expect(ops.length).toBeGreaterThanOrEqual(expectedMinOpCount)
      expect(ops.every((op) => path.isAbsolute(op.filePath))).toBe(expectedTrue)
      expect(
        ops.some(
          (op) => op.filePath.includes("@@") || op.filePath.includes("End of File"),
        ),
      ).toBe(expectedFalse)
      expect(
        ops.some(
          (op) => op.content.includes("@@") || op.content.includes("*** End of File"),
        ),
      ).toBe(expectedFalse)

      expect(addOp).toBeDefined()
      expect(addOp?.filePath).toBe(expectedAddPath)
      expect(addOp?.content.replace(/\n$/, "").split("\n")).toEqual(expectedAddLines)

      expect(matchingOp).toBeDefined()
      expect(matchingOp?.content.replace(/\n$/, "").split("\n")).toEqual(
        expectedMatchingLines,
      )

      expect(mismatchOp).toBeDefined()
      const diskMismatchLines = diskMismatchText.replace(/\n$/, "").split("\n")
      const simMismatchLines = (mismatchOp?.content ?? "").replace(/\n$/, "").split("\n")
      expect(computeLineDiffCount(diskMismatchLines, simMismatchLines)).toBeGreaterThanOrEqual(
        expectedMinMismatchDiff,
      )

      expect(deleteOp).toBeDefined()

      expect(moveOp).toBeDefined()
      expect(moveOp?.filePath).toBe(expectedMovePath)
      expect(moveOp?.content.replace(/\n$/, "").split("\n")).toEqual(expectedMoveLines)
    } finally {
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ParsePatchOperations_EmptyAndNonLarkText_ReturnsEmptyList", () => {
    // Arrange
    const workDir = "/tmp/sts-oc-empty-patch"
    const emptyPatchText = ""
    const nonLarkDiffText = "diff --git a/foo.md b/foo.md\n@@ -1 +1 @@\n-old\n+new\n"
    const expectedEmptyOps: ReturnType<typeof parsePatchOperations> = []

    // Act
    const emptyOps = parsePatchOperations(emptyPatchText, workDir)
    const nonLarkOps = parsePatchOperations(nonLarkDiffText, workDir)

    // Assert
    expect(emptyOps).toEqual(expectedEmptyOps)
    expect(nonLarkOps).toEqual(expectedEmptyOps)
  })

  test("InlineEditGuard_EditAndWrite_BlocksTrackedCodeAndAllowsSmallProseAndEmptyPath", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-ieg-ew-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const sessionID = "ses-ieg-ew-1"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initTrackedGitRepo(projectDir, {
        "app.py": "print('hello')\n",
        "notes.md": "line 1\nline 2\n",
      })
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedImplementerMarker = "implementer"
      const expectedNull = null
      const expectedTrue = true

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID })
      await completeSkillTool(mockCtx, sessionID, "session-bootstrap")
      await completeSkillTool(mockCtx, sessionID, "honesty")
      await completeSkillTool(mockCtx, sessionID, "communication")

      const cwdDiffers = fs.realpathSync(process.cwd()) !== projectDir
      const editCodeErr = await runToolBefore(mockCtx, sessionID, "edit", {
        path: "app.py",
        oldString: "print('hello')",
        newString: "print('updated')",
      })
      const writeCodeErr = await runToolBefore(mockCtx, sessionID, "write", {
        path: "app.py",
        content: "print('rewritten')\n",
      })
      const editProseErr = await runToolBefore(mockCtx, sessionID, "edit", {
        path: "notes.md",
        oldString: "line 1",
        newString: "line 1 updated",
      })
      const editEmptyPathErr = await runToolBefore(mockCtx, sessionID, "edit", {
        path: "",
        oldString: "a",
        newString: "b",
      })
      const writeEmptyPathErr = await runToolBefore(mockCtx, sessionID, "write", {
        path: "",
        content: "hello",
      })

      // Assert
      expect(cwdDiffers).toBe(expectedTrue)
      expect(editCodeErr).toBeInstanceOf(HookDenyError)
      expect((editCodeErr as Error).message).toContain(expectedImplementerMarker)
      expect(writeCodeErr).toBeInstanceOf(HookDenyError)
      expect(editProseErr).toBe(expectedNull)
      expect(editEmptyPathErr).toBe(expectedNull)
      expect(writeEmptyPathErr).toBe(expectedNull)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("InlineEditGuard_PatchTool_BlocksCodeAddUpdateDeleteMoveAndOverCapProse", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-ieg-patch-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const sessionID = "ses-ieg-patch-1"
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    const notesLines = Array.from({ length: 20 }, (_, i) => `line ${i + 1}`)

    try {
      initTrackedGitRepo(projectDir, {
        "app.py": "def main():\n    return 1\n",
        "notes.md": `${notesLines.join("\n")}\n`,
      })
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedImplementerMarker = "implementer"
      const expectedCapMarker = "cap"
      const expectedNull = null

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      const updateCodePatch = [
        "*** Begin Patch",
        "*** Update File: app.py",
        "@@",
        " def main():",
        "-    return 1",
        "+    return 2",
        "*** End Patch",
      ].join("\n")

      const addCodePatch = [
        "*** Begin Patch",
        "*** Add File: new_code.py",
        "+def helper():",
        "+    return 42",
        "*** End Patch",
      ].join("\n")

      const deleteCodePatch = [
        "*** Begin Patch",
        "*** Delete File: app.py",
        "*** End Patch",
      ].join("\n")

      const moveToCodePatch = [
        "*** Begin Patch",
        "*** Update File: notes.md",
        "*** Move to: moved.py",
        "@@",
        " line 1",
        "-line 2",
        "+line 2 moved",
        "*** End Patch",
      ].join("\n")

      const multiHunkOverCapPatch = [
        "*** Begin Patch",
        "*** Update File: notes.md",
        "@@",
        " line 1",
        "-line 2",
        "-line 3",
        "-line 4",
        "+changed 2",
        "+changed 3",
        "+changed 4",
        " line 5",
        "@@",
        " line 12",
        "-line 13",
        "-line 14",
        "-line 15",
        "+changed 13",
        "+changed 14",
        "+changed 15",
        " line 16",
        "*** End Patch",
      ].join("\n")

      const unmatchedOverCapPatch = [
        "*** Begin Patch",
        "*** Update File: notes.md",
        "@@",
        " nonexistent context line",
        "-missing old 1",
        "-missing old 2",
        "-missing old 3",
        "-missing old 4",
        "-missing old 5",
        "-missing old 6",
        "+new sim 1",
        "+new sim 2",
        "+new sim 3",
        "+new sim 4",
        "+new sim 5",
        "+new sim 6",
        "*** End Patch",
      ].join("\n")

      const smallProsePatch = [
        "*** Begin Patch",
        "*** Update File: notes.md",
        "@@",
        " line 1",
        "-line 2",
        "+line 2 small",
        " line 3",
        "*** End Patch",
      ].join("\n")

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID })
      await completeSkillTool(mockCtx, sessionID, "session-bootstrap")
      await completeSkillTool(mockCtx, sessionID, "honesty")
      await completeSkillTool(mockCtx, sessionID, "communication")

      const updateCodeErr = await runToolBefore(mockCtx, sessionID, "patch", updateCodePatch)
      const addCodeErr = await runToolBefore(mockCtx, sessionID, "patch", {
        patchText: addCodePatch,
      })
      const deleteCodeErr = await runToolBefore(mockCtx, sessionID, "patch", {
        patch: deleteCodePatch,
      })
      const moveToCodeErr = await runToolBefore(mockCtx, sessionID, "patch", {
        content: moveToCodePatch,
      })
      const multiHunkOverCapErr = await runToolBefore(mockCtx, sessionID, "patch", {
        input: multiHunkOverCapPatch,
      })
      const unmatchedOverCapErr = await runToolBefore(mockCtx, sessionID, "patch", {
        patchText: unmatchedOverCapPatch,
      })
      const smallProseErr = await runToolBefore(mockCtx, sessionID, "patch", {
        patchText: smallProsePatch,
      })

      // Assert
      expect(updateCodeErr).toBeInstanceOf(HookDenyError)
      expect((updateCodeErr as Error).message).toContain(expectedImplementerMarker)
      expect(addCodeErr).toBeInstanceOf(HookDenyError)
      expect((addCodeErr as Error).message).toContain(expectedImplementerMarker)
      expect(deleteCodeErr).toBeInstanceOf(HookDenyError)
      expect((deleteCodeErr as Error).message).toContain(expectedImplementerMarker)
      expect(moveToCodeErr).toBeInstanceOf(HookDenyError)
      expect((moveToCodeErr as Error).message).toContain(expectedImplementerMarker)
      expect(multiHunkOverCapErr).toBeInstanceOf(HookDenyError)
      expect((multiHunkOverCapErr as Error).message).toContain(expectedCapMarker)
      expect(unmatchedOverCapErr).toBeInstanceOf(HookDenyError)
      expect((unmatchedOverCapErr as Error).message).toContain(expectedCapMarker)
      expect(smallProseErr).toBe(expectedNull)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("PatchTool_MultiFilePatch_EnforcesReloadHoldOnEveryPathAndChecksNonProseBeforeProse", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-patch-multi-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const sessionID = "ses-patch-multi-1"
    const ledgerPath = path.join(stateDir, `.inline-edit-ledger-${sessionID}.jsonl`)
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    try {
      initTrackedGitRepo(projectDir, {
        "app.py": "def main():\n    return 1\n",
        "notes.md": "line 1\nline 2\nline 3\n",
        "skills/foo/SKILL.md": "# Foo\nold skill line\n",
      })
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedWritingSkillsMarker = "writing-skills"
      const expectedImplementerMarker = "implementer"
      const expectedFalse = false

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      const reloadCheckPatch = [
        "*** Begin Patch",
        "*** Update File: notes.md",
        "@@",
        " line 1",
        "-line 2",
        "+line 2 updated",
        " line 3",
        "*** Update File: skills/foo/SKILL.md",
        "@@",
        " # Foo",
        "-old skill line",
        "+new skill line",
        "*** End Patch",
      ].join("\n")

      const mixedOrderPatch = [
        "*** Begin Patch",
        "*** Delete File: notes.md",
        "*** Update File: app.py",
        "@@",
        " def main():",
        "-    return 1",
        "+    return 2",
        "*** End Patch",
      ].join("\n")

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID })
      await completeSkillTool(mockCtx, sessionID, "session-bootstrap")
      await completeSkillTool(mockCtx, sessionID, "honesty")
      await completeSkillTool(mockCtx, sessionID, "communication")

      await mockCtx.pushEventAndFlush({
        type: "session.compacted",
        properties: { sessionID },
      })
      await completeSkillTool(mockCtx, sessionID, "session-bootstrap")
      await completeSkillTool(mockCtx, sessionID, "honesty")
      await completeSkillTool(mockCtx, sessionID, "communication")

      const reloadHoldErr = await runToolBefore(mockCtx, sessionID, "patch", {
        patchText: reloadCheckPatch,
      })

      await completeSkillTool(mockCtx, sessionID, "subagent-driven-development")
      await completeSkillTool(mockCtx, sessionID, "using-git-worktrees")
      await completeSkillTool(mockCtx, sessionID, "versioning")
      await completeSkillTool(mockCtx, sessionID, "verification-before-completion")
      await completeSkillTool(mockCtx, sessionID, "writing-skills")

      const mixedOrderErr = await runToolBefore(mockCtx, sessionID, "patch", {
        patchText: mixedOrderPatch,
      })
      const ledgerExistsAfterMixedPatch = fs.existsSync(ledgerPath)

      // Assert
      expect(reloadHoldErr).toBeInstanceOf(HookDenyError)
      expect((reloadHoldErr as Error).message).toContain(expectedWritingSkillsMarker)
      expect(mixedOrderErr).toBeInstanceOf(HookDenyError)
      expect((mixedOrderErr as Error).message).toContain(expectedImplementerMarker)
      expect(ledgerExistsAfterMixedPatch).toBe(expectedFalse)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("PatchTool_ProseOnlyMultiFileOverCap_RollsBackLedgerAtomically", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-patch-rollback-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const sessionID = "ses-patch-rollback-1"
    const ledgerPath = path.join(stateDir, `.inline-edit-ledger-${sessionID}.jsonl`)
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    const bLines = Array.from({ length: 15 }, (_, i) => `b line ${i + 1}`)

    try {
      initTrackedGitRepo(projectDir, {
        "a.md": "a1\na2\na3\n",
        "b.md": `${bLines.join("\n")}\n`,
      })
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedCapMarker = "cap"
      const expectedFalse = false

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      const proseOverCapPatch = [
        "*** Begin Patch",
        "*** Update File: a.md",
        "@@",
        " a1",
        "-a2",
        "+a2 small",
        " a3",
        "*** Update File: b.md",
        "@@",
        " b line 1",
        "-b line 2",
        "-b line 3",
        "-b line 4",
        "-b line 5",
        "-b line 6",
        "-b line 7",
        "+changed 2",
        "+changed 3",
        "+changed 4",
        "+changed 5",
        "+changed 6",
        "+changed 7",
        " b line 8",
        "*** End Patch",
      ].join("\n")

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID })
      await completeSkillTool(mockCtx, sessionID, "session-bootstrap")
      await completeSkillTool(mockCtx, sessionID, "honesty")
      await completeSkillTool(mockCtx, sessionID, "communication")

      const patchErr = await runToolBefore(mockCtx, sessionID, "patch", {
        patchText: proseOverCapPatch,
      })
      const ledgerExistsAfterReject = fs.existsSync(ledgerPath)

      // Assert
      expect(patchErr).toBeInstanceOf(HookDenyError)
      expect((patchErr as Error).message).toContain(expectedCapMarker)
      expect(ledgerExistsAfterReject).toBe(expectedFalse)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("PatchTool_ProseOnlyMultiFileWithExistingLedger_RestoresPriorBytes", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-patch-restore-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const sessionID = "ses-patch-restore-1"
    const ledgerPath = path.join(stateDir, `.inline-edit-ledger-${sessionID}.jsonl`)
    const mockCtx = createMockOpenCodeContext({ workDir: projectDir, projectDir })

    const bLines = Array.from({ length: 15 }, (_, i) => `b line ${i + 1}`)

    try {
      initTrackedGitRepo(projectDir, {
        "seed.md": "seed 1\nseed 2\n",
        "a.md": "a1\na2\na3\n",
        "b.md": `${bLines.join("\n")}\n`,
      })
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedCapMarker = "cap"
      const expectedFalse = false
      const expectedMinSeedBytes = 1

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      const proseOverCapPatch = [
        "*** Begin Patch",
        "*** Update File: a.md",
        "@@",
        " a1",
        "-a2",
        "+a2 small",
        " a3",
        "*** Update File: b.md",
        "@@",
        " b line 1",
        "-b line 2",
        "-b line 3",
        "-b line 4",
        "-b line 5",
        "-b line 6",
        "-b line 7",
        "+changed 2",
        "+changed 3",
        "+changed 4",
        "+changed 5",
        "+changed 6",
        "+changed 7",
        " b line 8",
        "*** End Patch",
      ].join("\n")

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID })
      await completeSkillTool(mockCtx, sessionID, "session-bootstrap")
      await completeSkillTool(mockCtx, sessionID, "honesty")
      await completeSkillTool(mockCtx, sessionID, "communication")
      await runToolBefore(mockCtx, sessionID, "edit", {
        path: "seed.md",
        oldString: "seed 1",
        newString: "seed 1 edited",
      })
      const ledgerBeforePatch = fs.readFileSync(ledgerPath, "utf8")

      const patchErr = await runToolBefore(mockCtx, sessionID, "patch", {
        patchText: proseOverCapPatch,
      })
      const ledgerAfterPatch = fs.readFileSync(ledgerPath, "utf8")

      // Assert
      expect(ledgerBeforePatch.length).toBeGreaterThanOrEqual(expectedMinSeedBytes)
      expect(patchErr).toBeInstanceOf(HookDenyError)
      expect((patchErr as Error).message).toContain(expectedCapMarker)
      expect(ledgerAfterPatch).toBe(ledgerBeforePatch)
      expect(ledgerAfterPatch.includes("a.md")).toBe(expectedFalse)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })

  test("ShellWriteGuard_MainSubagentAndEmptySession_BlocksTrackedFileOverwriteUnderMismatchedCwd", async () => {
    // Arrange
    const tmpDir = createTempDir("sts-oc-swg-")
    const projectDir = path.join(tmpDir, "repo")
    const stateDir = path.join(tmpDir, "state")
    const skillsDir = path.join(tmpDir, "skills")
    const mainSessionID = "ses-swg-main"
    const subagentSessionID = "ses-swg-sub"
    const emptySessionID = ""
    const mockCtx = createMockOpenCodeContext({
      workDir: projectDir,
      projectDir,
      sessionGetImpl: async (sid) =>
        sid === subagentSessionID ? { id: sid, parentID: mainSessionID } : { id: sid },
    })

    try {
      initTrackedGitRepo(projectDir, {
        "app.py": "print('tracked')\n",
      })
      fs.mkdirSync(skillsDir, { recursive: true })

      const expectedGuardMarker = "shell-write-guard"
      const expectedNull = null
      const expectedTrue = true

      const setup = createPluginSetup({
        hooksDir: REAL_HOOKS_DIR,
        skillsDir,
        stateDir,
      })

      // Act
      await setup(mockCtx.ctx)
      await mockCtx.triggerSessionHook("prompt", { sessionID: mainSessionID })
      await completeSkillTool(mockCtx, mainSessionID, "session-bootstrap")
      await completeSkillTool(mockCtx, mainSessionID, "honesty")
      await completeSkillTool(mockCtx, mainSessionID, "communication")

      const cwdDiffers = fs.realpathSync(process.cwd()) !== projectDir
      const mainWriteErr = await runToolBefore(mockCtx, mainSessionID, "shell", {
        command: "echo bad > app.py",
      })
      const subagentWriteErr = await runToolBefore(mockCtx, subagentSessionID, "shell", {
        command: "echo bad > app.py",
      })
      const emptySessionWriteErr = await runToolBefore(mockCtx, emptySessionID, "shell", {
        command: "echo bad > app.py",
      })
      const safeEchoErr = await runToolBefore(mockCtx, mainSessionID, "shell", {
        command: "echo ok",
      })

      // Assert
      expect(cwdDiffers).toBe(expectedTrue)
      expect(mainWriteErr).toBeInstanceOf(HookDenyError)
      expect((mainWriteErr as Error).message).toContain(expectedGuardMarker)
      expect(subagentWriteErr).toBeInstanceOf(HookDenyError)
      expect((subagentWriteErr as Error).message).toContain(expectedGuardMarker)
      expect(emptySessionWriteErr).toBeInstanceOf(HookDenyError)
      expect((emptySessionWriteErr as Error).message).toContain(expectedGuardMarker)
      expect(safeEchoErr).toBe(expectedNull)
    } finally {
      mockCtx.closeEvents()
      fs.rmSync(tmpDir, { recursive: true, force: true })
    }
  })
})
