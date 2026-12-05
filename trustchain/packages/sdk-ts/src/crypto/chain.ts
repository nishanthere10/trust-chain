import { createHmac, timingSafeEqual } from "node:crypto";
import type { ChainVerification } from "../types.js";

export const GENESIS = "0".repeat(64);
export const AGENT_ANCHOR_ID = "__agent_head__";

/**
 * Canonical JSON serialization matching Python's
 * `json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)`.
 */
export function canonicalJson(value: unknown): string {
  if (value === null) return "null";
  if (typeof value === "boolean" || typeof value === "number") {
    if (typeof value === "number" && !Number.isFinite(value)) {
      throw new Error("Canonical JSON does not allow NaN or Infinity");
    }
    return JSON.stringify(value);
  }
  if (typeof value === "string") {
    return JSON.stringify(value);
  }
  if (Array.isArray(value)) {
    return "[" + value.map((item) => canonicalJson(item === undefined ? null : item)).join(",") + "]";
  }
  if (typeof value === "object") {
    const record = value as Record<string, unknown>;
    const keys = Object.keys(record)
      .filter((k) => record[k] !== undefined)
      .sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
    const parts = keys.map((k) => `${JSON.stringify(k)}:${canonicalJson(record[k])}`);
    return "{" + parts.join(",") + "}";
  }
  return JSON.stringify(String(value));
}

export function parseHmacKey(rawKey?: string): Buffer {
  const hex = (rawKey ?? process.env.TRUSTCHAIN_HMAC_KEY ?? "").trim();
  if (!hex) {
    throw new Error("TRUSTCHAIN_HMAC_KEY is not set");
  }
  if (!/^[0-9a-fA-F]+$/.test(hex) || hex.length % 2 !== 0) {
    throw new Error("TRUSTCHAIN_HMAC_KEY must be hexadecimal");
  }
  const buf = Buffer.from(hex, "hex");
  if (buf.length < 16) {
    throw new Error("TRUSTCHAIN_HMAC_KEY must be at least 16 bytes");
  }
  return buf;
}

export function signBlock(key: Buffer, prevHash: string, payloadBytes: string | Buffer): string {
  const payloadBuf = typeof payloadBytes === "string" ? Buffer.from(payloadBytes, "utf8") : payloadBytes;
  const message = Buffer.concat([Buffer.from(prevHash, "ascii"), Buffer.from("\n", "ascii"), payloadBuf]);
  return createHmac("sha256", key).update(message).digest("hex");
}

export function anchorValue(key: Buffer, headHash: string): string {
  return createHmac("sha256", key).update(Buffer.from(`HEAD:${headHash}`, "ascii")).digest("hex");
}

function safeHexEqual(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  return timingSafeEqual(Buffer.from(a, "utf8"), Buffer.from(b, "utf8"));
}

export interface SignedChainBlock {
  step_id: string;
  run_id: string;
  seq: number;
  payload_json: string;
  prev_hash: string;
  hmac_sha256: string;
}

export function verifyChain(
  blocks: SignedChainBlock[],
  anchorHmac: string | null,
  key: Buffer,
  targetRunId?: string,
): ChainVerification {
  const ordered = [...blocks].sort((a, b) => a.seq - b.seq);
  let expectedPrev = GENESIS;
  let expectedSeq = 1;
  let headHash = GENESIS;
  let targetFound = !targetRunId;

  for (const row of ordered) {
    if (targetRunId && row.run_id === targetRunId) {
      targetFound = true;
    }
    if (row.seq !== expectedSeq) {
      return {
        verified: false,
        blocks_checked: expectedSeq - 1,
        broken_at: row.step_id,
        reason: "seq_gap",
      };
    }
    if (row.prev_hash !== expectedPrev) {
      return {
        verified: false,
        blocks_checked: row.seq - 1,
        broken_at: row.step_id,
        reason: "prev_hash_mismatch",
      };
    }
    const expectedHmac = signBlock(key, row.prev_hash, row.payload_json);
    if (!safeHexEqual(row.hmac_sha256, expectedHmac)) {
      return {
        verified: false,
        blocks_checked: row.seq - 1,
        broken_at: row.step_id,
        reason: "hmac_mismatch",
      };
    }
    expectedPrev = row.hmac_sha256;
    headHash = row.hmac_sha256;
    expectedSeq += 1;
  }

  if (ordered.length > 0) {
    const expectedAnchor = anchorValue(key, headHash);
    if (!anchorHmac || !safeHexEqual(anchorHmac, expectedAnchor)) {
      return {
        verified: false,
        blocks_checked: ordered.length,
        broken_at: AGENT_ANCHOR_ID,
        reason: "head_truncated",
      };
    }
  }

  return {
    verified: true,
    blocks_checked: ordered.length,
    broken_at: null,
    reason: targetFound ? "ok" : "run_has_no_steps",
  };
}
