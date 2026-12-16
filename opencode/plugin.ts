/**
 * story-to-ship -- OpenCode v2 plugin (stub)
 *
 * Type definitions and zero-behavior lifecycle stubs for the OpenCode v2
 * plugin contract. Zero external dependencies.
 */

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

export interface OpenCodePluginContext {
  location?: string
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

export function discoverSkills(_skillsDir: string): DiscoveredSkill[] {
  throw new Error("NotImplementedError")
}

export function createPluginSetup(
  _options?: PluginOptions,
): (ctx: OpenCodePluginContext) => Promise<void> {
  return async (_ctx: OpenCodePluginContext): Promise<void> => {
    throw new Error("NotImplementedError")
  }
}

const plugin = { id: "story-to-ship", setup: createPluginSetup() }

export default plugin
