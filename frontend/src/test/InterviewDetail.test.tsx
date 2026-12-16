import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import type { InterviewDetail as Interview } from "../api/types";
import { InterviewDetail } from "../pages/InterviewDetail";
import { demoUser, jsonResponse, mockApi, renderApp } from "./helpers";

afterEach(() => vi.unstubAllGlobals());

const base: Interview = {
  id: 7,
  job_title: "Python Developer",
  company: "Acme",
  status: "active",
  used_demo: false,
  created_at: "2026-12-01T10:00:00Z",
  answered_count: 0,
  total_questions: 2,
  average_score: null,
  location: "",
  interviewer: "",
  summary: "",
  company_research: "",
  interviewer_research: "",
  turns: [],
  current: { position: 1, question: "Tell me about yourself?" },
  track: [
    { position: 1, answered: false, score: null },
    { position: 2, answered: false, score: null },
  ],
};

const afterFirst: Interview = {
  ...base,
  answered_count: 1,
  average_score: 7,
  turns: [{ position: 1, question: "Tell me about yourself?", answer: "I build APIs.", feedback: "Add a metric.", score: 7 }],
  current: { position: 2, question: "Why this company?" },
  track: [
    { position: 1, answered: true, score: 7 },
    { position: 2, answered: false, score: null },
  ],
};

function setup(routes: Parameters<typeof mockApi>[0]) {
  return mockApi({ "GET /api/auth/me/": () => jsonResponse({ user: demoUser }), ...routes });
}

const open = () => renderApp(<InterviewDetail />, { path: "/interviews/:id", route: "/interviews/7" });

describe("Interview page", () => {
  it("shows the current question, then feedback and the next question after an answer", async () => {
    const { calls } = setup({
      "GET /api/interviews/7/": () => jsonResponse(base),
      "POST /api/interviews/7/answer/": () => jsonResponse(afterFirst),
    });
    open();
    expect(await screen.findByText("Tell me about yourself?")).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Your answer"), "I build APIs.");
    await userEvent.click(screen.getByRole("button", { name: "Send answer" }));
    expect(await screen.findByText("Add a metric.")).toBeInTheDocument();
    expect(screen.getByText("7/10")).toBeInTheDocument();
    expect(screen.getByText("Why this company?")).toBeInTheDocument();
    expect(screen.getByLabelText("Your answer")).toHaveValue("");
    expect(calls.find((c) => c.url.endsWith("/answer/"))?.body).toEqual({ answer: "I build APIs." });
  });

  it("keeps the typed answer and shows the error when the AI call fails", async () => {
    setup({
      "GET /api/interviews/7/": () => jsonResponse(base),
      "POST /api/interviews/7/answer/": () => jsonResponse({ detail: "Your AI provider's rate limit was reached.", fields: {} }, 502),
    });
    open();
    await userEvent.type(await screen.findByLabelText("Your answer"), "My careful answer");
    await userEvent.click(screen.getByRole("button", { name: "Send answer" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("rate limit was reached");
    expect(screen.getByLabelText("Your answer")).toHaveValue("My careful answer");
    expect(screen.getByRole("button", { name: "Send answer" })).toBeEnabled();
  });

  it("refuses very short answers without calling the server", async () => {
    const { calls } = setup({ "GET /api/interviews/7/": () => jsonResponse(base) });
    open();
    await userEvent.type(await screen.findByLabelText("Your answer"), "no");
    await userEvent.click(screen.getByRole("button", { name: "Send answer" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Write a longer answer");
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("asks for the report automatically after the last answer", async () => {
    const lastAnswered: Interview = { ...afterFirst, answered_count: 2, current: null, track: afterFirst.track.map((t) => ({ ...t, answered: true, score: 8 })) };
    const finished: Interview = { ...lastAnswered, status: "finished", summary: "Overall: strong." };
    setup({
      "GET /api/interviews/7/": () => jsonResponse({ ...afterFirst }),
      "POST /api/interviews/7/answer/": () => jsonResponse(lastAnswered),
      "POST /api/interviews/7/finish/": () => jsonResponse(finished),
    });
    open();
    await userEvent.type(await screen.findByLabelText("Your answer"), "Because the mission matches my skills.");
    await userEvent.click(screen.getByRole("button", { name: "Send answer" }));
    expect(await screen.findByText("Overall: strong.")).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByLabelText("Your answer")).not.toBeInTheDocument());
  });

  it("renders user-provided text as text, never as HTML", async () => {
    const hostile: Interview = {
      ...afterFirst,
      job_title: "<img src=x onerror=alert(1)>",
      turns: [{ ...afterFirst.turns[0], answer: "<script>alert(1)</script>" }],
    };
    setup({ "GET /api/interviews/7/": () => jsonResponse(hostile) });
    const { container } = open();
    expect(await screen.findByText("<script>alert(1)</script>")).toBeInTheDocument();
    expect(container.querySelector("script")).toBeNull();
    expect(container.querySelector("img")).toBeNull();
  });

  it("shows a friendly page when the interview does not exist", async () => {
    setup({ "GET /api/interviews/7/": () => jsonResponse({ detail: "Not found.", fields: {} }, 404) });
    open();
    expect(await screen.findByText("Interview not found")).toBeInTheDocument();
  });
});
