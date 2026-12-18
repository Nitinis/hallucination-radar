import "@testing-library/jest-dom/vitest";
import { afterEach } from "vitest";
import { cleanup } from "@testing-library/react";
import { resetSession } from "./session.js";

afterEach(() => {
  cleanup();
  resetSession();
  localStorage.clear();
  sessionStorage.clear();
});
