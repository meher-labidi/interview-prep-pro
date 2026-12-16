import { Activity, ArrowRight, BriefcaseBusiness, Check, ClipboardList, MessageSquareText, Plus, Sparkles, Target, Trophy, Zap } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import type { InterviewSummary } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Alert } from "../components/Alert";
import { ScoreBadge } from "../components/ScoreBadge";
import { useApi } from "../hooks/useApi";
import { useTitle } from "../hooks/useTitle";

function Stat({ icon, label, value, hint }: { icon: ReactNode; label: string; value: string; hint: string }) {
  return (
    <div className="stat-card">
      <div className="stat-head">
        <div className="stat-icon">{icon}</div>
        <span>{label}</span>
      </div>
      <strong>{value}</strong>
      <small>{hint}</small>
    </div>
  );
}

export function Interviews() {
  const { user } = useAuth();
  const { data, error, loading, reload } = useApi<{ results: InterviewSummary[] }>("/api/interviews/");
  useTitle("Your interviews");

  const sessions = data?.results ?? [];
  const finished = sessions.filter((s) => s.status === "finished");
  const scored = finished.filter((s) => s.average_score !== null);
  const average = scored.length ? scored.reduce((sum, s) => sum + (s.average_score ?? 0), 0) / scored.length : null;
  const inProgress = sessions.filter((s) => s.status === "active").length;

  return (
    <>
      <div className="welcome-row">
        <div>
          <div className="eyebrow">Your career, your moment</div>
          <h1>Welcome back{user ? `, ${user.username}` : ""}.</h1>
          <p className="muted">Make your next interview your best one yet.</p>
        </div>
        <Link className="btn" to="/interviews/new">
          <Plus size={17} /> Start an interview
        </Link>
      </div>

      <section className="hero">
        <div className="hero-copy">
          <span className="pill">
            <Sparkles size={13} /> AI-powered practice
          </span>
          <h2>
            Confidence is built
            <br />
            one answer at a time.
          </h2>
          <p>
            Practice with up to 50 questions tailored to your CV and the role you want. Get instant, actionable feedback after
            every answer.
          </p>
          <Link className="btn btn-light" to="/interviews/new">
            Create practice session <ArrowRight size={16} />
          </Link>
        </div>
        <div className="hero-art" aria-hidden="true">
          <div className="orb" />
          <div className="orb orb-b" />
          <div className="hero-center">
            <MessageSquareText size={34} />
          </div>
          <div className="float-card float-one">
            <Trophy size={17} />
            <div>
              <b>Personalized feedback</b>
              <span>Every answer counts</span>
            </div>
          </div>
          <div className="float-card float-two">
            <Activity size={17} />
            <div>
              <b>Track your progress</b>
              <span>Improve with every session</span>
            </div>
          </div>
        </div>
      </section>

      <div className="section-title">
        <div>
          <h3>Your progress</h3>
          <p className="muted">A snapshot of your preparation journey.</p>
        </div>
      </div>
      <div className="stats-grid">
        <Stat icon={<ClipboardList />} label="Total sessions" value={String(sessions.length)} hint="All practice sessions" />
        <Stat icon={<Check />} label="Completed" value={String(finished.length)} hint="Interviews finished" />
        <Stat icon={<Target />} label="Average score" value={average !== null ? `${average.toFixed(1)}/10` : "—"} hint="Across completed sessions" />
        <Stat icon={<Zap />} label="In progress" value={String(inProgress)} hint="Ready when you are" />
      </div>

      <div className="section-title" id="history">
        <div>
          <h3>Recent interviews</h3>
          <p className="muted">Pick up where you left off or review a completed session.</p>
        </div>
        {sessions.length > 0 && (
          <Link className="btn btn-ghost btn-small" to="/interviews/new">
            <Plus size={15} /> New session
          </Link>
        )}
      </div>

      {loading && <p className="help">Loading…</p>}
      {error && (
        <>
          <Alert kind="error">{error.message}</Alert>
          <button className="btn btn-ghost" type="button" onClick={reload}>
            Try again
          </button>
        </>
      )}

      {data && sessions.length === 0 && (
        <section className="empty">
          <div className="empty-icon">
            <BriefcaseBusiness />
          </div>
          <h2>No interviews yet</h2>
          <p>Start with your CV and a job post. It takes about a minute to prepare the questions.</p>
          <Link className="btn" to="/interviews/new">
            Prepare my first interview <ArrowRight size={16} />
          </Link>
        </section>
      )}

      {sessions.length > 0 && (
        <ul className="session-list">
          {sessions.map((item) => {
            const pct = item.total_questions ? (100 * item.answered_count) / item.total_questions : 0;
            return (
              <li key={item.id}>
                <Link className="session-row" to={`/interviews/${item.id}`}>
                  <div className="company-avatar" aria-hidden="true">
                    {item.company.charAt(0).toUpperCase()}
                  </div>
                  <div className="session-copy">
                    <span className="session-title">{item.job_title}</span>
                    <p className="help">
                      {item.company} ·{" "}
                      {new Date(item.created_at).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" })}
                      {item.used_demo ? " · demo" : ""}
                    </p>
                  </div>
                  <div className="session-progress">
                    <div className="progress">
                      <i style={{ width: `${pct}%` }} />
                    </div>
                    <small>
                      {item.answered_count}/{item.total_questions} answered
                    </small>
                  </div>
                  <ScoreBadge score={item.average_score} label={item.average_score !== null ? `avg ${item.average_score}/10` : undefined} />
                  <span className={`tag${item.status === "finished" ? " tag-done" : ""}`}>
                    {item.status === "finished" ? "Finished" : "In progress"}
                  </span>
                  <ArrowRight size={17} className="row-arrow" />
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </>
  );
}
