import { Compass } from "lucide-react";
import { Link } from "react-router-dom";

import { useTitle } from "../hooks/useTitle";

export function NotFound() {
  useTitle("Page not found");
  return (
    <section className="empty">
      <div className="empty-icon">
        <Compass />
      </div>
      <h1>Page not found</h1>
      <p>The page you are looking for doesn't exist.</p>
      <Link className="btn" to="/">
        Go to the home page
      </Link>
    </section>
  );
}
