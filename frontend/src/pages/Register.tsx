import { useRef, useState, type FormEvent } from "react";
import { ArrowRight } from "lucide-react";
import { Link, useNavigate } from "react-router-dom";

import { ApiError } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { Alert } from "../components/Alert";
import { AuthShell } from "../components/AuthShell";
import { Field } from "../components/Field";
import { useTitle } from "../hooks/useTitle";

export function Register() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [fields, setFields] = useState<Record<string, string[]>>({});
  const [pending, setPending] = useState(false);
  const submitting = useRef(false); // blocks a second submit while the first request is still running
  useTitle("Create account");

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (submitting.current) return;
    submitting.current = true;
    setError("");
    setFields({});
    setPending(true);
    try {
      await register(username.trim(), email.trim(), password);
      navigate("/settings", { replace: true });
    } catch (e) {
      if (e instanceof ApiError) {
        setFields(e.fields);
        setError(Object.keys(e.fields).length ? "" : e.message);
      } else {
        setError("Something went wrong. Please try again.");
      }
      submitting.current = false;
      setPending(false);
    }
  }

  return (
    <AuthShell
      title="Create your workspace"
      subtitle="Start building the confidence to ace your next interview."
      footer={
        <>
          Already registered? <Link to="/login">Log in</Link>
        </>
      }
    >
      {error && <Alert kind="error">{error}</Alert>}
      <form onSubmit={onSubmit} noValidate>
        <Field label="Username" error={fields.username?.[0]} help="3 to 30 letters, numbers, dots, dashes or underscores.">
          {(props) => (
            <input
              {...props}
              type="text"
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              autoComplete="username"
              autoCapitalize="none"
              spellCheck={false}
              placeholder="Choose a username"
              required
            />
          )}
        </Field>
        <Field label="Email" error={fields.email?.[0]} help="We'll only use it for your account.">
          {(props) => (
            <input
              {...props}
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoComplete="email"
              autoCapitalize="none"
              spellCheck={false}
              placeholder="you@example.com"
              required
            />
          )}
        </Field>
        <Field label="Password" error={fields.password?.join(" ")} help="At least 10 characters. A passphrase works well.">
          {(props) => (
            <input
              {...props}
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="new-password"
              placeholder="At least 10 characters"
              required
            />
          )}
        </Field>
        <button className="btn" type="submit" disabled={pending || !username || !email || !password}>
          {pending ? "Creating account…" : "Create account"}
          {!pending && <ArrowRight size={17} />}
        </button>
      </form>
    </AuthShell>
  );
}
