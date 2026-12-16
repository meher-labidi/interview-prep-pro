import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { Login } from "../pages/Login";
import { demoUser, jsonResponse, mockApi, renderApp } from "./helpers";

afterEach(() => vi.unstubAllGlobals());

describe("Login page", () => {
  it("shows the server's error message", async () => {
    mockApi({
      "GET /api/auth/me/": () => jsonResponse({ user: null }),
      "POST /api/auth/login/": () => jsonResponse({ detail: "Incorrect username or password.", fields: {} }, 400),
    });
    renderApp(<Login />, { path: "/login", route: "/login" });
    await userEvent.type(await screen.findByLabelText("Username"), "meher");
    await userEvent.type(screen.getByLabelText("Password"), "wrong-password");
    await userEvent.click(screen.getByRole("button", { name: "Log in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect username or password.");
    expect(screen.getByRole("button", { name: "Log in" })).toBeEnabled();
  });

  it("logs in and leaves the page", async () => {
    const { calls } = mockApi({
      "GET /api/auth/me/": () => jsonResponse({ user: null }),
      "POST /api/auth/login/": () => jsonResponse({ user: demoUser }),
    });
    renderApp(<Login />, { path: "/login", route: "/login" });
    await userEvent.type(await screen.findByLabelText("Username"), "meher");
    await userEvent.type(screen.getByLabelText("Password"), "Str0ng-and-long-pass");
    await userEvent.click(screen.getByRole("button", { name: "Log in" }));
    await waitFor(() => expect(screen.getByText("elsewhere")).toBeInTheDocument());
    expect(calls.find((c) => c.method === "POST")?.body).toEqual({ username: "meher", password: "Str0ng-and-long-pass" });
  });

  it("uses the right autocomplete hints so browsers don't mix up fields", async () => {
    mockApi({ "GET /api/auth/me/": () => jsonResponse({ user: null }) });
    renderApp(<Login />, { path: "/login", route: "/login" });
    expect(await screen.findByLabelText("Username")).toHaveAttribute("autocomplete", "username");
    expect(screen.getByLabelText("Password")).toHaveAttribute("autocomplete", "current-password");
  });
});
