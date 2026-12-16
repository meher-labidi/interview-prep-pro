import { ClipboardList, LogOut, Menu, Plus, Settings as SettingsIcon, ShieldCheck, X } from "lucide-react";
import { useEffect, useState } from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";
import { APP_NAME, BrandMark } from "./Brand";

function sectionName(pathname: string): string {
  if (pathname.startsWith("/settings")) return "Settings";
  if (pathname === "/interviews/new") return "New interview";
  if (/^\/interviews\/[^/]+/.test(pathname)) return "Interview session";
  return "Overview";
}

export function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const { pathname } = useLocation();
  const [menuOpen, setMenuOpen] = useState(false);

  // Close the mobile menu after every navigation.
  useEffect(() => setMenuOpen(false), [pathname]);

  async function handleLogout() {
    await logout();
    navigate("/");
  }

  // Log in and register are full-screen pages with their own layout.
  if (pathname === "/login" || pathname === "/register") return <Outlet />;

  if (!user) {
    return (
      <>
        <header className="public-top">
          <Link className="brand" to="/">
            <BrandMark />
            {APP_NAME}
          </Link>
          <nav className="public-nav" aria-label="Main">
            <Link to="/login">Log in</Link>
            <Link className="btn btn-small" to="/register">
              Create account
            </Link>
          </nav>
        </header>
        <main className="public-main">
          <Outlet />
        </main>
      </>
    );
  }

  const overviewActive = pathname === "/interviews" || (/^\/interviews\/[^/]+$/.test(pathname) && pathname !== "/interviews/new");
  const initial = user.username.charAt(0).toUpperCase();

  return (
    <div className="layout">
      <aside className={`sidebar${menuOpen ? " open" : ""}`}>
        <div className="brand">
          <Link className="brand-link" to="/interviews">
            <BrandMark />
            {APP_NAME}
          </Link>
          <button type="button" className="icon-btn mobile-only" aria-label="Close menu" onClick={() => setMenuOpen(false)}>
            <X size={18} />
          </button>
        </div>
        <div className="nav-caption">WORKSPACE</div>
        <nav aria-label="Main">
          <Link className={`nav-link${overviewActive ? " active" : ""}`} to="/interviews" aria-current={overviewActive ? "page" : undefined}>
            <ClipboardList /> Interviews
          </Link>
          <Link className={`nav-link${pathname === "/interviews/new" ? " active" : ""}`} to="/interviews/new" aria-current={pathname === "/interviews/new" ? "page" : undefined}>
            <Plus /> New interview
          </Link>
        </nav>
        <div className="sidebar-bottom">
          <div className="privacy-card">
            <ShieldCheck size={18} />
            <div>
              <b>Private workspace</b>
              <span>Your data stays yours</span>
            </div>
          </div>
          <Link className={`nav-link${pathname.startsWith("/settings") ? " active" : ""}`} to="/settings" aria-current={pathname.startsWith("/settings") ? "page" : undefined}>
            <SettingsIcon /> Settings
          </Link>
          <div className="profile-row">
            <div className="avatar">{initial}</div>
            <div className="profile-copy">
              <b>{user.username}</b>
              <span>Personal workspace</span>
            </div>
            <button type="button" className="icon-btn" title="Log out" aria-label="Log out" onClick={handleLogout}>
              <LogOut size={17} />
            </button>
          </div>
        </div>
      </aside>
      {menuOpen && <button type="button" className="scrim" aria-label="Close menu" onClick={() => setMenuOpen(false)} />}

      <div className="main">
        <header className="topbar">
          <button type="button" className="icon-btn menu-toggle" aria-label="Open menu" onClick={() => setMenuOpen(true)}>
            <Menu size={20} />
          </button>
          <div className="breadcrumbs">
            Workspace <span>/</span> {sectionName(pathname)}
          </div>
          <div className="top-right">
            <span className={`dot${user.settings.has_api_key ? "" : " off"}`} />
            <span className="label">{user.settings.has_api_key ? "AI connected" : user.demo_mode ? "Demo mode" : "AI not connected"}</span>
            <div className="avatar small">{initial}</div>
          </div>
        </header>

        <div className="content">
          {!user.settings.has_api_key && (
            <div className="notice">
              <span>
                {user.demo_mode
                  ? "Demo mode: you have no API key saved, so the AI answers are simulated. "
                  : "You have no API key saved yet. "}
                <Link to="/settings">Add your API key</Link>
              </span>
            </div>
          )}
          <Outlet />
        </div>

        <footer className="footer">
          Your CV text and API key are stored encrypted and are only used for your own interviews. You can delete everything
          from Settings.
        </footer>
      </div>
    </div>
  );
}
