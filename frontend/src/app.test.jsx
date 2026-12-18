import { describe, it, expect } from "vitest";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import ReportForm from "./components/ReportForm.jsx";
import ReportDetail from "./components/ReportDetail.jsx";
import ClaimChecker from "./components/ClaimChecker.jsx";
import Search from "./components/Search.jsx";
import Settings from "./components/Settings.jsx";
import { ReportCard, Evidence } from "./components/Report.jsx";
import { ApiFailure, describeError, NOT_VISIBLE, request } from "./api.js";
import { getSession } from "./session.js";
import { FAKE_KEY, errRes, jsonRes, mockFetch, previewBody, report, signIn } from "./helpers.test-util.js";

async function fillAndPreview(user) {
  await user.type(screen.getByLabelText(/^Claim/), "foo.bar exists");
  await user.type(screen.getByLabelText(/^Summary/), "It does not.");
  await user.click(screen.getByRole("button", { name: /preview/i }));
}

describe("report flow", () => {
  it("never calls POST /v1/reports without preview and consent", async () => {
    signIn();
    const f = mockFetch((u) => {
      if (u.pathname === "/v1/consent/preview") return jsonRes(200, previewBody({ claim: "foo.bar exists", summary: "It does not." }));
      return jsonRes(201, { duplicate: false, report: report() });
    });
    const user = userEvent.setup();
    render(<ReportForm />);
    expect(screen.queryByRole("button", { name: /submit report/i })).toBeNull();
    await fillAndPreview(user);
    const submit = await screen.findByRole("button", { name: /submit report/i });
    expect(submit).toBeDisabled();
    await user.click(submit);
    expect(f.mock.calls.some(([u]) => String(u).endsWith("/v1/reports"))).toBe(false);
    await user.click(screen.getByRole("checkbox", { name: /i have read/i }));
    expect(submit).toBeEnabled();
  });

  it("shows exact payload, redactions, private default, then submits once with the token and drops it", async () => {
    signIn();
    const calls = [];
    mockFetch((u, init) => {
      calls.push([u.pathname, init.method, init.body]);
      if (u.pathname === "/v1/consent/preview") return jsonRes(200, previewBody({ claim: "foo.bar exists", summary: "It does not." }));
      return jsonRes(201, { duplicate: false, report: report() });
    });
    const user = userEvent.setup();
    render(<ReportForm />);
    await fillAndPreview(user);
    expect(await screen.findByTestId("payload")).toHaveTextContent('"claim": "foo.bar exists"');
    expect(screen.getByTestId("preview")).toHaveTextContent("Visibility: private");
    expect(screen.getByTestId("preview")).toHaveTextContent("email: 1");
    expect(screen.getByTestId("preview")).toHaveTextContent(/not checked by Radar/i);
    await user.click(screen.getByRole("checkbox", { name: /i have read/i }));
    await user.click(screen.getByRole("button", { name: /submit report/i }));
    await screen.findByTestId("result");
    const post = calls.find(([p]) => p === "/v1/reports");
    const sent = JSON.parse(post[2]);
    expect(sent.consent_token).toBe("tok_abc123");
    expect(sent.payload.claim).toBe("foo.bar exists");
    expect(screen.queryByTestId("preview")).toBeNull(); // token dropped
    expect(screen.queryByRole("button", { name: /submit report/i })).toBeNull();
  });

  it("maps a consent_used 403 and requires a new preview", async () => {
    signIn();
    mockFetch((u) =>
      u.pathname === "/v1/consent/preview" ? jsonRes(200, previewBody({ claim: "c", summary: "s" })) : errRes(403, "consent_used"),
    );
    const user = userEvent.setup();
    render(<ReportForm />);
    await fillAndPreview(user);
    await user.click(await screen.findByRole("checkbox", { name: /i have read/i }));
    await user.click(screen.getByRole("button", { name: /submit report/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/already used.*Preview again/i);
    expect(screen.queryByRole("button", { name: /submit report/i })).toBeNull();
  });

  it("an edit voids the preview", async () => {
    signIn();
    mockFetch(() => jsonRes(200, previewBody({ claim: "c", summary: "s" })));
    const user = userEvent.setup();
    render(<ReportForm />);
    await fillAndPreview(user);
    await screen.findByTestId("preview");
    await user.type(screen.getByLabelText(/^Claim/), "x");
    expect(screen.queryByTestId("preview")).toBeNull();
  });

  it("does not offer CONFIRMED_HALLUCINATION as an AI verdict", () => {
    signIn();
    render(<ReportForm />);
    expect(screen.queryByRole("option", { name: "CONFIRMED_HALLUCINATION" })).toBeNull();
  });
});

describe("key handling", () => {
  it("keeps the key out of localStorage and out of URLs", async () => {
    const f = mockFetch(() => jsonRes(200, { items: [], total: 0, limit: 20, offset: 0 }));
    const user = userEvent.setup();
    render(<Settings />);
    await user.type(screen.getByLabelText(/API key/), FAKE_KEY);
    await user.click(screen.getByRole("button", { name: "Save" }));
    expect(getSession().apiKey).toBe(FAKE_KEY);
    expect(JSON.stringify({ ...localStorage })).not.toContain(FAKE_KEY);
    expect(JSON.stringify({ ...sessionStorage })).not.toContain(FAKE_KEY);
    await request("/v1/reports", { query: { q: "x" } });
    const [url, init] = f.mock.calls[0];
    expect(String(url)).not.toContain(FAKE_KEY);
    expect(init.headers.Authorization).toBe(`Bearer ${FAKE_KEY}`);
  });

  it("uses sessionStorage only when the user opts in", async () => {
    const user = userEvent.setup();
    render(<Settings />);
    await user.type(screen.getByLabelText(/API key/), FAKE_KEY);
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: "Save" }));
    expect(sessionStorage.length).toBe(1);
    expect(localStorage.length).toBe(0);
  });

  it("warns about a non-https remote URL", async () => {
    const user = userEvent.setup();
    render(<Settings />);
    const url = screen.getByLabelText(/Backend URL/);
    await user.clear(url);
    await user.type(url, "http://example.com");
    expect(screen.getByText(/not https/i)).toBeInTheDocument();
  });

  it("does not call the backend without a key", async () => {
    const f = mockFetch(() => jsonRes(200, {}));
    await expect(request("/v1/reports")).rejects.toBeInstanceOf(ApiFailure);
    expect(f).not.toHaveBeenCalled();
  });
});

describe("display", () => {
  it("shows moderation status and AI estimate in separate blocks", () => {
    render(<ReportCard report={report({ moderation_status: "VERIFIED", human_verified: true, ai_verdict: "POTENTIAL_HALLUCINATION" })} onOpen={() => {}} />);
    const mod = screen.getByTestId("moderation-block");
    const ai = screen.getByTestId("ai-block");
    expect(mod).toHaveTextContent("VERIFIED");
    expect(mod).toHaveTextContent("Human verified: yes");
    expect(mod).not.toHaveTextContent("POTENTIAL_HALLUCINATION");
    expect(ai).toHaveTextContent("AI estimate, not proof");
    expect(ai).toHaveTextContent("POTENTIAL_HALLUCINATION");
    expect(ai).not.toHaveTextContent("Human verified");
  });

  it("renders community text as plain text", () => {
    const evil = '<img src=x onerror="alert(1)"><script>alert(1)</script>';
    const { container } = render(<ReportCard report={report({ claim: evil })} onOpen={() => {}} />);
    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("script")).toBeNull();
    expect(container).toHaveTextContent(evil);
  });

  it("links only https evidence, with noopener noreferrer", () => {
    render(<Evidence items={[
      { url: "https://docs.example.org/a", domain: "docs.example.org", kind: "docs", note: null },
      { url: "javascript:alert(1)", domain: "", kind: "docs", note: null },
    ]} />);
    const links = screen.getAllByRole("link");
    expect(links).toHaveLength(1);
    expect(links[0]).toHaveAttribute("rel", "noopener noreferrer");
    expect(links[0].getAttribute("href")).toMatch(/^https:/);
  });

  it("shows a 404 as not found or not visible", async () => {
    signIn();
    mockFetch(() => errRes(404, "not_found"));
    render(<ReportDetail id="abc" />);
    expect(await screen.findByRole("alert")).toHaveTextContent(NOT_VISIBLE);
  });
});

describe("claim lookup", () => {
  it("says no match is not proof of falsehood and decides nothing", async () => {
    signIn();
    mockFetch(() => jsonRes(200, { items: [], total: 0, limit: 20, offset: 0 }));
    const user = userEvent.setup();
    render(<ClaimChecker onOpen={() => {}} />);
    expect(screen.getByText(/does not decide if a claim is true/i)).toBeInTheDocument();
    await user.type(screen.getByLabelText(/Claim or keywords/), "foo.bar");
    await user.click(screen.getByRole("button", { name: /look up/i }));
    const t = await screen.findByTestId("no-match");
    expect(t).toHaveTextContent("INSUFFICIENT_EVIDENCE");
    expect(t).toHaveTextContent("No report does not mean the claim is false");
  });

  it("lists matches with their moderator status", async () => {
    signIn();
    mockFetch(() => jsonRes(200, { items: [report()], total: 1, limit: 20, offset: 0 }));
    const user = userEvent.setup();
    render(<ClaimChecker onOpen={() => {}} />);
    await user.type(screen.getByLabelText(/Claim or keywords/), "foo");
    await user.click(screen.getByRole("button", { name: /look up/i }));
    expect(await screen.findByTestId("moderation-block")).toHaveTextContent("PENDING");
  });
});

describe("search", () => {
  it("sends filters and pages with offset", async () => {
    signIn();
    const f = mockFetch(() => jsonRes(200, { items: [report()], total: 45, limit: 20, offset: 0 }));
    const user = userEvent.setup();
    render(<Search onOpen={() => {}} />);
    await user.type(screen.getByLabelText("Library"), "foo");
    await user.selectOptions(screen.getByLabelText(/Moderator status/), "VERIFIED");
    await user.click(screen.getByRole("button", { name: "Search" }));
    await screen.findByText(/45 report/);
    const u1 = new URL(f.mock.calls[0][0]);
    expect(u1.searchParams.get("library")).toBe("foo");
    expect(u1.searchParams.get("moderation_status")).toBe("VERIFIED");
    await user.click(screen.getByRole("button", { name: "Next" }));
    await waitFor(() => expect(f).toHaveBeenCalledTimes(2));
    expect(new URL(f.mock.calls[1][0]).searchParams.get("offset")).toBe("20");
  });
});

describe("error mapping", () => {
  const e = (status, code, extra) => new ApiFailure({ status, code, ...extra });
  it("maps each status", () => {
    expect(describeError(new ApiFailure({ network: true }))).toMatch(/Cannot reach the backend/);
    expect(describeError(e(401, "unauthorized"))).toMatch(/did not accept your API key/);
    expect(describeError(e(403, "consent_expired"))).toMatch(/expired.*Preview again/);
    expect(describeError(e(403, "consent_mismatch"))).toMatch(/changed after the preview/);
    expect(describeError(e(404, "not_found"))).toBe(NOT_VISIBLE);
    expect(describeError(e(409, "conflict"))).toMatch(/Conflict/);
    expect(describeError(e(422, "validation_error", { details: [{ loc: ["body", "draft", "claim"], msg: "too long" }] }))).toMatch(/draft.claim: too long/);
    expect(describeError(e(429, "rate_limited", { retryAfter: "30" }))).toMatch(/30 seconds/);
    expect(describeError(e(503, "busy"), "submit")).toMatch(/may or may not have been stored/);
  });

  it("reads the error shape and Retry-After from a real response", async () => {
    signIn();
    mockFetch(() => errRes(429, "rate_limited", {}, { "Retry-After": "12" }));
    await expect(request("/v1/reports")).rejects.toMatchObject({ status: 429, retryAfter: "12" });
  });

  it("turns a fetch failure into a network error", async () => {
    signIn();
    mockFetch(() => { throw new TypeError("fail"); });
    await expect(request("/v1/reports")).rejects.toMatchObject({ network: true });
  });
});
