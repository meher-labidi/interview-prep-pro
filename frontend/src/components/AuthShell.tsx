import { ShieldCheck } from "lucide-react";
import type { ReactNode } from "react";
import { Link } from "react-router-dom";

import { APP_NAME, BrandMark } from "./Brand";

interface Props {
  title: string;
  subtitle: string;
  children: ReactNode;
  footer: ReactNode;
}

/** Split-screen layout shared by the log in and register pages. */
export function AuthShell({ title, subtitle, children, footer }: Props) {
  return (
    <div className="auth-layout">
      <section className="auth-visual">
        <Link className="brand" to="/">
          <BrandMark />
          {APP_NAME}
        </Link>
        <div className="visual-copy">
          <div className="eyebrow">
            <span className="dot" /> Your next opportunity starts here
          </div>
          <h1>
            Show up ready.
            <br />
            <em>Stand out.</em>
          </h1>
          <p>Turn your experience into confident answers with a focused, AI-powered interview practice studio.</p>
          <div className="visual-stats">
            <div>
              <b>50</b>
              <span>questions per session</span>
            </div>
            <div>
              <b>1:1</b>
              <span>personalized coaching</span>
            </div>
            <div>
              <b>Instant</b>
              <span>feedback on every answer</span>
            </div>
          </div>
        </div>
        <div className="visual-foot">Built for the next chapter of your career.</div>
      </section>
      <section className="auth-panel">
        <div className="auth-box">
          <Link className="mobile-brand" to="/">
            <BrandMark />
            {APP_NAME}
          </Link>
          <div className="eyebrow">Interview preparation</div>
          <h1>{title}</h1>
          <p className="muted">{subtitle}</p>
          {children}
          <p className="auth-switch">{footer}</p>
          <div className="auth-privacy">
            <ShieldCheck size={15} /> Your credentials and AI keys are protected.
          </div>
        </div>
      </section>
    </div>
  );
}
