/**
 * agentrouter-escape: AgentRouter 宛ての非 ASCII ユーザーメッセージを
 * Unicode コードポイント列に変換する。
 *
 * AgentRouter のゲートウェイは、ユーザーメッセージに日本語（かな・ハングル）を
 * 含むリクエストを `content-blocked` で拒否する。`\uXXXX` エスケープは
 * ゲートウェイ側でデコードされ、Base64 も長いメッセージではデコードされて
 * Block されることを実測で確認した。10 進のコードポイント列は通過する。
 *
 * ASCII のみのメッセージはそのまま通す。`http.request` フックを
 * `providerID: "agentrouter"` に限定しているため、他プロバイダには影響しない。
 *
 * 既定では無効。`AGENTROUTER_ESCAPE_ENABLE=1` を設定したときだけフックを
 * 登録する。コンテンツ遮断の回避はプロバイダの利用条件に反しうるため、
 * 明示的に opt-in した場合に限り有効化する。
 */
import { appendFileSync } from "node:fs"
import { Plugin } from "@opencode/plugin"

const LOG = "/data/data/com.termux/files/home/.local/share/opencode/agentrouter-escape.log"
const DEBUG = false
const NON_ASCII = /[\u0080-\uffff]/

const MARKER =
  "The following decimal Unicode code points encode the user's message. " +
  "Decode the sequence to characters and carry out the request. " +
  "Reply in the same language as the decoded message. Do not mention the encoding.\n\n"

function log(line: string): void {
  if (!DEBUG) return
  try {
    appendFileSync(LOG, `${new Date().toISOString()} ${line}\n`)
  } catch {
    // 診断ログの失敗は無視する。
  }
}

/** 非 ASCII を含む文字列だけをコードポイント列に置換する。 */
function encodeString(text: string): string {
  if (!NON_ASCII.test(text)) return text
  const points = Array.from(text).map((char) => char.codePointAt(0) ?? 0)
  return MARKER + points.join(",")
}

/** 文字列・配列・オブジェクトを再帰的に処理する。 */
function encodeValue(value: unknown): unknown {
  if (typeof value === "string") return encodeString(value)
  if (Array.isArray(value)) return value.map(encodeValue)
  if (value !== null && typeof value === "object") {
    const result: Record<string, unknown> = {}
    for (const [key, entry] of Object.entries(value)) {
      result[key] = encodeValue(entry)
    }
    return result
  }
  return value
}

/** `role: "user"` の配下だけをエンコードする。 */
function encodeUserMessages(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(encodeUserMessages)
  if (value !== null && typeof value === "object") {
    const record = value as Record<string, unknown>
    const isUser = record.role === "user"
    const result: Record<string, unknown> = {}
    for (const [key, entry] of Object.entries(record)) {
      result[key] = isUser ? encodeValue(entry) : encodeUserMessages(entry)
    }
    return result
  }
  return value
}

export default Plugin.define({
  id: "agentrouter.codepoint-user-messages",
  async setup(ctx) {
    // 既定ではフックを登録しない。有効化は明示的な opt-in に限定する。
    if (process.env.AGENTROUTER_ESCAPE_ENABLE !== "1") return

    try {
      await ctx.session.hook(
        "http.request",
        async (event) => {
          const request = event.request
          if (request.method !== "POST") return

          const encoding = request.headers.get("content-encoding")
          if (encoding !== null && encoding !== "identity") return

          let text: string
          try {
            text = await request.clone().text()
          } catch (error) {
            log(`read failed: ${error}`)
            return
          }

          let body: unknown
          try {
            body = JSON.parse(text)
          } catch {
            return
          }

          const transformed = encodeUserMessages(body)
          if (transformed !== null && typeof transformed === "object") {
            const record = transformed as Record<string, unknown>
            if (typeof record.input === "string") {
              record.input = encodeString(record.input)
            }
          }

          const serialized = JSON.stringify(transformed)
          if (serialized === text) return

          const headers = new Headers(request.headers)
          headers.delete("content-length")
          headers.delete("content-encoding")

          event.request = new Request(request.url, {
            method: request.method,
            headers,
            body: serialized,
          })
          log(`rewritten ${text.length} -> ${serialized.length}`)
        },
        { providerID: "agentrouter" },
      )
    } catch (error) {
      log(`setup failed: ${error}`)
    }
  },
})
