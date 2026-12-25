/**
 * story-to-ship -- OpenCode v2 plugin
 *
 * Bridges OpenCode v2 plugin lifecycle hooks and event streams to the
 * story-to-ship shell hooks and skill catalog. Zero external dependencies.
 */

import { execFileSync, spawn } from "node:child_process"
import fs from "node:fs"
import os from "node:os"
import path from "node:path"
import { fileURLToPath } from "node:url"

export interface DiscoveredSkill {
  id: string
  name: string
  description: string
  path: string
  content: string
}

export type HookRunner = (
  scriptName: string,
  payload: unknown,
  env: Record<string, string>,
  cwd: string,
) => Promise<string | null>

export interface PluginOptions {
  hooksDir?: string
  skillsDir?: string
  stateDir?: string
  runHook?: HookRunner
  hookTimeoutMs?: number
  compactionDedupMs?: number
  debugLogPath?: string
}

export interface OpenCodeLocation {
  directory?: string
  workspaceID?: string
  project?: {
    id?: string
    directory?: string
    canonical?: string
    [key: string]: unknown
  }
  [key: string]: unknown
}

export interface OpenCodePluginContext {
  location?: string | OpenCodeLocation
  skill?: {
    transform?: (...args: any[]) => any
    [key: string]: unknown
  }
  session?: {
    hook?: (...args: any[]) => any
    get?: (...args: any[]) => any
    instructions?: {
      entry?: {
        put?: (...args: any[]) => any
        list?: (...args: any[]) => any
        remove?: (...args: any[]) => any
        [key: string]: unknown
      }
      [key: string]: unknown
    }
    [key: string]: unknown
  }
  tool?: {
    hook?: (...args: any[]) => any
    [key: string]: unknown
  }
  event?: {
    subscribe?: (...args: any[]) => any
    [key: string]: unknown
  }
  [key: string]: unknown
}

export interface TranslatedToolCall {
  tool_name: string
  tool_input: Record<string, unknown>
}

export interface PatchOperation {
  kind: "add" | "update" | "delete" | "move"
  filePath: string
  content: string
}

/**
 * Error thrown when a tool pre-hook denies a tool execution.
 */
export class HookDenyError extends Error {
  constructor(message?: string) {
    super(message)
    this.name = "HookDenyError"
  }
}

const PLUGIN_DIR = path.dirname(fileURLToPath(import.meta.url))
const REPO_ROOT = path.resolve(PLUGIN_DIR, "..")
const DEFAULT_HOOKS_DIR = path.join(REPO_ROOT, "hooks")
const DEFAULT_SKILLS_DIR = path.join(REPO_ROOT, "skills")

const DEFAULT_HOOK_TIMEOUT_MS = 10_000
const DEFAULT_COMPACTION_DEDUP_MS = 2_000
const GIT_ROOT_TIMEOUT_MS = 3_000
const SESSION_ID_RE = /^[A-Za-z0-9._-]+$/
const PROMPT_GATE_SCRIPTS = ["pre-message-gates.sh", "pre-message.sh"] as const
const COMPACTION_EVENT_TYPES = new Set([
  "session.compacted",
  "session.compaction.completed",
  "session.compaction.succeeded",
  "session.compaction.ended",
])
const COMPACTION_REASONS = new Set(["auto", "manual"])
const IDLE_EVENT_TYPES = new Set(["session.idle", "session.execution.succeeded"])
const PROVIDER_RETRY_EVENT_TYPE = "session.retry.scheduled"
const EXECUTION_FAILED_EVENT_TYPE = "session.execution.failed"
const USAGE_LIMIT_ERROR_TYPE_RE = /^provider\.(quota|rate-limit|[a-z]+(-[a-z]+)*-limit)$/
const SECONDARY_PRE_HOOK_BY_TOOL = new Map<string, string>([
  ["edit", "inline-edit-guard.sh"],
  ["write", "inline-edit-guard.sh"],
  ["shell", "shell-write-guard.sh"],
  ["workflow", "workflow-model-guard.sh"],
  ["Workflow", "workflow-model-guard.sh"],
])
const RELOAD_GATE_SKILLS = [
  { name: "session-bootstrap", flagPrefix: ".bootstrap-pending-" },
  { name: "honesty", flagPrefix: ".honesty-pending-" },
  { name: "communication", flagPrefix: ".communication-pending-" },
] as const
const RELOAD_GATE_TOOLS = new Set(["subagent", "execute", "edit", "write", "patch", "shell"])

function isValidSessionID(sessionID: unknown): sessionID is string {
  return typeof sessionID === "string" && SESSION_ID_RE.test(sessionID)
}

function isDirectoryEntry(parentDir: string, entry: fs.Dirent): boolean {
  if (entry.isDirectory()) return true
  if (!entry.isSymbolicLink()) return false
  try {
    return fs.statSync(path.join(parentDir, entry.name)).isDirectory()
  } catch {
    return false
  }
}

function unquoteYamlScalar(rawValue: string): string {
  const trimmed = rawValue.trim()
  if (trimmed.length >= 2 && trimmed.startsWith('"') && trimmed.endsWith('"')) {
    return trimmed
      .slice(1, -1)
      .replace(/\\([nt"\\])/g, (_, ch) => (ch === "n" ? "\n" : ch === "t" ? "\t" : ch))
  }
  if (trimmed.length >= 2 && trimmed.startsWith("'") && trimmed.endsWith("'")) {
    return trimmed.slice(1, -1).replace(/''/g, "'")
  }
  return trimmed
}

function collectBlockLines(
  lines: string[],
  startIndex: number,
): { blockLines: string[]; nextIndex: number } {
  const blockLines: string[] = []
  let i = startIndex
  while (i < lines.length) {
    const line = lines[i]
    if (line.trim().length > 0 && !/^\s/.test(line)) {
      break
    }
    blockLines.push(line)
    i += 1
  }
  return { blockLines, nextIndex: i }
}

function stripCommonIndent(blockLines: string[]): string[] {
  let minIndent = Infinity
  for (const line of blockLines) {
    if (line.trim().length === 0) continue
    const match = line.match(/^(\s+)/)
    if (match && match[1].length < minIndent) {
      minIndent = match[1].length
    }
  }
  if (!Number.isFinite(minIndent)) {
    return []
  }

  const stripped = blockLines.map((line) =>
    line.trim().length === 0 ? "" : line.slice(minIndent),
  )
  while (stripped.length > 0 && stripped[stripped.length - 1] === "") {
    stripped.pop()
  }
  return stripped
}

function foldBlockLines(stripped: string[]): string {
  const paragraphs: string[] = []
  let current: string[] = []
  for (const line of stripped) {
    if (line === "") {
      if (current.length > 0) {
        paragraphs.push(current.join(" "))
        current = []
      }
    } else {
      current.push(line.trim())
    }
  }
  if (current.length > 0) {
    paragraphs.push(current.join(" "))
  }
  return paragraphs.join("\n").trim()
}

function parseYamlBlockScalar(lines: string[], startIndex: number, style: ">" | "|"): {
  value: string
  nextIndex: number
} {
  const { blockLines, nextIndex } = collectBlockLines(lines, startIndex)
  const stripped = stripCommonIndent(blockLines)
  if (stripped.length === 0) {
    return { value: "", nextIndex }
  }
  const value = style === "|" ? stripped.join("\n").trim() : foldBlockLines(stripped)
  return { value, nextIndex }
}

function extractFrontmatterLines(raw: string): string[] | null {
  const normalized = raw.replace(/\r\n/g, "\n")
  if (!normalized.startsWith("---\n")) {
    return null
  }
  const lines = normalized.split("\n")
  for (let i = 1; i < lines.length; i += 1) {
    if (lines[i].trim() === "---") {
      return lines.slice(1, i)
    }
  }
  return null
}

function parseSkillFrontmatter(raw: string): { name?: string; description?: string } {
  const fmLines = extractFrontmatterLines(raw)
  if (!fmLines) {
    return {}
  }

  const result: { name?: string; description?: string } = {}
  let i = 0

  while (i < fmLines.length) {
    const line = fmLines[i]
    const trimmed = line.trim()
    if (!trimmed || trimmed.startsWith("#")) {
      i += 1
      continue
    }

    const match = line.match(/^([A-Za-z0-9_-]+)\s*:\s*(.*)$/)
    if (!match) {
      i += 1
      continue
    }

    const key = match[1]
    const rawVal = match[2].trim()
    let parsedValue = ""

    if (/^[>|][+-]?$/.test(rawVal)) {
      const style = rawVal[0] as ">" | "|"
      const block = parseYamlBlockScalar(fmLines, i + 1, style)
      parsedValue = block.value
      i = block.nextIndex
    } else {
      parsedValue = unquoteYamlScalar(rawVal)
      i += 1
    }

    if (key === "name") {
      result.name = parsedValue
    } else if (key === "description") {
      result.description = parsedValue
    }
  }

  return result
}

/**
 * Scan `<skillsDir>/<name>/SKILL.md` deterministically, parsing YAML
 * frontmatter `name` and `description` with directory-name fallback.
 */
export function discoverSkills(skillsDir: string): DiscoveredSkill[] {
  let entries: fs.Dirent[]
  try {
    entries = fs.readdirSync(skillsDir, { withFileTypes: true })
  } catch {
    return []
  }

  const dirEntries = entries
    .filter((entry) => isDirectoryEntry(skillsDir, entry))
    .sort((a, b) => (a.name < b.name ? -1 : a.name > b.name ? 1 : 0))

  const discovered: DiscoveredSkill[] = []
  for (const entry of dirEntries) {
    const dirName = entry.name
    const skillPath = path.join(skillsDir, dirName, "SKILL.md")
    let content: string
    try {
      if (!fs.statSync(skillPath).isFile()) continue
      content = fs.readFileSync(skillPath, "utf8")
    } catch {
      continue
    }

    const meta = parseSkillFrontmatter(content)
    const name = meta.name && meta.name.trim().length > 0 ? meta.name.trim() : dirName
    const description = meta.description ?? ""

    discovered.push({
      id: dirName,
      name,
      description,
      path: skillPath,
      content,
    })
  }

  return discovered
}

function resolveWorkDir(location: OpenCodePluginContext["location"]): string {
  if (typeof location === "string") {
    return location || process.cwd()
  }
  if (location && typeof location === "object" && typeof location.directory === "string") {
    return location.directory || process.cwd()
  }
  return process.cwd()
}

function resolveGitRoot(workDir: string): string | null {
  try {
    const out = execFileSync("git", ["-C", workDir, "rev-parse", "--show-toplevel"], {
      encoding: "utf8",
      stdio: ["ignore", "pipe", "ignore"],
      timeout: GIT_ROOT_TIMEOUT_MS,
    }).trim()
    return out || null
  } catch {
    return null
  }
}

function resolveProjectDir(
  workDir: string,
  location: OpenCodePluginContext["location"],
): string {
  const gitRoot = resolveGitRoot(workDir)
  if (gitRoot) return gitRoot
  if (
    location &&
    typeof location === "object" &&
    location.project &&
    typeof location.project.directory === "string" &&
    location.project.directory
  ) {
    return location.project.directory
  }
  return workDir
}

function terminateChildProcess(child: ReturnType<typeof spawn> | undefined): void {
  // Kill the shell and tear down stdio immediately so grandchild processes
  // (such as `sleep`) cannot keep the pipe open past the hard timeout.
  try {
    child?.kill("SIGKILL")
  } catch {
    // ignore
  }
  try {
    child?.stdin?.destroy()
    child?.stdout?.destroy()
    child?.stderr?.destroy()
  } catch {
    // ignore
  }
}

function isReadableHookFile(filePath: string): boolean {
  try {
    return fs.statSync(filePath).isFile()
  } catch {
    return false
  }
}

function wireHookChildProcess(
  child: ReturnType<typeof spawn>,
  payload: unknown,
  finish: (result: string | null) => void,
): void {
  const stdoutChunks: Buffer[] = []

  child.stdout?.on("data", (chunk: Buffer | string) => {
    stdoutChunks.push(typeof chunk === "string" ? Buffer.from(chunk) : chunk)
  })
  child.stderr?.on("data", () => {
    // Drain stderr to prevent child backpressure stalls.
  })
  child.on("error", () => finish(null))
  child.on("close", (code, signal) => {
    if (code !== 0 || signal !== null) {
      finish(null)
      return
    }
    const stdout = Buffer.concat(stdoutChunks).toString("utf8")
    finish(stdout || null)
  })

  child.stdin?.on("error", () => {
    // Ignore EPIPE when a hook exits before reading stdin.
  })
  try {
    child.stdin?.end(JSON.stringify(payload ?? {}))
  } catch {
    // ignore
  }
}

function defaultRunHook(
  hooksDir: string,
  scriptName: string,
  payload: unknown,
  env: Record<string, string>,
  cwd: string,
  timeoutMs: number,
): Promise<string | null> {
  const scriptPath = path.join(hooksDir, scriptName)
  if (!isReadableHookFile(scriptPath)) {
    return Promise.resolve(null)
  }

  return new Promise<string | null>((resolve) => {
    let settled = false
    let child: ReturnType<typeof spawn> | undefined

    const finish = (result: string | null) => {
      if (settled) return
      settled = true
      clearTimeout(timer)
      resolve(result)
    }

    const timer = setTimeout(() => {
      terminateChildProcess(child)
      finish(null)
    }, timeoutMs)

    try {
      child = spawn("bash", [scriptPath], {
        cwd,
        env: { ...process.env, ...env },
        stdio: ["pipe", "pipe", "pipe"],
      })
    } catch {
      finish(null)
      return
    }

    wireHookChildProcess(child, payload, finish)
  })
}

function parseAdditionalContext(raw: string | null): string {
  if (!raw || raw.trim().length === 0) return ""
  try {
    const parsed = JSON.parse(raw) as {
      hookSpecificOutput?: { additionalContext?: unknown }
    }
    const ctx = parsed?.hookSpecificOutput?.additionalContext
    return typeof ctx === "string" && ctx.trim().length > 0 ? ctx : ""
  } catch {
    return ""
  }
}

function parsePermissionDeny(raw: string | null): string | null {
  if (!raw || raw.trim().length === 0) return null
  try {
    const parsed = JSON.parse(raw) as {
      hookSpecificOutput?: {
        permissionDecision?: unknown
        permissionDecisionReason?: unknown
      }
    }
    const out = parsed?.hookSpecificOutput
    if (!out || out.permissionDecision !== "deny") {
      return null
    }
    const reason = out.permissionDecisionReason
    return typeof reason === "string" && reason.trim().length > 0
      ? reason
      : "Blocked by story-to-ship hook"
  } catch {
    return null
  }
}

function asRecord(input: unknown): Record<string, unknown> {
  return input && typeof input === "object" && !Array.isArray(input)
    ? (input as Record<string, unknown>)
    : {}
}

function resolveToolPath(rawPath: unknown, workDir: string): string {
  if (typeof rawPath !== "string" || rawPath.length === 0) {
    return ""
  }
  return path.isAbsolute(rawPath) ? rawPath : path.resolve(workDir, rawPath)
}

function extractPatchText(input: unknown): string {
  if (typeof input === "string") {
    return input
  }
  const obj = asRecord(input)
  return String(obj.patchText ?? obj.patch ?? obj.content ?? obj.input ?? "")
}

function getProseExtensions(): Set<string> {
  const raw =
    (process.env.INLINE_EDIT_PROSE_EXTENSIONS ??
      process.env.INLINE_EDIT_PROSE_EXTS ??
      "").trim() || "md,txt"
  return new Set(
    raw
      .split(/[\s,]+/)
      .map((ext) => ext.trim().replace(/^\./, "").toLowerCase())
      .filter(Boolean),
  )
}

function isProseTarget(filePath: string, proseExts: Set<string>): boolean {
  if (!filePath || path.basename(filePath) === ".gitignore") {
    return false
  }
  let resolvedPath = filePath
  try {
    resolvedPath = fs.realpathSync(filePath)
  } catch {
    // Keep unresolved path when file or parent does not yet exist.
  }
  const ext = path.extname(resolvedPath).replace(/^\./, "").toLowerCase()
  return ext.length > 0 && proseExts.has(ext)
}

function partitionPatchOpsByProse(ops: PatchOperation[]): PatchOperation[] {
  const proseExts = getProseExtensions()
  const nonProseOps: PatchOperation[] = []
  const proseOps: PatchOperation[] = []
  for (const op of ops) {
    if (isProseTarget(op.filePath, proseExts)) {
      proseOps.push(op)
    } else {
      nonProseOps.push(op)
    }
  }
  return [...nonProseOps, ...proseOps]
}

function extractSessionIDFromArg(arg: unknown): string {
  if (!arg || typeof arg !== "object") return ""
  const obj = arg as Record<string, unknown>
  const props = obj.properties as Record<string, unknown> | undefined
  const data = obj.data as Record<string, unknown> | undefined
  const candidate = props?.sessionID ?? obj.sessionID ?? obj.session_id ?? data?.sessionID
  return typeof candidate === "string" ? candidate : ""
}

function extractCompactionReason(arg: unknown): string {
  if (!arg || typeof arg !== "object") return ""
  const data = (arg as Record<string, unknown>).data as Record<string, unknown> | undefined
  return typeof data?.reason === "string" ? data.reason : ""
}

function extractPromptText(arg: unknown): string {
  if (!arg || typeof arg !== "object") return ""
  const obj = arg as Record<string, unknown>
  if (typeof obj.prompt === "string") return obj.prompt
  const promptObj = obj.prompt as Record<string, unknown> | undefined
  return String(promptObj?.text ?? obj.text ?? "")
}

async function callInstructionEntry(
  ctx: OpenCodePluginContext,
  method: "put",
  arg: { sessionID: string; key: string; value: string },
): Promise<void>
async function callInstructionEntry(
  ctx: OpenCodePluginContext,
  method: "remove",
  arg: { sessionID: string; key: string },
): Promise<void>
async function callInstructionEntry(
  ctx: OpenCodePluginContext,
  method: "put" | "remove",
  arg: Record<string, string>,
): Promise<void> {
  try {
    const fn = ctx.session?.instructions?.entry?.[method]
    if (typeof fn === "function") {
      await fn(arg)
    }
  } catch {
    // fail-open
  }
}

function toRegisteredSkillEntry(skill: DiscoveredSkill): DiscoveredSkill {
  return {
    id: skill.id,
    name: skill.id,
    description: skill.description,
    path: skill.path,
    content: skill.content,
  }
}

function appendMissingSkillsToArray(reg: any[], skills: DiscoveredSkill[]): any[] {
  const existingIds = new Set<string>()
  for (const item of reg) {
    const id = item?.id ?? item?.name
    if (typeof id === "string" && id) {
      existingIds.add(id)
    }
  }

  const next = [...reg]
  for (const skill of skills) {
    if (existingIds.has(skill.id)) continue
    existingIds.add(skill.id)
    next.push(toRegisteredSkillEntry(skill))
  }
  return next
}

function addMissingSkillsToRegistry(reg: any, skills: DiscoveredSkill[]): any {
  for (const skill of skills) {
    if (reg.get(skill.id)) continue
    const entry = toRegisteredSkillEntry(skill)
    if (typeof reg.add === "function") {
      reg.add(entry)
    } else if (typeof reg.set === "function") {
      reg.set(skill.id, entry)
    }
  }
  return reg
}

function applySkillTransform(reg: any, skills: DiscoveredSkill[]): any {
  try {
    if (Array.isArray(reg)) {
      return appendMissingSkillsToArray(reg, skills)
    }
    if (reg && typeof reg.get === "function") {
      return addMissingSkillsToRegistry(reg, skills)
    }
  } catch {
    // fail-open
  }
  return reg
}

function registerSkillTransform(
  ctx: OpenCodePluginContext,
  skills: DiscoveredSkill[],
): void {
  try {
    const transform = ctx.skill?.transform
    if (typeof transform !== "function" || skills.length === 0) return
    transform((reg: any) => applySkillTransform(reg, skills))
  } catch {
    // fail-open
  }
}

type DebugLogger = (event: string, data?: Record<string, unknown>) => void

interface PluginEnvironment {
  skillsDir: string
  compactionDedupMs: number
  workDir: string
  projectDir: string
  stateDir: string
  hookEnv: Record<string, string>
  runHook: HookRunner
  debugLog: DebugLogger
}

function createDebugLogger(
  options: PluginOptions,
  explicitStateDir: string,
  stateDir: string,
): DebugLogger {
  return (event: string, data: Record<string, unknown> = {}): void => {
    if (process.env.STS_OPENCODE_DEBUG !== "1" && !options.debugLogPath) {
      return
    }
    const logPath =
      options.debugLogPath ||
      (explicitStateDir
        ? path.join(stateDir, ".opencode-plugin-debug.jsonl")
        : path.join(os.tmpdir(), "sts-opencode-debug.jsonl"))
    try {
      fs.mkdirSync(path.dirname(logPath), { recursive: true })
      fs.appendFileSync(
        logPath,
        `${JSON.stringify({ ts: new Date().toISOString(), event, ...data })}\n`,
      )
    } catch {
      // fail-open
    }
  }
}

function resolvePluginEnvironment(
  options: PluginOptions,
  ctx: OpenCodePluginContext,
): PluginEnvironment {
  const hooksDir = options.hooksDir ?? DEFAULT_HOOKS_DIR
  const skillsDir = options.skillsDir ?? DEFAULT_SKILLS_DIR
  const hookTimeoutMs = options.hookTimeoutMs ?? DEFAULT_HOOK_TIMEOUT_MS
  const compactionDedupMs = options.compactionDedupMs ?? DEFAULT_COMPACTION_DEDUP_MS

  const workDir = resolveWorkDir(ctx.location)
  const projectDir = resolveProjectDir(workDir, ctx.location)
  const explicitStateDir = options.stateDir || process.env.STS_STATE_DIR || ""
  const stateDir = explicitStateDir || path.join(projectDir, ".claude")

  try {
    fs.mkdirSync(stateDir, { recursive: true })
  } catch {
    // fail-open
  }

  const hookEnv: Record<string, string> = {
    CLAUDE_PROJECT_DIR: projectDir,
    BOOTSTRAP_GATE_STATE_DIR: stateDir,
    BOOTSTRAP_GATE_MODE: "deny",
    STOP_TURN_LOG:
      process.env.STOP_TURN_LOG || path.join(stateDir, ".stop-turn-log.jsonl"),
  }

  const runHook: HookRunner =
    options.runHook ??
    ((scriptName, payload, env, cwd) =>
      defaultRunHook(hooksDir, scriptName, payload, env, cwd, hookTimeoutMs))

  return {
    skillsDir,
    compactionDedupMs,
    workDir,
    projectDir,
    stateDir,
    hookEnv,
    runHook,
    debugLog: createDebugLogger(options, explicitStateDir, stateDir),
  }
}

interface SessionLifecycle {
  handlePrompt: (arg: unknown) => Promise<void>
  handleCompaction: (sessionID: string, source: string, reason: string) => Promise<void>
  handleEvent: (rawEv: unknown) => Promise<boolean>
  handleToolBefore: (arg: unknown) => Promise<void>
  handleToolAfter: (arg: unknown) => Promise<void>
}

interface SessionRuntime {
  ctx: OpenCodePluginContext
  env: PluginEnvironment
  initializedSessions: Set<string>
  subagentCache: Map<string, boolean>
  lastCompactionAt: Map<string, number>
  compactedSessions: Set<string>
  isSubagentSession: (sessionID: string) => Promise<boolean>
  refreshPromptGates: (sessionID: string, promptText: string) => Promise<number>
}

interface LedgerSnapshot {
  ledgerPath: string
  previousBytes: Buffer | null
}

function snapshotPatchLedger(
  stateDir: string,
  sessionID: string,
  isSubagent: boolean,
): LedgerSnapshot | null {
  if (!stateDir || !isValidSessionID(sessionID) || isSubagent) {
    return null
  }
  const ledgerPath = path.join(stateDir, `.inline-edit-ledger-${sessionID}.jsonl`)
  try {
    return { ledgerPath, previousBytes: fs.readFileSync(ledgerPath) }
  } catch (err) {
    const code = (err as NodeJS.ErrnoException | undefined)?.code
    if (code === "ENOENT") {
      return { ledgerPath, previousBytes: null }
    }
    return null
  }
}

function restorePatchLedger(snapshot: LedgerSnapshot | null): void {
  if (!snapshot) return
  try {
    if (snapshot.previousBytes === null) {
      fs.unlinkSync(snapshot.ledgerPath)
    } else {
      fs.writeFileSync(snapshot.ledgerPath, snapshot.previousBytes)
    }
  } catch {
    // fail-open
  }
}

function createSubagentLookup(
  ctx: OpenCodePluginContext,
  subagentCache: Map<string, boolean>,
): (sessionID: string) => Promise<boolean> {
  return async (sessionID: string): Promise<boolean> => {
    if (!isValidSessionID(sessionID) || typeof ctx.session?.get !== "function") {
      return false
    }
    if (subagentCache.has(sessionID)) {
      return subagentCache.get(sessionID)!
    }
    try {
      const info = (await ctx.session.get({ sessionID })) as
        | { parentID?: unknown; data?: { parentID?: unknown } }
        | undefined
      const isSubagent = Boolean(info?.parentID || info?.data?.parentID)
      subagentCache.set(sessionID, isSubagent)
      return isSubagent
    } catch {
      // Do not cache transient lookup failures.
      return false
    }
  }
}

async function runSessionStartHook(
  ctx: OpenCodePluginContext,
  env: PluginEnvironment,
  sessionID: string,
  source: "startup" | "compact",
): Promise<void> {
  const out = await env.runHook(
    "session-start.sh",
    { session_id: sessionID, source, cwd: env.workDir },
    env.hookEnv,
    env.workDir,
  )
  const ctxText = parseAdditionalContext(out)
  if (ctxText) {
    await callInstructionEntry(ctx, "put", {
      sessionID,
      key: "sts-startup",
      value: ctxText,
    })
  }
  env.debugLog("session_start", { sessionID, source, injected: Boolean(ctxText) })
}

async function collectPromptGates(
  env: PluginEnvironment,
  sessionID: string,
  promptText: string,
): Promise<string[]> {
  const gateParts: string[] = []
  for (const scriptName of PROMPT_GATE_SCRIPTS) {
    const out = await env.runHook(
      scriptName,
      { session_id: sessionID, prompt: promptText, source: "prompt", cwd: env.workDir },
      env.hookEnv,
      env.workDir,
    )
    const part = parseAdditionalContext(out)
    if (part) {
      gateParts.push(part)
    }
  }
  return gateParts
}

function createPromptGateRefresher(
  ctx: OpenCodePluginContext,
  env: PluginEnvironment,
): (sessionID: string, promptText: string) => Promise<number> {
  return async (sessionID: string, promptText: string): Promise<number> => {
    const gateParts = await collectPromptGates(env, sessionID, promptText)
    if (gateParts.length > 0) {
      await callInstructionEntry(ctx, "put", {
        sessionID,
        key: "sts-gates",
        value: gateParts.join("\n\n"),
      })
    } else {
      await callInstructionEntry(ctx, "remove", { sessionID, key: "sts-gates" })
    }
    return gateParts.length
  }
}

function createPromptHandler(runtime: SessionRuntime): (arg: unknown) => Promise<void> {
  const { ctx, env, initializedSessions, isSubagentSession, refreshPromptGates } = runtime
  return async (arg: unknown): Promise<void> => {
    const sessionID = extractSessionIDFromArg(arg)
    const promptText = extractPromptText(arg)
    if (!isValidSessionID(sessionID)) return
    if (await isSubagentSession(sessionID)) {
      env.debugLog("prompt_skipped_subagent", { sessionID })
      return
    }

    if (!initializedSessions.has(sessionID)) {
      initializedSessions.add(sessionID)
      await runSessionStartHook(ctx, env, sessionID, "startup")
    }

    const gateCount = await refreshPromptGates(sessionID, promptText)
    env.debugLog("prompt", { sessionID, gateCount })
  }
}

function buildToolHookPayload(
  workDir: string,
  sessionID: string,
  toolName: string,
  toolInput: Record<string, unknown>,
  agentId: string,
): Record<string, unknown> {
  return {
    session_id: sessionID,
    tool_name: toolName,
    tool_input: toolInput,
    agent_id: agentId,
    cwd: workDir,
  }
}

async function enforcePreHook(
  env: PluginEnvironment,
  scriptName: string,
  hookPayload: Record<string, unknown>,
  tool: string,
  sessionID: string,
): Promise<void> {
  const out = await env.runHook(scriptName, hookPayload, env.hookEnv, env.workDir)
  const denyReason = parsePermissionDeny(out)
  if (denyReason) {
    env.debugLog("tool_denied", { sessionID, tool, hook: scriptName })
    throw new HookDenyError(denyReason)
  }
}

async function handlePatchBefore(
  env: PluginEnvironment,
  input: unknown,
  sessionID: string,
  agentId: string,
): Promise<void> {
  const ops = parsePatchOperations(extractPatchText(input), env.workDir)
  const bootstrapTargets = ops.length > 0 ? ops.map((op) => op.filePath) : [""]
  for (const filePath of bootstrapTargets) {
    const payload = buildToolHookPayload(
      env.workDir,
      sessionID,
      "Edit",
      { file_path: filePath },
      agentId,
    )
    await enforcePreHook(env, "bootstrap-gate-pre.sh", payload, "patch", sessionID)
  }

  const partitionedOps = partitionPatchOpsByProse(ops)
  const ledgerSnapshot =
    partitionedOps.length > 0
      ? snapshotPatchLedger(env.stateDir, sessionID, Boolean(agentId))
      : null
  try {
    for (const op of partitionedOps) {
      const payload = buildToolHookPayload(
        env.workDir,
        sessionID,
        "Write",
        { file_path: op.filePath, content: op.content },
        agentId,
      )
      await enforcePreHook(env, "inline-edit-guard.sh", payload, "patch", sessionID)
    }
  } catch (err) {
    if (err instanceof HookDenyError) {
      restorePatchLedger(ledgerSnapshot)
    }
    throw err
  }
}

function pendingReloadSkillNames(stateDir: string, sessionID: string): string[] {
  return RELOAD_GATE_SKILLS.filter((skill) =>
    fs.existsSync(path.join(stateDir, `${skill.flagPrefix}${sessionID}`)),
  ).map((skill) => skill.name)
}

function reloadGateMessage(missing: string[]): string {
  const count = missing.length
  const noun = count === 1 ? "skill" : "skills"
  const verb = count === 1 ? "is" : "are"
  return `reload-gate: ${count} ${noun} needed after the last compaction or resume ${verb} not re-invoked yet: ${missing.join(", ")}. Invoke each with the Skill tool, then retry.`
}

function enforceReloadGate(
  runtime: SessionRuntime,
  sessionID: string,
  tool: string,
  isSubagent: boolean,
): void {
  if (isSubagent || !runtime.compactedSessions.has(sessionID)) return
  if (!RELOAD_GATE_TOOLS.has(tool) || !isValidSessionID(sessionID)) return
  const missing = pendingReloadSkillNames(runtime.env.stateDir, sessionID)
  if (missing.length === 0) return
  runtime.env.debugLog("tool_denied", { sessionID, tool, hook: "reload-gate" })
  throw new HookDenyError(reloadGateMessage(missing))
}

async function executeToolBefore(runtime: SessionRuntime, arg: unknown): Promise<void> {
  const { env, isSubagentSession } = runtime
  try {
    const obj = asRecord(arg)
    const tool = typeof obj.tool === "string" ? obj.tool : ""
    const input = obj.input ?? {}
    const sessionID = extractSessionIDFromArg(arg)
    const isSubagent = await isSubagentSession(sessionID)
    const agentId = isSubagent ? sessionID : ""

    enforceReloadGate(runtime, sessionID, tool, isSubagent)

    if (tool === "patch") {
      await handlePatchBefore(env, input, sessionID, agentId)
      return
    }

    const translated = translateToolCall(tool, input, env.workDir)
    const payload = buildToolHookPayload(
      env.workDir,
      sessionID,
      translated.tool_name,
      translated.tool_input,
      agentId,
    )
    await enforcePreHook(env, "bootstrap-gate-pre.sh", payload, tool, sessionID)

    const secondaryHook = SECONDARY_PRE_HOOK_BY_TOOL.get(tool)
    if (secondaryHook) {
      await enforcePreHook(env, secondaryHook, payload, tool, sessionID)
    }
  } catch (err) {
    if (err instanceof HookDenyError) {
      throw err
    }
    // fail-open
  }
}

async function executeToolAfter(runtime: SessionRuntime, arg: unknown): Promise<void> {
  const { env, isSubagentSession, refreshPromptGates } = runtime
  try {
    const obj = asRecord(arg)
    const sessionID = extractSessionIDFromArg(arg)
    if (obj.status === "error") {
      if (isValidSessionID(sessionID) && typeof obj.tool === "string") {
        env.debugLog("tool_error", { sessionID, tool: obj.tool })
      }
      return
    }
    if (
      obj.tool !== "skill" ||
      obj.status !== "completed" ||
      !isValidSessionID(sessionID)
    ) {
      return
    }
    if (await isSubagentSession(sessionID)) {
      env.debugLog("tool_after_skipped_subagent", { sessionID })
      return
    }

    const translated = translateToolCall("skill", obj.input, env.workDir)
    await env.runHook(
      "bootstrap-gate-post.sh",
      {
        ...buildToolHookPayload(env.workDir, sessionID, "Skill", translated.tool_input, ""),
        tool_response: obj.result ?? {},
      },
      env.hookEnv,
      env.workDir,
    )
    const gateCount = await refreshPromptGates(sessionID, "")
    env.debugLog("tool_after_skill", {
      sessionID,
      skill: translated.tool_input.skill,
      gateCount,
    })
  } catch {
    // fail-open
  }
}

function createToolGateHandlers(runtime: SessionRuntime): {
  handleToolBefore: (arg: unknown) => Promise<void>
  handleToolAfter: (arg: unknown) => Promise<void>
} {
  return {
    handleToolBefore: (arg: unknown) => executeToolBefore(runtime, arg),
    handleToolAfter: (arg: unknown) => executeToolAfter(runtime, arg),
  }
}

function deleteSessionState(runtime: SessionRuntime, sessionID: string): void {
  if (!sessionID) return
  runtime.initializedSessions.delete(sessionID)
  runtime.subagentCache.delete(sessionID)
  runtime.lastCompactionAt.delete(sessionID)
  runtime.compactedSessions.delete(sessionID)
  runtime.env.debugLog("session_deleted", { sessionID })
}

async function executeCompaction(
  runtime: SessionRuntime,
  sessionID: string,
  source: string,
  reason: string,
): Promise<void> {
  if (!isValidSessionID(sessionID)) return
  if (await runtime.isSubagentSession(sessionID)) {
    runtime.env.debugLog("compaction_skipped_subagent", { sessionID })
    return
  }

  const now = Date.now()
  const prev = runtime.lastCompactionAt.get(sessionID)
  if (prev !== undefined && now - prev < runtime.env.compactionDedupMs) {
    runtime.env.debugLog("compaction_deduped", { sessionID })
    return
  }
  runtime.lastCompactionAt.set(sessionID, now)
  runtime.initializedSessions.add(sessionID)
  runtime.compactedSessions.add(sessionID)

  await runSessionStartHook(runtime.ctx, runtime.env, sessionID, "compact")
  const validReason = COMPACTION_REASONS.has(reason) ? { reason } : {}
  runtime.env.debugLog("compaction", { sessionID, source, ...validReason, reload: "pending" })
}

function integerStatusField(status: unknown): Record<string, number> {
  return Number.isInteger(status) ? { status: status as number } : {}
}

function logProviderRetry(env: PluginEnvironment, data: Record<string, unknown>): void {
  const sessionID = data.sessionID
  const attempt = data.attempt
  const at = data.at
  const error = asRecord(data.error)
  const errorType = error.type
  if (
    !isValidSessionID(sessionID) ||
    !Number.isInteger(attempt) ||
    !Number.isFinite(at) ||
    typeof errorType !== "string" ||
    errorType === ""
  ) {
    return
  }
  env.debugLog("provider_retry", {
    sessionID,
    attempt,
    at,
    errorType,
    ...integerStatusField(error.status),
  })
}

function logUsageLimit(env: PluginEnvironment, data: Record<string, unknown>): void {
  const sessionID = data.sessionID
  const error = asRecord(data.error)
  const errorType = error.type
  if (
    !isValidSessionID(sessionID) ||
    typeof errorType !== "string" ||
    !USAGE_LIMIT_ERROR_TYPE_RE.test(errorType)
  ) {
    return
  }
  env.debugLog("usage_limit", {
    sessionID,
    errorType,
    ...integerStatusField(error.status),
  })
}

async function executeIdleEvent(
  env: PluginEnvironment,
  sessionID: string,
  evType: string,
): Promise<void> {
  if (!isValidSessionID(sessionID)) return
  await env.runHook(
    "stop-turn-log.sh",
    {
      session_id: sessionID,
      stop_hook_active: false,
      last_assistant_message: "",
      cwd: env.workDir,
    },
    env.hookEnv,
    env.workDir,
  )
  env.debugLog("idle", { sessionID, evType })
}

function createEventHandlers(runtime: SessionRuntime): {
  handleCompaction: (sessionID: string, source: string, reason: string) => Promise<void>
  handleEvent: (rawEv: unknown) => Promise<boolean>
} {
  const handleCompaction = (sessionID: string, source: string, reason: string) =>
    executeCompaction(runtime, sessionID, source, reason)

  const handleEvent = async (rawEv: unknown): Promise<boolean> => {
    if (!rawEv || typeof rawEv !== "object") return true
    const ev = rawEv as Record<string, unknown>
    const evType = typeof ev.type === "string" ? ev.type : ""

    if (evType === "location.shutdown") {
      runtime.env.debugLog("shutdown")
      return false
    }

    const sessionID = extractSessionIDFromArg(ev)
    if (evType === "session.deleted") {
      deleteSessionState(runtime, sessionID)
      return true
    }
    if (evType === PROVIDER_RETRY_EVENT_TYPE) {
      logProviderRetry(runtime.env, asRecord(ev.data))
      return true
    }
    if (evType === EXECUTION_FAILED_EVENT_TYPE) {
      logUsageLimit(runtime.env, asRecord(ev.data))
      return true
    }
    if (COMPACTION_EVENT_TYPES.has(evType)) {
      await handleCompaction(sessionID, evType, extractCompactionReason(ev))
      return true
    }
    if (IDLE_EVENT_TYPES.has(evType)) {
      await executeIdleEvent(runtime.env, sessionID, evType)
    }
    return true
  }

  return { handleCompaction, handleEvent }
}

function createSessionLifecycle(
  ctx: OpenCodePluginContext,
  env: PluginEnvironment,
): SessionLifecycle {
  const initializedSessions = new Set<string>()
  const subagentCache = new Map<string, boolean>()
  const lastCompactionAt = new Map<string, number>()
  const compactedSessions = new Set<string>()

  const runtime: SessionRuntime = {
    ctx,
    env,
    initializedSessions,
    subagentCache,
    lastCompactionAt,
    compactedSessions,
    isSubagentSession: createSubagentLookup(ctx, subagentCache),
    refreshPromptGates: createPromptGateRefresher(ctx, env),
  }

  const handlePrompt = createPromptHandler(runtime)
  const { handleCompaction, handleEvent } = createEventHandlers(runtime)
  const { handleToolBefore, handleToolAfter } = createToolGateHandlers(runtime)

  return { handlePrompt, handleCompaction, handleEvent, handleToolBefore, handleToolAfter }
}

function registerSessionHook(
  ctx: OpenCodePluginContext,
  hookName: string,
  handler: (arg: unknown) => Promise<void>,
): void {
  try {
    ctx.session?.hook?.(hookName, async (arg: unknown) => {
      try {
        await handler(arg)
      } catch {
        // fail-open
      }
    })
  } catch {
    // fail-open
  }
}

function registerToolHook(
  ctx: OpenCodePluginContext,
  hookName: string,
  handler: (arg: unknown) => Promise<void>,
  rethrowDeny: boolean,
): void {
  try {
    ctx.tool?.hook?.(hookName, async (arg: unknown) => {
      try {
        await handler(arg)
      } catch (err) {
        if (rethrowDeny && err instanceof HookDenyError) {
          throw err
        }
        // fail-open
      }
    })
  } catch {
    // fail-open
  }
}

async function consumeEvents(
  ctx: OpenCodePluginContext,
  handleEvent: (rawEv: unknown) => Promise<boolean>,
): Promise<void> {
  try {
    const subscribe = ctx.event?.subscribe
    if (typeof subscribe !== "function") return
    const maybeStream = subscribe({}) as unknown
    const stream =
      maybeStream && typeof (maybeStream as Promise<unknown>).then === "function"
        ? await (maybeStream as Promise<AsyncIterable<unknown>>)
        : (maybeStream as AsyncIterable<unknown>)
    if (!stream || typeof stream[Symbol.asyncIterator] !== "function") return

    for await (const rawEv of stream) {
      try {
        const shouldContinue = await handleEvent(rawEv)
        if (!shouldContinue) break
      } catch {
        // fail-open per event
      }
    }
  } catch {
    // fail-open event stream
  }
}

/**
 * Translate an OpenCode tool invocation into the hook payload format.
 */
export function translateToolCall(
  tool: string,
  input: unknown,
  workDir: string,
): TranslatedToolCall {
  const obj = asRecord(input)
  switch (tool) {
    case "skill":
      return {
        tool_name: "Skill",
        tool_input: { skill: String(obj.id ?? obj.name ?? obj.skill ?? "") },
      }
    case "shell":
      return {
        tool_name: "Bash",
        tool_input: { command: String(obj.command ?? "") },
      }
    case "edit":
      return {
        tool_name: "Edit",
        tool_input: {
          file_path: resolveToolPath(obj.path ?? obj.file_path, workDir),
          old_string: String(obj.oldString ?? obj.old_string ?? ""),
          new_string: String(obj.newString ?? obj.new_string ?? ""),
          replace_all: Boolean(obj.replaceAll ?? obj.replace_all ?? false),
        },
      }
    case "write":
      return {
        tool_name: "Write",
        tool_input: {
          file_path: resolveToolPath(obj.path ?? obj.file_path, workDir),
          content: String(obj.content ?? ""),
        },
      }
    case "read":
      return {
        tool_name: "Read",
        tool_input: {
          file_path: resolveToolPath(obj.path ?? obj.file_path, workDir),
        },
      }
    case "subagent":
      return {
        tool_name: "Agent",
        tool_input: {
          subagent_type: String(obj.agent ?? obj.subagent_type ?? ""),
          description: String(obj.description ?? ""),
          prompt: String(obj.prompt ?? ""),
        },
      }
    case "workflow":
    case "Workflow":
      return { tool_name: "Workflow", tool_input: obj }
    default:
      return { tool_name: tool, tool_input: obj }
  }
}

interface PatchHunk {
  oldLines: string[]
  newLines: string[]
  deletedCount: number
  addedLines: string[]
}

function createEmptyHunk(): PatchHunk {
  return { oldLines: [], newLines: [], deletedCount: 0, addedLines: [] }
}

function isNonEmptyHunk(hunk: PatchHunk): boolean {
  return (
    hunk.oldLines.length > 0 ||
    hunk.newLines.length > 0 ||
    hunk.deletedCount > 0 ||
    hunk.addedLines.length > 0
  )
}

function splitLinesLikePython(text: string): string[] {
  if (text.length === 0) return []
  return text.replace(/\r\n/g, "\n").replace(/\n$/, "").split("\n")
}

function readFileForPatch(filePath: string): string {
  if (!filePath) return ""
  try {
    return fs.readFileSync(filePath, "utf8")
  } catch {
    return ""
  }
}

function findSubarrayMatch(
  haystack: string[],
  needle: string[],
  startFrom: number,
): number {
  if (needle.length === 0 || needle.length > haystack.length) {
    return -1
  }
  const maxStart = haystack.length - needle.length
  const clampedStart = Math.max(0, Math.min(startFrom, maxStart))
  const matchesAt = (pos: number): boolean => {
    for (let j = 0; j < needle.length; j += 1) {
      if (haystack[pos + j] !== needle[j]) return false
    }
    return true
  }
  for (let i = clampedStart; i <= maxStart; i += 1) {
    if (matchesAt(i)) return i
  }
  for (let i = 0; i < clampedStart; i += 1) {
    if (matchesAt(i)) return i
  }
  return -1
}

function makeUniqueSentinel(
  base: string,
  diskSet: Set<string>,
  counter: { value: number },
): string {
  while (true) {
    const candidate = `${base} [sts-sim-${counter.value}]`
    counter.value += 1
    if (!diskSet.has(candidate)) {
      return candidate
    }
  }
}

function appendUnmatchedHunkFallback(
  hunk: PatchHunk,
  lines: string[],
  diskSet: Set<string>,
  fallbackAppends: string[],
  counter: { value: number },
): void {
  // Unmatched context fallback: drop deletedCount lines and append unique
  // lines so simulated content differs from disk by >= deletedCount + addedCount.
  const dropCount = Math.min(hunk.deletedCount, lines.length)
  if (dropCount > 0) {
    lines.splice(0, dropCount)
  }
  const shortfall = hunk.deletedCount - dropCount
  for (const addedLine of hunk.addedLines) {
    fallbackAppends.push(
      diskSet.has(addedLine) ? makeUniqueSentinel(addedLine, diskSet, counter) : addedLine,
    )
  }
  for (let k = 0; k < shortfall; k += 1) {
    fallbackAppends.push(makeUniqueSentinel("__sts_patch_sim__", diskSet, counter))
  }
}

function applyPatchHunks(diskText: string, hunks: PatchHunk[]): string {
  const diskLines = splitLinesLikePython(diskText)
  const lines = [...diskLines]
  const fallbackAppends: string[] = []
  const diskSet = new Set(diskLines)
  const counter = { value: 0 }
  let cursor = 0

  for (const hunk of hunks) {
    if (hunk.oldLines.length === 0) {
      const insertAt = Math.min(cursor, lines.length)
      lines.splice(insertAt, 0, ...hunk.newLines)
      cursor = insertAt + hunk.newLines.length
      continue
    }

    const matchIdx = findSubarrayMatch(lines, hunk.oldLines, cursor)
    if (matchIdx !== -1) {
      lines.splice(matchIdx, hunk.oldLines.length, ...hunk.newLines)
      cursor = matchIdx + hunk.newLines.length
      continue
    }

    appendUnmatchedHunkFallback(hunk, lines, diskSet, fallbackAppends, counter)
    cursor = Math.min(cursor, lines.length)
  }

  return [...lines, ...fallbackAppends].join("\n")
}

type PatchSectionKind = "add" | "update" | "delete"

interface PatchSectionState {
  kind: PatchSectionKind | null
  filePath: string
  moveDestPath: string
  hasMoveTo: boolean
  addLines: string[]
  hunks: PatchHunk[]
  currentHunk: PatchHunk
}

const PATCH_SECTION_HEADERS: ReadonlyArray<{ prefix: string; kind: PatchSectionKind }> = [
  { prefix: "*** Add File:", kind: "add" },
  { prefix: "*** Update File:", kind: "update" },
  { prefix: "*** Delete File:", kind: "delete" },
]

function createEmptyPatchSection(): PatchSectionState {
  return {
    kind: null,
    filePath: "",
    moveDestPath: "",
    hasMoveTo: false,
    addLines: [],
    hunks: [],
    currentHunk: createEmptyHunk(),
  }
}

function flushPatchSection(section: PatchSectionState, ops: PatchOperation[]): void {
  if (!section.kind) return
  if (section.kind === "add") {
    ops.push({ kind: "add", filePath: section.filePath, content: section.addLines.join("\n") })
  } else if (section.kind === "delete") {
    ops.push({ kind: "delete", filePath: section.filePath, content: "" })
  } else {
    if (isNonEmptyHunk(section.currentHunk)) {
      section.hunks.push(section.currentHunk)
    }
    const content = applyPatchHunks(readFileForPatch(section.filePath), section.hunks)
    ops.push({ kind: "update", filePath: section.filePath, content })
    if (section.hasMoveTo) {
      ops.push({ kind: "move", filePath: section.moveDestPath, content })
    }
  }
  Object.assign(section, createEmptyPatchSection())
}

function matchPatchSectionHeader(
  line: string,
): { kind: PatchSectionKind; rawPath: string } | null {
  for (const header of PATCH_SECTION_HEADERS) {
    if (line.startsWith(header.prefix)) {
      return { kind: header.kind, rawPath: line.slice(header.prefix.length).trim() }
    }
  }
  return null
}

function appendUpdateSectionLine(section: PatchSectionState, line: string): void {
  if (line.startsWith("@@")) {
    if (isNonEmptyHunk(section.currentHunk)) {
      section.hunks.push(section.currentHunk)
      section.currentHunk = createEmptyHunk()
    }
    return
  }
  const text = line.slice(1)
  if (line.startsWith(" ")) {
    section.currentHunk.oldLines.push(text)
    section.currentHunk.newLines.push(text)
  } else if (line.startsWith("-")) {
    section.currentHunk.oldLines.push(text)
    section.currentHunk.deletedCount += 1
  } else if (line.startsWith("+")) {
    section.currentHunk.newLines.push(text)
    section.currentHunk.addedLines.push(text)
  }
}

function processPatchLine(
  line: string,
  section: PatchSectionState,
  ops: PatchOperation[],
  workDir: string,
): boolean {
  if (line === "*** Begin Patch" || line === "*** End of File") {
    return true
  }
  if (line === "*** End Patch") {
    flushPatchSection(section, ops)
    return false
  }

  const header = matchPatchSectionHeader(line)
  if (header) {
    flushPatchSection(section, ops)
    section.kind = header.kind
    section.filePath = resolveToolPath(header.rawPath, workDir)
    return true
  }

  if (line.startsWith("*** Move to:")) {
    if (section.kind === "update") {
      section.hasMoveTo = true
      section.moveDestPath = resolveToolPath(
        line.slice("*** Move to:".length).trim(),
        workDir,
      )
    }
    return true
  }

  if (section.kind === "add") {
    if (line.startsWith("+")) {
      section.addLines.push(line.slice(1))
    }
  } else if (section.kind === "update") {
    appendUpdateSectionLine(section, line)
  }
  return true
}

/**
 * Parse patch text into structured file operations relative to `workDir`.
 */
export function parsePatchOperations(
  patchText: string,
  workDir: string,
): PatchOperation[] {
  if (typeof patchText !== "string" || patchText.length === 0) {
    return []
  }
  const lines = patchText.replace(/\r\n/g, "\n").split("\n")
  let active = !lines.some((line) => line === "*** Begin Patch")

  const ops: PatchOperation[] = []
  const section = createEmptyPatchSection()

  for (const line of lines) {
    if (!active) {
      if (line === "*** Begin Patch") active = true
      continue
    }
    if (!processPatchLine(line, section, ops, workDir)) {
      break
    }
  }

  flushPatchSection(section, ops)
  return ops
}

/**
 * Build the OpenCode v2 plugin setup callback configured by `PluginOptions`.
 */
export function createPluginSetup(
  options: PluginOptions = {},
): (ctx: OpenCodePluginContext) => Promise<void> {
  return async (ctx: OpenCodePluginContext): Promise<void> => {
    const env = resolvePluginEnvironment(options, ctx)
    const lifecycle = createSessionLifecycle(ctx, env)

    const skills = discoverSkills(env.skillsDir)
    registerSkillTransform(ctx, skills)
    env.debugLog("setup", {
      workDir: env.workDir,
      projectDir: env.projectDir,
      skillCount: skills.length,
    })

    registerSessionHook(ctx, "prompt", lifecycle.handlePrompt)
    registerSessionHook(ctx, "compacted", (arg) =>
      lifecycle.handleCompaction(
        extractSessionIDFromArg(arg),
        "compacted",
        extractCompactionReason(arg),
      ),
    )
    registerToolHook(ctx, "execute.before", lifecycle.handleToolBefore, true)
    registerToolHook(ctx, "execute.after", lifecycle.handleToolAfter, false)

    void consumeEvents(ctx, lifecycle.handleEvent)
  }
}

const plugin = { id: "story-to-ship", setup: createPluginSetup() }

export default plugin
