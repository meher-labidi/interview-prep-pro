import { Route, Routes } from "react-router-dom";

import { useAuth } from "./auth/AuthContext";
import { Layout } from "./components/Layout";
import { RequireAuth } from "./components/RequireAuth";
import { Home } from "./pages/Home";
import { InterviewDetail } from "./pages/InterviewDetail";
import { Interviews } from "./pages/Interviews";
import { Login } from "./pages/Login";
import { NewInterview } from "./pages/NewInterview";
import { NotFound } from "./pages/NotFound";
import { Register } from "./pages/Register";
import { Settings } from "./pages/Settings";

export function App() {
  const { loading, bootError, retry } = useAuth();

  if (loading) {
    return (
      <main className="loading page" role="status">
        Loading your workspace…
      </main>
    );
  }
  if (bootError) {
    return (
      <main className="center-screen">
        <section className="card">
          <h1>Can't reach the server</h1>
          <p className="muted">{bootError}</p>
          <button className="btn" type="button" onClick={retry}>
            Try again
          </button>
        </section>
      </main>
    );
  }

  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Home />} />
        <Route path="login" element={<Login />} />
        <Route path="register" element={<Register />} />
        <Route element={<RequireAuth />}>
          <Route path="interviews" element={<Interviews />} />
          <Route path="interviews/new" element={<NewInterview />} />
          <Route path="interviews/:id" element={<InterviewDetail />} />
          <Route path="settings" element={<Settings />} />
        </Route>
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
