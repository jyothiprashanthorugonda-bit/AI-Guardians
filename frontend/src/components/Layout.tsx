import { useState, type ReactNode } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import {
  History,
  Home,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  SearchCheck,
  Settings,
  Sun,
  X,
} from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { useTheme } from "../contexts/ThemeContext";
import { BrandMark } from "./BrandMark";
import { Button } from "./ui/Button";

const navItems = [
  { to: "/dashboard", label: "Dashboard", icon: Home },
  { to: "/verify", label: "Verify", icon: SearchCheck },
  { to: "/history", label: "History", icon: History },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function Layout({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth();
  const { resolved, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const handleLogout = async () => {
    await logout();
    setMobileMenuOpen(false);
    navigate("/login", { replace: true });
  };

  const userInitial = user?.name?.trim()?.charAt(0)?.toUpperCase() || "V";

  if (user) {
    return (
      <div className="min-h-screen flex flex-col md:flex-row bg-transparent text-[var(--text-primary)]">
        <a href="#main-content" className="skip-link">
          Skip to main content
        </a>

        {/* Desktop floating slim vertical sidebar rail (reference aesthetic) */}
        <aside
          aria-label="Workspace navigation"
          className="hidden md:flex fixed left-4 top-4 bottom-4 z-30 w-[76px] flex-col items-center justify-between glass-rail rounded-[26px] py-5 px-2.5"
        >
          <div className="flex flex-col items-center gap-6">
            <Link
              to="/"
              title="VeritasAI Home"
              aria-label="VeritasAI Home"
              className="rounded-xl transition-transform hover:scale-105"
            >
              <BrandMark compact />
            </Link>

            <nav aria-label="Primary" className="flex flex-col items-center gap-2.5">
              {navItems.map(({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  title={label}
                  aria-label={label}
                  className={({ isActive }) =>
                    `flex h-11 w-11 items-center justify-center rounded-xl transition-all ${
                      isActive
                        ? "nav-active-glow"
                        : "text-[var(--text-muted)] hover:bg-[var(--bg-surface-muted)] hover:text-[var(--text-primary)]"
                    }`
                  }
                >
                  <Icon className="h-[19px] w-[19px]" aria-hidden="true" />
                </NavLink>
              ))}
            </nav>
          </div>

          <div className="flex flex-col items-center gap-3.5">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={
                resolved === "dark"
                  ? "Switch to light theme"
                  : "Switch to dark theme"
              }
              title={resolved === "dark" ? "Light mode" : "Dark mode"}
              className="flex flex-col items-center gap-1 rounded-xl px-2 py-1.5 text-[10px] font-medium text-[var(--text-muted)] transition-colors hover:text-[var(--text-primary)] cursor-pointer"
            >
              {resolved === "dark" ? (
                <>
                  <Sun className="h-[18px] w-[18px]" aria-hidden="true" />
                  <span>Light</span>
                </>
              ) : (
                <>
                  <Moon className="h-[18px] w-[18px]" aria-hidden="true" />
                  <span>Dark</span>
                </>
              )}
            </button>

            <div className="h-px w-8 bg-[var(--border-subtle)]" />

            <Link
              to="/settings"
              title={`Signed in as ${user.name}`}
              aria-label={`Profile settings for ${user.name}`}
              className="flex flex-col items-center gap-1 group"
            >
              <span className="flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-[#3b82f6]/50 via-[#4338ca]/60 to-[#0f172a] border border-[#93c5fd]/35 text-xs font-semibold text-white shadow-[0_0_16px_rgba(59,130,246,0.35)]">
                {userInitial}
              </span>
              <span className="max-w-[60px] truncate text-[10px] font-medium text-[var(--text-muted)] group-hover:text-[var(--text-primary)]">
                {user.name}
              </span>
            </Link>

            <button
              type="button"
              onClick={handleLogout}
              title="Log out"
              aria-label="Log out"
              className="flex h-9 w-9 items-center justify-center rounded-xl text-[var(--text-muted)] transition-colors hover:bg-[#f87171]/15 hover:text-[#fca5a5] cursor-pointer"
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </aside>

        {/* Mobile frosted top bar */}
        <header className="sticky top-0 z-30 md:hidden border-b border-[var(--border-subtle)] bg-[var(--rail-bg)] backdrop-blur-xl">
          <div className="flex h-16 items-center justify-between gap-4 px-4">
            <Link to="/" className="shrink-0 rounded-xl">
              <BrandMark />
            </Link>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={toggleTheme}
                aria-label={
                  resolved === "dark"
                    ? "Switch to light theme"
                    : "Switch to dark theme"
                }
                className="obsidian-well inline-flex h-9 w-9 items-center justify-center rounded-xl text-[var(--text-secondary)] cursor-pointer"
              >
                {resolved === "dark" ? (
                  <Sun className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <Moon className="h-4 w-4" aria-hidden="true" />
                )}
              </button>
              <button
                type="button"
                onClick={() => setMobileMenuOpen((v) => !v)}
                aria-label={mobileMenuOpen ? "Close menu" : "Open menu"}
                aria-expanded={mobileMenuOpen}
                className="obsidian-well inline-flex h-9 w-9 items-center justify-center rounded-xl text-[var(--text-secondary)] cursor-pointer"
              >
                {mobileMenuOpen ? (
                  <X className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <Menu className="h-4 w-4" aria-hidden="true" />
                )}
              </button>
            </div>
          </div>

          {mobileMenuOpen && (
            <nav
              aria-label="Mobile"
              className="border-t border-[var(--border-subtle)] px-4 py-3 space-y-1.5"
            >
              {navItems.map(({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  onClick={() => setMobileMenuOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-2.5 rounded-xl px-3.5 py-2 text-sm font-medium ${
                      isActive
                        ? "nav-active-glow"
                        : "text-[var(--text-secondary)] hover:bg-[var(--bg-surface-muted)]"
                    }`
                  }
                >
                  <Icon className="h-4 w-4" aria-hidden="true" />
                  <span>{label}</span>
                </NavLink>
              ))}
              <button
                type="button"
                onClick={handleLogout}
                className="flex w-full items-center gap-2.5 rounded-xl px-3.5 py-2 text-sm font-medium text-[var(--text-secondary)] hover:bg-[var(--bg-surface-muted)] cursor-pointer"
              >
                <LogOut className="h-4 w-4" aria-hidden="true" />
                <span>Log out</span>
              </button>
            </nav>
          )}
        </header>

        {/* Main workspace content shifted clear of desktop rail */}
        <div className="flex flex-1 flex-col md:pl-[104px] min-w-0">
          <main id="main-content" className="flex-1 min-w-0">
            {children}
          </main>

          <footer className="mt-8 border-t border-[var(--border-subtle)]">
            <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 py-5 text-xs text-[var(--text-muted)] sm:flex-row sm:items-center sm:justify-between sm:px-6">
              <p>VeritasAI — AI-assisted image and caption verification.</p>
              <p>
                Results are investigative aids, not definitive proof of authenticity.
              </p>
            </div>
          </footer>
        </div>
      </div>
    );
  }

  /* Public / Unauthenticated shell (clean floating frosted top bar) */
  return (
    <div className="min-h-screen flex flex-col bg-transparent text-[var(--text-primary)]">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      <header className="sticky top-0 z-30 border-b border-[var(--border-subtle)] bg-[var(--rail-bg)] backdrop-blur-xl">
        <div className="mx-auto flex h-18 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6">
          <Link to="/" className="shrink-0 rounded-xl">
            <BrandMark />
          </Link>

          <div className="flex items-center gap-2.5">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label={
                resolved === "dark"
                  ? "Switch to light theme"
                  : "Switch to dark theme"
              }
              className="obsidian-well inline-flex h-10 w-10 items-center justify-center rounded-xl text-[var(--text-secondary)] transition-colors hover:text-[var(--brand)] cursor-pointer"
            >
              {resolved === "dark" ? (
                <Sun className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Moon className="h-4 w-4" aria-hidden="true" />
              )}
            </button>

            <div className="hidden md:flex items-center gap-2.5">
              <Link
                to="/login"
                className="rounded-full px-4 py-1.5 text-sm font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              >
                Sign in
              </Link>
              <Link
                to="/register"
                className="obsidian-pill-btn rounded-full px-4 py-2 text-sm font-semibold"
              >
                Create account
              </Link>
            </div>

            <button
              type="button"
              onClick={() => setMobileMenuOpen((v) => !v)}
              aria-label={mobileMenuOpen ? "Close menu" : "Open menu"}
              aria-expanded={mobileMenuOpen}
              className="obsidian-well inline-flex md:hidden h-10 w-10 items-center justify-center rounded-xl text-[var(--text-secondary)] cursor-pointer"
            >
              {mobileMenuOpen ? (
                <X className="h-4 w-4" aria-hidden="true" />
              ) : (
                <Menu className="h-4 w-4" aria-hidden="true" />
              )}
            </button>
          </div>
        </div>

        {mobileMenuOpen && (
          <nav
            aria-label="Mobile"
            className="md:hidden border-t border-[var(--border-subtle)] px-4 py-3 space-y-2"
          >
            <Link
              to="/login"
              onClick={() => setMobileMenuOpen(false)}
              className="flex items-center gap-2 rounded-xl px-4 py-2 text-sm font-medium text-[var(--text-secondary)] hover:bg-[var(--bg-surface-muted)]"
            >
              <LayoutDashboard className="h-4 w-4" aria-hidden="true" />
              <span>Sign in</span>
            </Link>
            <Link
              to="/register"
              onClick={() => setMobileMenuOpen(false)}
              className="obsidian-pill-btn block rounded-full px-4 py-2 text-center text-sm font-semibold"
            >
              Create account
            </Link>
            <Button
              variant="ghost"
              size="sm"
              className="w-full justify-start"
              onClick={() => {
                toggleTheme();
                setMobileMenuOpen(false);
              }}
            >
              {resolved === "dark" ? "Light theme" : "Dark theme"}
            </Button>
          </nav>
        )}
      </header>

      <main id="main-content" className="flex-1">
        {children}
      </main>

      <footer className="border-t border-[var(--border-subtle)]">
        <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 py-6 text-xs text-[var(--text-muted)] sm:flex-row sm:items-center sm:justify-between sm:px-6">
          <p>VeritasAI — AI-assisted image and caption verification.</p>
          <p>
            Results are investigative aids, not definitive proof of authenticity.
          </p>
        </div>
      </footer>
    </div>
  );
}
