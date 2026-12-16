import { ArrowRight, Check, Cpu, ShieldCheck, Sparkles } from "lucide-react";
import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import { api, ApiError } from "../api/client";
import type { Provider, User } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { Alert } from "../components/Alert";
import { Field } from "../components/Field";
import { useTitle } from "../hooks/useTitle";

type Message = { kind: "error" | "success"; text: string } | null;

// Google Gemini is the only supported provider.
const PROVIDER: Provider = "gemini";

export function Settings() {
  const { user, setUser } = useAuth();
  const navigate = useNavigate();
  useTitle("Settings");

  const [apiKey, setApiKey] = useState("");
  const [modelName, setModelName] = useState(user?.settings.model_name ?? "");
  const [message, setMessage] = useState<Message>(null);
  const [fields, setFields] = useState<Record<string, string[]>>({});
  const [busy, setBusy] = useState<"" | "save" | "test" | "remove">("");

  const [deletePassword, setDeletePassword] = useState("");
  const [deleteError, setDeleteError] = useState("");

  if (!user) return null;
  const { settings } = user;

  function fail(e: unknown) {
    if (e instanceof ApiError) {
      setFields(e.fields);
      setMessage({ kind: "error", text: e.message });
    } else {
      setMessage({ kind: "error", text: "Something went wrong. Please try again." });
    }
  }

  async function save(event: FormEvent) {
    event.preventDefault();
    setBusy("save");
    setMessage(null);
    setFields({});
    try {
      const body: Record<string, unknown> = { provider: PROVIDER, model_name: modelName.trim() };
      if (apiKey.trim()) body.api_key = apiKey.trim();
      const data = await api.patch<{ user: User }>("/api/auth/settings/", body);
      setUser(data.user);
      setApiKey("");
      setMessage({ kind: "success", text: "Settings saved." });
    } catch (e) {
      fail(e);
    } finally {
      setBusy("");
    }
  }

  async function testKey() {
    setBusy("test");
    setMessage(null);
    try {
      const result = await api.post<{ ok: boolean; model: string }>("/api/auth/settings/test-key/");
      setMessage({ kind: "success", text: `Connected. Your key works with ${result.model}.` });
    } catch (e) {
      fail(e);
    } finally {
      setBusy("");
    }
  }

  async function removeKey() {
    if (!window.confirm("Delete your saved API key?")) return;
    setBusy("remove");
    setMessage(null);
    try {
      const data = await api.patch<{ user: User }>("/api/auth/settings/", { remove_api_key: true });
      setUser(data.user);
      setMessage({ kind: "success", text: "Your API key was deleted." });
    } catch (e) {
      fail(e);
    } finally {
      setBusy("");
    }
  }

  async function deleteAccount(event: FormEvent) {
    event.preventDefault();
    if (!window.confirm("Delete your account and all your data? This cannot be undone.")) return;
    setDeleteError("");
    try {
      await api.post("/api/auth/delete-account/", { password: deletePassword });
      setUser(null);
      navigate("/", { replace: true });
    } catch (e) {
      setDeleteError(e instanceof ApiError ? (e.fields.password?.[0] ?? e.message) : "Something went wrong.");
    }
  }

  return (
    <>
      <div className="page-heading">
        <div className="eyebrow">Preferences &amp; integrations</div>
        <h1>Settings</h1>
        <p className="muted">Configure your AI connection and manage your workspace.</p>
      </div>

      <div className="settings-layout">
        <section className="panel">
          <div className="section-heading">
            <span>01</span>
            <div>
              <h3>Your AI provider</h3>
              <p>This app is free: the AI runs on your own account, so you stay in control of usage and cost. Your key is encrypted before it is saved.</p>
            </div>
          </div>
          <form onSubmit={save} noValidate>
            {message && <Alert kind={message.kind}>{message.text}</Alert>}

            <div className="field">
              <label>AI provider</label>
              <div className="provider-chip">
                <Cpu size={16} /> Google Gemini
              </div>
            </div>

            <p className={`status${settings.has_api_key ? " ok" : ""}`}>
              {settings.has_api_key ? "An API key is saved. Paste a new one below to replace it." : "No API key saved."}
            </p>
            <Field label="API key" error={fields.api_key?.[0]}>
              {(props) => (
                <input
                  {...props}
                  type="password"
                  value={apiKey}
                  onChange={(e) => setApiKey(e.target.value)}
                  autoComplete="new-password"
                  autoCapitalize="none"
                  spellCheck={false}
                  placeholder={settings.has_api_key ? "Saved. Leave empty to keep it" : "Paste your key"}
                />
              )}
            </Field>

            <Field
              label="Model name (optional)"
              error={fields.model_name?.[0]}
              help={`Leave empty to use the default (${settings.default_models[PROVIDER]}). Only change it if your provider says the model doesn't exist.`}
            >
              {(props) => (
                <input
                  {...props}
                  type="text"
                  value={modelName}
                  onChange={(e) => setModelName(e.target.value)}
                  autoComplete="off"
                  autoCapitalize="none"
                  spellCheck={false}
                  placeholder={settings.default_models[PROVIDER]}
                />
              )}
            </Field>

            <div className="actions">
              <button className="btn" type="submit" disabled={busy !== ""}>
                {busy === "save" ? "Saving…" : "Save settings"}
                {busy !== "save" && <Check size={16} />}
              </button>
              <button className="btn btn-ghost" type="button" onClick={testKey} disabled={busy !== "" || !settings.has_api_key}>
                {busy === "test" ? "Testing…" : "Test connection"}
              </button>
              {settings.has_api_key && (
                <button className="btn btn-ghost" type="button" onClick={removeKey} disabled={busy !== ""}>
                  Delete my API key
                </button>
              )}
            </div>
          </form>
        </section>

        <aside className="stack">
          <section className="panel">
            <div className="aside-icon">
              <Sparkles />
            </div>
            <h3>Get a free key</h3>
            <ol className="steps">
              <li>
                Open{" "}
                <a href="https://aistudio.google.com/apikey" target="_blank" rel="noopener noreferrer">
                  Google AI Studio
                </a>{" "}
                and create an API key (Gemini has a free tier).
              </li>
              <li>Paste it here, save, then press Test connection.</li>
              <li>Start a new interview.</li>
            </ol>
          </section>
          <section className="panel">
            <div className="aside-icon">
              <ShieldCheck />
            </div>
            <h3>How your key is protected</h3>
            <ul className="security-list">
              <li>
                <Check /> Encrypted before it is saved
              </li>
              <li>
                <Check /> Never shown again after saving
              </li>
              <li>
                <Check /> Only used for your own interviews
              </li>
              <li>
                <Check /> CV files processed in memory
              </li>
            </ul>
          </section>
          <section className="panel danger">
            <h2>Delete my account</h2>
            <p>This permanently deletes your account, key, CV text and all interviews.</p>
            <form onSubmit={deleteAccount} noValidate>
              <Field label="Confirm with your password" error={deleteError}>
                {(props) => (
                  <input
                    {...props}
                    type="password"
                    value={deletePassword}
                    onChange={(e) => setDeletePassword(e.target.value)}
                    autoComplete="current-password"
                  />
                )}
              </Field>
              <button className="btn btn-danger" type="submit" disabled={!deletePassword}>
                Delete account and data <ArrowRight size={15} />
              </button>
            </form>
          </section>
        </aside>
      </div>
    </>
  );
}
