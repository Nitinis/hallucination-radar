import { describe, it, expect, vi } from "vitest";
import { render, screen, waitFor, act } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import ReportForm from "./components/ReportForm.jsx";
import ReportDetail from "./components/ReportDetail.jsx";
import Search from "./components/Search.jsx";
import Settings from "./components/Settings.jsx";
import { Evidence } from "./components/Report.jsx";
import { describeError, request, ApiFailure } from "./api.js";
import { getSession, setSession, resetSession, normalizeBaseUrl, isSafeForKey } from "./session.js";
import { connectSrc } from "../csp.js";
import { FAKE_KEY, errRes, jsonRes, mockFetch, previewBody, report, signIn } from "./helpers.test-util.js";

const page = (items, total = items.length) => jsonRes(200, { items, total, limit: 20, offset: 0 });

async function fill(user, claim = "foo", summary = "bar") {
  await user.type(screen.getByLabelText(/^Claim/), claim);
  await user.type(screen.getByLabelText(/^Summary/), summary);
}

describe("L1: the key is not sent to plain http on another host", () => {
  it("refuses before fetch", async () => {
    const f = mockFetch(() => jsonRes(200, {}));
    setSession({ baseUrl: "http://example.com", apiKey: FAKE_KEY, remember: false });
    await expect(request("/v1/reports")).rejects.toMatchObject({ code: "unsafe_url" });
    expect(f).not.toHaveBeenCalled();
    expect(describeError(new ApiFailure({ code: "unsafe_url" }))).toMatch(/Use https/);
  });
  it("allows https and loopback http", () => {
    expect(isSafeForKey("https://api.example.org")).toBe(true);
    expect(isSafeForKey("http://127.0.0.1:8000")).toBe(true);
    expect(isSafeForKey("http://localhost:8000")).toBe(true);
    expect(isSafeForKey("http://[::1]:8000")).toBe(true);
    expect(isSafeForKey("http://example.com")).toBe(false);
    expect(isSafeForKey("http://127.0.0.1.example.com")).toBe(false);
  });
});

describe("L2: base URL normalisation", () => {
  it("accepts http(s) and trims", () => {
    expect(normalizeBaseUrl(" https://h.example/api/// ").url).toBe("https://h.example/api");
  });
  it.each(["not a url", "javascript:alert(1)", "file:///etc/passwd", "https://u:p@h.example", "https://h/x?a=1", "https://h/#x"])(
    "rejects %s",
    (u) => expect(normalizeBaseUrl(u).error).toBeTruthy(),
  );
  it("Save refuses an invalid URL and keeps the old one", async () => {
    const user = userEvent.setup();
    render(<Settings />);
    const url = screen.getByLabelText(/Backend URL/);
    await user.clear(url);
    await user.type(url, "https://u:p@h.example");
    await user.click(screen.getByRole("button", { name: "Save" }));
    expect(screen.getByRole("status")).toHaveTextContent(/user name or password/);
    expect(getSession().baseUrl).not.toContain("h.example");
  });
  it("uses the saved URL for requests", async () => {
    const f = mockFetch(() => jsonRes(200, {}));
    setSession({ baseUrl: "https://h.example/api/", apiKey: FAKE_KEY, remember: false });
    await request("/v1/reports", { query: { q: "a b&c" } });
    expect(String(f.mock.calls[0][0])).toBe("https://h.example/api/v1/reports?q=a+b%26c");
  });
});

describe("L3: resetSession clears sessionStorage", () => {
  it("removes the stored key", () => {
    setSession({ baseUrl: "http://127.0.0.1:8000", apiKey: FAKE_KEY, remember: true });
    expect(sessionStorage.length).toBe(1);
    resetSession();
    expect(sessionStorage.length).toBe(0);
    expect(getSession().apiKey).toBe("");
  });
});

describe("report form safety", () => {
  it("F1: a preview that arrives after an edit is never shown", async () => {
    signIn();
    let release;
    mockFetch(() => new Promise((r) => { release = () => r(jsonRes(200, previewBody({ claim: "old", summary: "bar" }))); }));
    const user = userEvent.setup();
    render(<ReportForm />);
    await fill(user, "old");
    await user.click(screen.getByRole("button", { name: /preview/i }));
    await user.type(screen.getByLabelText(/^Claim/), "NEW");
    await act(async () => release());
    await waitFor(() => expect(screen.getByRole("button", { name: /preview/i })).toBeEnabled());
    expect(screen.queryByTestId("preview")).toBeNull();
    expect(screen.queryByRole("button", { name: /submit report/i })).toBeNull();
  });

  it("F3: a claim of only spaces is stopped before the backend", async () => {
    signIn();
    const f = mockFetch(() => jsonRes(200, previewBody({})));
    const user = userEvent.setup();
    render(<ReportForm />);
    await fill(user, "   ", "bar");
    await user.click(screen.getByRole("button", { name: /preview/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/must not be empty/);
    expect(f).not.toHaveBeenCalled();
  });

  it("the token is dropped when it expires", async () => {
    signIn();
    mockFetch(() => jsonRes(200, previewBody({ claim: "foo", summary: "bar" }, { expires_at: new Date(Date.now() + 300).toISOString() })));
    const user = userEvent.setup();
    render(<ReportForm />);
    await fill(user);
    await user.click(screen.getByRole("button", { name: /preview/i }));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent(/expired/), { timeout: 3000 });
    expect(screen.queryByTestId("preview")).toBeNull();
  });

  it("F8: a token with no valid expiry is dropped at once", async () => {
    signIn();
    mockFetch(() => jsonRes(200, previewBody({ claim: "foo", summary: "bar" }, { expires_at: "nonsense" })));
    const user = userEvent.setup();
    render(<ReportForm />);
    await fill(user);
    await user.click(screen.getByRole("button", { name: /preview/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/no valid expiry/);
    expect(screen.queryByTestId("preview")).toBeNull();
  });

  it("a preview alone makes no POST /v1/reports, and the sent payload equals the previewed one", async () => {
    signIn();
    const body = previewBody({ claim: "foo", summary: "bar", library: "x" });
    const calls = [];
    mockFetch((u, init) => {
      calls.push([u.pathname, init.body]);
      return u.pathname === "/v1/consent/preview" ? jsonRes(200, body) : jsonRes(201, { duplicate: false, report: report() });
    });
    const user = userEvent.setup();
    render(<ReportForm />);
    await fill(user);
    await user.click(screen.getByRole("button", { name: /preview/i }));
    await screen.findByTestId("preview");
    expect(calls.map((c) => c[0])).toEqual(["/v1/consent/preview"]);
    await user.click(screen.getByRole("checkbox", { name: /i have read/i }));
    await user.click(screen.getByRole("button", { name: /submit report/i }));
    await screen.findByTestId("result");
    expect(JSON.parse(calls[1][1])).toEqual({ consent_token: body.consent_token, payload: body.payload });
  });

  it("a double click on Submit sends one POST", async () => {
    signIn();
    let posts = 0;
    mockFetch((u) => {
      if (u.pathname === "/v1/consent/preview") return jsonRes(200, previewBody({ claim: "foo", summary: "bar" }));
      posts += 1;
      return jsonRes(201, { duplicate: false, report: report() });
    });
    const user = userEvent.setup();
    render(<ReportForm />);
    await fill(user);
    await user.click(screen.getByRole("button", { name: /preview/i }));
    await user.click(await screen.findByRole("checkbox", { name: /i have read/i }));
    await user.dblClick(screen.getByRole("button", { name: /submit report/i }));
    await screen.findByTestId("result");
    expect(posts).toBe(1);
  });

  it("a 503 on submit says it may be stored, and the 401 text shows through the UI", async () => {
    signIn();
    const codes = [errRes(503, "busy"), errRes(401, "unauthorized")];
    mockFetch((u) => (u.pathname === "/v1/consent/preview" ? jsonRes(200, previewBody({ claim: "foo", summary: "bar" })) : codes.shift()));
    const user = userEvent.setup();
    render(<ReportForm />);
    await fill(user);
    await user.click(screen.getByRole("button", { name: /preview/i }));
    await user.click(await screen.findByRole("checkbox", { name: /i have read/i }));
    await user.click(screen.getByRole("button", { name: /submit report/i }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/may or may not have been stored/);
    await user.click(screen.getByRole("button", { name: /preview/i }));
    await user.click(await screen.findByRole("checkbox", { name: /i have read/i }));
    await user.click(screen.getByRole("button", { name: /submit report/i }));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent(/did not accept your API key/));
  });
});

describe("search paging", () => {
  it("F2: Next keeps the filters of the search that made the page", async () => {
    signIn();
    const f = mockFetch(() => page([report()], 45));
    const user = userEvent.setup();
    render(<Search onOpen={() => {}} />);
    await user.type(screen.getByLabelText("Library"), "foo");
    await user.click(screen.getByRole("button", { name: "Search" }));
    await screen.findByText(/45 report/);
    await user.type(screen.getByLabelText("Library"), "zzz");
    await user.click(screen.getByRole("button", { name: "Next" }));
    await waitFor(() => expect(f).toHaveBeenCalledTimes(2));
    const u = new URL(f.mock.calls[1][0]);
    expect(u.searchParams.get("library")).toBe("foo");
    expect(u.searchParams.get("offset")).toBe("20");
  });

  it("sends all filters, handles Previous and disables Next on the last page", async () => {
    signIn();
    const f = mockFetch(() => page([report()], 25));
    const user = userEvent.setup();
    render(<Search onOpen={() => {}} />);
    await user.type(screen.getByLabelText("Text"), "q1");
    await user.type(screen.getByLabelText("Language"), "python");
    await user.type(screen.getByLabelText("Version"), "2.0");
    await user.selectOptions(screen.getByLabelText(/AI verdict/), "INSUFFICIENT_EVIDENCE");
    await user.click(screen.getByRole("button", { name: "Search" }));
    await screen.findByText(/25 report/);
    const p = new URL(f.mock.calls[0][0]).searchParams;
    expect([p.get("q"), p.get("language"), p.get("version"), p.get("ai_verdict")]).toEqual(["q1", "python", "2.0", "INSUFFICIENT_EVIDENCE"]);
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Next" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Next" })).toBeDisabled());
    await user.click(screen.getByRole("button", { name: "Previous" }));
    await waitFor(() => expect(f).toHaveBeenCalledTimes(3));
    expect(new URL(f.mock.calls[2][0]).searchParams.get("offset")).toBe("0");
  });

  it("My reports calls /v1/reports/mine", async () => {
    signIn();
    const f = mockFetch(() => page([report({ is_mine: true })]));
    const user = userEvent.setup();
    render(<Search mine onOpen={() => {}} />);
    await user.click(screen.getByRole("button", { name: "Load" }));
    await screen.findByText(/1 report/);
    expect(new URL(f.mock.calls[0][0]).pathname).toBe("/v1/reports/mine");
  });
});

describe("detail", () => {
  it("shows the report with separate blocks and lets the owner withdraw", async () => {
    signIn();
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const f = mockFetch((u, init) =>
      init.method === "DELETE" ? jsonRes(200, report({ is_mine: true, withdrawn_at: "2026-12-10T01:00:00Z", claim: "[withdrawn]" })) : jsonRes(200, report({ is_mine: true })),
    );
    const user = userEvent.setup();
    render(<ReportDetail id="r1" />);
    expect(await screen.findByTestId("moderation-block")).toBeInTheDocument();
    expect(screen.getByTestId("ai-block")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /withdraw/i }));
    expect(await screen.findByRole("status")).toHaveTextContent("Withdrawn");
    expect(f.mock.calls[1][1].method).toBe("DELETE");
    expect(screen.queryByRole("button", { name: /withdraw/i })).toBeNull();
  });
  it("does not withdraw when the user cancels", async () => {
    signIn();
    vi.spyOn(window, "confirm").mockReturnValue(false);
    const f = mockFetch(() => jsonRes(200, report({ is_mine: true })));
    const user = userEvent.setup();
    render(<ReportDetail id="r1" />);
    await user.click(await screen.findByRole("button", { name: /withdraw/i }));
    expect(f).toHaveBeenCalledTimes(1);
  });
  it("I4: the link label is the real host of the https link, not the server's domain", () => {
    render(<Evidence items={[{ url: "https://evil.example/x", domain: "docs.python.org", kind: "docs", note: null }]} />);
    expect(screen.getByRole("link")).toHaveTextContent("evil.example");
    expect(screen.getByRole("link")).not.toHaveTextContent("python");
  });
});

describe("more error texts", () => {
  const e = (status, code, extra) => new ApiFailure({ status, code, ...extra });
  it("maps the rest", () => {
    expect(describeError(e(413, "payload_too_large"))).toMatch(/too large/);
    expect(describeError(e(403, "forbidden"))).toMatch(/not allowed/);
    expect(describeError(e(403, "consent_required"))).toMatch(/token is required/);
    expect(describeError(e(403, "consent_invalid"))).toMatch(/not valid/);
    expect(describeError(e(409, "report_withdrawn"))).toMatch(/withdrawn/);
    expect(describeError(e(500, "internal_error"))).toBe("The backend returned an error (500).");
    expect(describeError(e(503, "busy"), "list")).toMatch(/busy/);
    expect(describeError(new ApiFailure({ code: "bad_url" }))).toMatch(/not valid/);
  });
});

describe("M1: CSP connect-src", () => {
  it("is 'self' plus the local backends by default, never *", () => {
    expect(connectSrc("")).toBe("'self' http://127.0.0.1:8000 http://localhost:8000");
    expect(connectSrc(undefined)).not.toContain("*");
  });
  it("adds the one origin from VITE_HALRADAR_API_URL", () => {
    expect(connectSrc("https://api.example.org/v1/")).toBe("'self' http://127.0.0.1:8000 http://localhost:8000 https://api.example.org");
    expect(connectSrc("http://127.0.0.1:8000")).toBe("'self' http://127.0.0.1:8000 http://localhost:8000");
  });
  it("refuses a bad value and the page has no wildcard", async () => {
    expect(() => connectSrc("not a url")).toThrow();
    expect(() => connectSrc("ftp://x.example")).toThrow();
    const { readFileSync } = await import("node:fs");
    expect(readFileSync("index.html", "utf8")).toContain("connect-src __CONNECT_SRC__");
  });
});
