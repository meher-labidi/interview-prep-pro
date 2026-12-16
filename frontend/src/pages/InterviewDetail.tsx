import { ArrowRight, Check, ClipboardList, Clock3, Search, Trash2, Trophy, UserRound } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { api, ApiError } from "../api/client";
import type { InterviewDetail as Interview, Turn } from "../api/types";
import { Alert } from "../components/Alert";
import { ProgressTrack } from "../components/ProgressTrack";
import { ScoreBadge } from "../components/ScoreBadge";
import { useApi } from "../hooks/useApi";
import { useTitle } from "../hooks/useTitle";

const MAX_ANSWER = 4000;

type Busy = "idle" | "answering" | "finishing";

function Detail({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="detail-line">
      <span>{label}</span>
      <b>{children}</b>
    </div>
  );
}

function TurnReview({ turn }: { turn: Turn }) {
  return (
    <article className="review-item">
      <div className="review-heading">
        <b>
          Q{turn.position}. {turn.question}
        </b>
        <ScoreBadge score={turn.score} />
      </div>
      <p className="review-answer pre">{turn.answer}</p>
      <p className="review-feedback pre">{turn.feedback}</p>
    </article>
  );
}

export function InterviewDetail() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { data: interview, error, loading, reload, setData } = useApi<Interview>(`/api/interviews/${id}/`);
  const [answer, setAnswer] = useState("");
  const [busy, setBusy] = useState<Busy>("idle");
  const [actionError, setActionError] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const currentPosition = interview?.current?.position;
  useTitle(interview?.job_title ?? "Interview");

  // Put the cursor in the answer box whenever a new question appears.
  useEffect(() => {
    if (currentPosition) textareaRef.current?.focus();
  }, [currentPosition]);

  if (loading && !interview) return <p className="loading" role="status">Loading…</p>;
  if (error?.status === 404) {
    return (
      <section className="empty">
        <h1>Interview not found</h1>
        <p>It may have been deleted.</p>
        <Link className="btn" to="/interviews">
          Back to your interviews
        </Link>
      </section>
    );
  }
  if (error || !interview) {
    return (
      <>
        <Alert kind="error">{error?.message ?? "Something went wrong."}</Alert>
        <button className="btn btn-ghost" type="button" onClick={reload}>
          Try again
        </button>
      </>
    );
  }

  const finished = interview.status === "finished";
  const allAnswered = !interview.current;
  const total = interview.total_questions;
  const progress = total ? (100 * interview.answered_count) / total : 0;
  // Newest first, so the latest feedback is always at the top of the history.
  const history = [...interview.turns].reverse();
  const latest = history[0];
  const earlier = history.slice(1);

  async function finish() {
    setBusy("finishing");
    setActionError("");
    try {
      setData(await api.post<Interview>(`/api/interviews/${id}/finish/`));
    } catch (e) {
      setActionError(e instanceof ApiError ? e.message : "Something went wrong. Please try again.");
    } finally {
      setBusy("idle");
    }
  }

  async function sendAnswer(event?: FormEvent) {
    event?.preventDefault();
    const text = answer.trim();
    if (text.length < 5) {
      setActionError("Write a longer answer first.");
      return;
    }
    setBusy("answering");
    setActionError("");
    try {
      const updated = await api.post<Interview>(`/api/interviews/${id}/answer/`, { answer: text });
      setData(updated);
      setAnswer("");
      if (!updated.current && updated.status !== "finished") {
        await finish();
        return;
      }
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) reload(); // answered in another tab
      setActionError(e instanceof ApiError ? e.message : "Something went wrong. Your answer is still here, try again.");
    }
    setBusy("idle");
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && (event.ctrlKey || event.metaKey) && busy === "idle") {
      void sendAnswer();
    }
  }

  async function remove() {
    if (!window.confirm("Delete this interview?")) return;
    try {
      await api.delete(`/api/interviews/${id}/`);
      navigate("/interviews");
    } catch (e) {
      setActionError(e instanceof ApiError ? e.message : "Could not delete the interview.");
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <div className="eyebrow">Interview workspace</div>
          <h1>{interview.job_title}</h1>
          <p className="muted">
            {interview.company}
            {interview.location ? ` · ${interview.location}` : ""} ·{" "}
            {new Date(interview.created_at).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" })}
          </p>
        </div>
        <div className="detail-tags">
          {interview.used_demo && <span className="tag tag-demo">Demo session (simulated AI)</span>}
          <span className={`tag${finished ? " tag-done" : ""}`}>{finished ? "Completed" : "In progress"}</span>
          <button className="btn btn-ghost btn-small" type="button" onClick={remove}>
            <Trash2 size={14} /> Delete
          </button>
        </div>
      </div>

      <div className="interview-layout">
        <div className="interview-main">
          {finished ? (
            <section className="panel report-panel">
              <div className="report-icon">
                <Trophy />
              </div>
              <div className="eyebrow">Session complete</div>
              <h2>Your report</h2>
              <p className="muted">A review of your answers and practical next steps.</p>
              {interview.average_score !== null && (
                <div className="report-score">
                  {interview.average_score}
                  <span>/10 average</span>
                </div>
              )}
              <div className="report-text pre">{interview.summary}</div>
              <div className="review-list">
                <h3>Answer review</h3>
                {interview.turns.map((turn) => (
                  <TurnReview turn={turn} key={turn.position} />
                ))}
              </div>
              <p>
                <Link className="btn" to="/interviews/new">
                  Practice another interview <ArrowRight size={16} />
                </Link>
              </p>
            </section>
          ) : (
            <>
              <section className="panel">
                <div className="progress-head">
                  <div>
                    <div className="eyebrow">Your progress</div>
                    <h3>
                      {interview.answered_count} of {total} answered
                    </h3>
                  </div>
                  <b>{Math.round(progress)}%</b>
                </div>
                <div className="progress large">
                  <i style={{ width: `${progress}%` }} />
                </div>
                <div className="progress-foot">
                  <span>
                    <Check size={14} /> {interview.answered_count} completed
                  </span>
                  <span>
                    <Clock3 size={14} /> {total - interview.answered_count} remaining
                  </span>
                </div>
              </section>

              {interview.current ? (
                <section className="panel current-question">
                  <div className="question-meta">
                    <span>
                      Question {interview.current.position} / {total}
                    </span>
                  </div>
                  <h2>{interview.current.question}</h2>
                  <form onSubmit={sendAnswer}>
                    <label className="sr-only" htmlFor="answer">
                      Your answer
                    </label>
                    <textarea
                      id="answer"
                      ref={textareaRef}
                      rows={8}
                      maxLength={MAX_ANSWER}
                      value={answer}
                      onChange={(e) => setAnswer(e.target.value)}
                      onKeyDown={onKeyDown}
                      readOnly={busy !== "idle"}
                      placeholder="Answer as you would in the real interview. Aim for a concrete example."
                    />
                    <div className="answer-footer">
                      <span className="help">
                        {answer.length}/{MAX_ANSWER} · Ctrl+Enter to send
                      </span>
                      <button className="btn" type="submit" disabled={busy !== "idle"}>
                        {busy === "answering" ? "Evaluating…" : "Send answer"}
                        {busy !== "answering" && <ArrowRight size={16} />}
                      </button>
                    </div>
                  </form>
                </section>
              ) : (
                <section className="panel all-answered">
                  <div className="report-icon">
                    <Check />
                  </div>
                  <h2>You've answered every question.</h2>
                  <p className="lead">All questions answered. Get your report to see your strengths and what to improve.</p>
                </section>
              )}

              <div className="finish-row">
                {actionError && (
                  <p className="error" role="alert">
                    {actionError}
                  </p>
                )}
                <button
                  className={`btn${allAnswered ? "" : " btn-ghost"}`}
                  type="button"
                  onClick={() => void finish()}
                  disabled={busy !== "idle" || interview.answered_count === 0}
                >
                  {busy === "finishing" ? "Writing your report…" : "Finish and get my report"}
                </button>
              </div>

              {latest && (
                <section className="panel feedback-panel">
                  <div className="feedback-heading">
                    <div>
                      <div className="eyebrow">AI coach feedback</div>
                      <h3>Question {latest.position} feedback</h3>
                    </div>
                    <ScoreBadge score={latest.score} />
                  </div>
                  <div className="feedback-block">
                    <small>Question</small>
                    <p>{latest.question}</p>
                  </div>
                  <div className="feedback-block">
                    <small>Your answer</small>
                    <p className="pre">{latest.answer}</p>
                  </div>
                  <div className="feedback-block">
                    <small>Coach</small>
                    <p className="coach-note pre">{latest.feedback}</p>
                  </div>
                </section>
              )}

              {earlier.length > 0 && (
                <section className="panel">
                  <h3>Earlier answers &amp; feedback</h3>
                  {earlier.map((turn) => (
                    <TurnReview turn={turn} key={turn.position} />
                  ))}
                </section>
              )}
            </>
          )}
          {finished && actionError && <Alert kind="error">{actionError}</Alert>}
          <p className="sr-only" role="status">
            {busy === "answering" ? "Evaluating your answer" : busy === "finishing" ? "Writing your report" : ""}
          </p>
        </div>

        <aside className="interview-aside">
          <div className="panel">
            <div className="aside-icon">
              <ClipboardList />
            </div>
            <h3>Session details</h3>
            <Detail label="Role">{interview.job_title}</Detail>
            <Detail label="Company">{interview.company}</Detail>
            <Detail label="Questions">{total}</Detail>
            <Detail label="Average score">
              {interview.average_score === null ? (
                "—"
              ) : (
                <>
                  {interview.average_score}
                  <small>/10</small>
                </>
              )}
            </Detail>
          </div>

          {!finished && (
            <div className="panel">
              <h3>Question overview</h3>
              <ProgressTrack track={interview.track} currentPosition={currentPosition} />
            </div>
          )}

          {interview.company_research && (
            <div className="panel research-panel">
              <div className="aside-icon">
                <Search />
              </div>
              <h3>Company briefing</h3>
              <p>{interview.company_research}</p>
              <p className="help">Found with web search and written by an AI. Verify anything important.</p>
            </div>
          )}
          {interview.interviewer_research && (
            <div className="panel research-panel">
              <div className="aside-icon">
                <UserRound />
              </div>
              <h3>Interviewer notes</h3>
              <p>{interview.interviewer_research}</p>
            </div>
          )}
        </aside>
      </div>
    </>
  );
}
