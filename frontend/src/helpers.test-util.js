import { vi } from "vitest";
import { setSession } from "./session.js";

export function jsonRes(status, body, headers = {}) {
  return new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json", ...headers } });
}

export function errRes(status, code, extra = {}, headers = {}) {
  return jsonRes(status, { error: { code, message: "x", ...extra } }, headers);
}

// Fake keys are built by concatenation so no scannable key sits in the repo.
export const FAKE_KEY = "hr_" + "test" + "_" + "not-a-real-key";

export function signIn() {
  setSession({ baseUrl: "http://127.0.0.1:8000", apiKey: FAKE_KEY, remember: false });
}

export function mockFetch(handler) {
  const f = vi.fn(async (url, init) => handler(new URL(url), init || {}));
  globalThis.fetch = f;
  return f;
}

export function report(over = {}) {
  return {
    id: "r1", visibility: "public", moderation_status: "PENDING", human_verified: false,
    ai_verdict: "POTENTIAL_HALLUCINATION", ai_confidence: 0.9, ai_confidence_label: "AI-estimated, not proof",
    claim: "foo.bar() exists", wrong_fact: null, correct_fact: null, summary: "It does not.",
    library: "foo", language: "python", library_version: "1.0", tool_name: null, model_name: null,
    evidence: [], duplicate_count: 0, redaction_count: 0, is_mine: false,
    created_at: "2026-12-10T00:00:00Z", updated_at: "2026-12-10T00:00:00Z", withdrawn_at: null, ...over,
  };
}

export function previewBody(payload, over = {}) {
  return {
    payload: { visibility: "private", ai_verdict: "INSUFFICIENT_EVIDENCE", evidence: [], ...payload },
    payload_hash: "h", redactions: { total: 1, by_type: { email: 1 } },
    consent_token: "tok" + "_abc123", expires_at: new Date(Date.now() + 600000).toISOString(), ...over,
  };
}
