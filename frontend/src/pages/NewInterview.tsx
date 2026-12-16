import { ArrowRight, FileText, Info, MessageSquareText, ShieldCheck, Sparkles, Zap } from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";

import { api, ApiError } from "../api/client";
import type { InterviewDetail } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Alert } from "../components/Alert";
import { Field } from "../components/Field";
import { useTitle } from "../hooks/useTitle";

const MAX_FILE_BYTES = 5 * 1024 * 1024;

// Keep in sync with QUESTION_COUNTS in backend/prep/serializers.py.
const QUESTION_OPTIONS: { value: string; label: string }[] = [
  { value: "5", label: "5 questions (quick drill)" },
  { value: "10", label: "10 questions" },
  { value: "15", label: "15 questions" },
  { value: "20", label: "20 questions" },
  { value: "25", label: "25 questions" },
  { value: "30", label: "30 questions" },
  { value: "40", label: "40 questions" },
  { value: "50", label: "50 questions (maximum)" },
];

function Section({ number, title, description, children }: { number: string; title: string; description: string; children: ReactNode }) {
  return (
    <section className="panel">
      <div className="section-heading">
        <span>{number}</span>
        <div>
          <h3>{title}</h3>
          <p>{description}</p>
        </div>
      </div>
      {children}
    </section>
  );
}

export function NewInterview() {
  const { user } = useAuth();
  const navigate = useNavigate();
  useTitle("New interview");

  const [form, setForm] = useState({
    job_title: "",
    company: "",
    location: "",
    interviewer: "",
    job_description: "",
    cv_text: "",
    num_questions: "10",
  });
  const [file, setFile] = useState<File | null>(null);
  const [research, setResearch] = useState(true);
  const [error, setError] = useState("");
  const [fields, setFields] = useState<Record<string, string[]>>({});
  const [pending, setPending] = useState(false);

  const canResearch = user?.settings.provider === "gemini" && user.settings.has_api_key;
  const longSession = Number(form.num_questions) > 25;
  const set = (name: keyof typeof form) => (e: { target: { value: string } }) =>
    setForm((previous) => ({ ...previous, [name]: e.target.value }));

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setError("");
    setFields({});
    if (file && file.size > MAX_FILE_BYTES) {
      setFields({ cv_file: ["The file is larger than 5 MB."] });
      return;
    }
    const body = new FormData();
    Object.entries(form).forEach(([key, value]) => body.append(key, value));
    if (file) body.append("cv_file", file);
    body.append("use_research", String(canResearch && research));

    setPending(true);
    try {
      const created = await api.upload<InterviewDetail>("/api/interviews/", body);
      navigate(`/interviews/${created.id}`);
    } catch (e) {
      if (e instanceof ApiError) {
        setFields(e.fields);
        setError(e.message);
      } else {
        setError("Something went wrong. Please try again.");
      }
      setPending(false);
    }
  }

  return (
    <>
      <div className="page-heading">
        <div className="eyebrow">Build your practice plan</div>
        <h1>New interview</h1>
        <p className="muted">Give Interview Prep the context. It will create a role-specific interview session.</p>
      </div>

      <form className="form-layout" onSubmit={onSubmit} noValidate>
        <div className="form-main">
          {error && <Alert kind="error">{error}</Alert>}
          <Section number="01" title="Role details" description="Tell us about the opportunity you're preparing for.">
            <div className="grid-2">
              <Field label="Job title" error={fields.job_title?.[0]}>
                {(props) => (
                  <input {...props} type="text" value={form.job_title} onChange={set("job_title")} maxLength={150} placeholder="e.g. Junior Backend Developer" required />
                )}
              </Field>
              <Field label="Company" error={fields.company?.[0]}>
                {(props) => (
                  <input {...props} type="text" value={form.company} onChange={set("company")} maxLength={150} placeholder="e.g. Acme Technologies" required />
                )}
              </Field>
              <Field label="Location (optional)" error={fields.location?.[0]}>
                {(props) => <input {...props} type="text" value={form.location} onChange={set("location")} maxLength={150} placeholder="e.g. Tunis, Tunisia" />}
              </Field>
              <Field
                label="Interviewer (optional)"
                error={fields.interviewer?.[0]}
                help="If you know who will interview you, the agent can look up their public professional background."
              >
                {(props) => <input {...props} type="text" value={form.interviewer} onChange={set("interviewer")} maxLength={150} placeholder="Name, if known" />}
              </Field>
            </div>
            <Field label="Job description" error={fields.job_description?.[0]} help="Paste the full job post for more relevant questions.">
              {(props) => (
                <textarea {...props} rows={8} value={form.job_description} onChange={set("job_description")} placeholder="Paste the job description here…" required />
              )}
            </Field>
          </Section>

          <Section number="02" title="Your CV" description="Use your CV to make questions relevant to your actual experience.">
            <Field label="Upload your CV (PDF, DOCX or TXT)" error={fields.cv_file?.[0]}>
              {(props) => (
                <label className="upload-box" htmlFor={props.id}>
                  <FileText size={28} />
                  <b>{file ? file.name : "Choose a CV file"}</b>
                  <span>{file ? `Ready · ${(file.size / 1024 / 1024).toFixed(2)} MB` : "PDF, DOCX or TXT · Max 5 MB"}</span>
                  <span className="upload-link">Browse files</span>
                  <input
                    {...props}
                    type="file"
                    accept=".pdf,.docx,.txt,.md,application/pdf,text/plain"
                    onChange={(e) => setFile(e.target.files?.[0] ?? null)}
                  />
                </label>
              )}
            </Field>
            <div className="divider-label">
              <span>OR PASTE YOUR CV TEXT</span>
            </div>
            <Field label="Or paste your CV text" error={fields.cv_text?.[0]}>
              {(props) => <textarea {...props} rows={6} value={form.cv_text} onChange={set("cv_text")} placeholder="Paste your CV content here…" />}
            </Field>
          </Section>
        </div>

        <aside className="form-aside">
          <div className="panel">
            <div className="aside-icon">
              <MessageSquareText />
            </div>
            <h3>Interview length</h3>
            <p>Choose how many questions you'd like to practice, from a quick drill to a full 50-question session.</p>
            <Field label="Length" error={fields.num_questions?.[0]}>
              {(props) => (
                <select {...props} value={form.num_questions} onChange={set("num_questions")}>
                  {QUESTION_OPTIONS.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
              )}
            </Field>
            <div className="request-note" role="note">
              <Info size={15} />
              <span>
                <b>Note:</b> each question you answer uses one request from your Gemini API key. Make sure your key has at least{" "}
                <b>{form.num_questions} requests</b> available, matching the number of questions you selected.
              </span>
            </div>
            <div className="tip">
              <Sparkles size={15} />
              <span>
                {longSession
                  ? "Longer sessions take more time to prepare. Keep this page open until it finishes."
                  : "Questions go from easy warm-ups to advanced technical and behavioural topics."}
              </span>
            </div>
          </div>

          <div className="panel ai-panel">
            <div className="aside-icon">
              <Zap />
            </div>
            <div className="field flush">
              <label className="check">
                <input type="checkbox" checked={canResearch && research} disabled={!canResearch} onChange={(e) => setResearch(e.target.checked)} />
                Research the company on the web first
              </label>
              <p className="help">
                {canResearch
                  ? "Gemini searches Google for recent facts about the company. It adds some seconds, and if it fails the interview still works."
                  : "Available with a Gemini API key saved in Settings."}
              </p>
            </div>
            {!canResearch && (
              <p className="after-field">
                <Link className="text-link" to="/settings">
                  Configure AI settings <ArrowRight size={14} />
                </Link>
              </p>
            )}
          </div>

          <button className="btn btn-full" type="submit" disabled={pending}>
            {pending ? "Preparing…" : <>Prepare my interview <Sparkles size={16} /></>}
          </button>
          {pending && (
            <p className="help" role="status">
              Preparing your questions. This can take up to a minute{longSession ? " or two for a long session" : ""}.
            </p>
          )}
          <p className="tiny-note">
            <ShieldCheck size={13} /> Your CV file is read in memory and not stored. Only its text is kept, and you can delete it any time.
          </p>
        </aside>
      </form>
    </>
  );
}
