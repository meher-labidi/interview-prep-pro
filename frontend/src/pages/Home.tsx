import { ArrowRight, FileText, MessageSquareText, Target } from "lucide-react";
import { Link, Navigate } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";
import { ScoreBadge } from "../components/ScoreBadge";
import { useTitle } from "../hooks/useTitle";

export function Home() {
  const { user } = useAuth();
  useTitle();
  if (user) return <Navigate to="/interviews" replace />;
  return (
    <>
      <section className="landing-hero">
        <div>
          <span className="pill">AI-powered practice</span>
          <h1>Practice the interview you actually have.</h1>
          <p className="lead">
            Upload your CV, paste the job post, and answer up to 50 questions written for that role and that company. You get a
            score and concrete feedback after every answer.
          </p>
          <div className="cta">
            <Link className="btn btn-light" to="/register">
              Create a free account <ArrowRight size={16} />
            </Link>
            <Link className="btn btn-ghost" to="/login">
              Log in
            </Link>
          </div>
          <p className="help">Free to use. The AI runs on your own Gemini key, or try the simulated demo first.</p>
        </div>

        <div className="transcript-preview" aria-label="Example of a practice round">
          <p className="q">
            <span className="qno">Question 4</span>
            How would you design an API that must handle sudden spikes of traffic?
          </p>
          <div className="a">
            <span className="who">You</span>
            <p>
              I'd put a queue in front of the slow parts, cache reads, and rate-limit per client. At my last job this cut
              timeouts by about 40%.
            </p>
          </div>
          <div className="fb">
            <ScoreBadge score={8} />
            <p>
              Clear structure and a real result. Add how you would detect the spike and what you would drop first when
              capacity runs out.
            </p>
          </div>
        </div>
      </section>

      <section className="features" aria-label="How it works">
        <div className="feature">
          <div className="aside-icon">
            <FileText />
          </div>
          <h3>Built from your CV</h3>
          <p>Questions follow your real experience and the job description, from warm-up to advanced topics.</p>
        </div>
        <div className="feature">
          <div className="aside-icon">
            <MessageSquareText />
          </div>
          <h3>Choose your length</h3>
          <p>A quick 5-question drill or a full session of up to 50 questions.</p>
        </div>
        <div className="feature">
          <div className="aside-icon">
            <Target />
          </div>
          <h3>Instant coaching</h3>
          <p>Every answer is scored out of 10 with specific advice, then you get a final report.</p>
        </div>
      </section>
    </>
  );
}
