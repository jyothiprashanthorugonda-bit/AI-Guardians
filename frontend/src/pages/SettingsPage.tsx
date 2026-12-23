import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { LogOut, Monitor, Moon, Sun, Trash2 } from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { useTheme } from "../contexts/ThemeContext";
import { api, ApiClientError } from "../lib/api";
import type { ThemePreference } from "../lib/theme";
import { Alert } from "../components/ui/Alert";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { Input } from "../components/ui/Input";

const themeOptions: Array<{
  value: ThemePreference;
  label: string;
  icon: typeof Sun;
}> = [
  { value: "system", label: "System", icon: Monitor },
  { value: "light", label: "Light", icon: Sun },
  { value: "dark", label: "Dark", icon: Moon },
];

export function SettingsPage() {
  const { user, setUser, logout } = useAuth();
  const { preference, setPreference } = useTheme();
  const navigate = useNavigate();

  const [name, setName] = useState(user?.name ?? "");
  const [profileStatus, setProfileStatus] = useState<{
    type: "success" | "error";
    message: string;
  } | null>(null);
  const [savingProfile, setSavingProfile] = useState(false);

  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [passwordStatus, setPasswordStatus] = useState<{
    type: "success" | "error";
    message: string;
  } | null>(null);
  const [savingPassword, setSavingPassword] = useState(false);

  const [deletePassword, setDeletePassword] = useState("");
  const [deleteError, setDeleteError] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);

  const handleProfileSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setProfileStatus(null);
    if (!name.trim()) {
      setProfileStatus({ type: "error", message: "Name cannot be blank." });
      return;
    }
    setSavingProfile(true);
    try {
      const updated = await api.updateProfile({ name: name.trim() });
      setUser(updated);
      setName(updated.name);
      setProfileStatus({ type: "success", message: "Profile updated." });
    } catch (err) {
      setProfileStatus({
        type: "error",
        message:
          err instanceof ApiClientError
            ? err.message
            : "Could not update profile.",
      });
    } finally {
      setSavingProfile(false);
    }
  };

  const handlePasswordSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setPasswordStatus(null);
    if (newPassword.length < 8) {
      setPasswordStatus({
        type: "error",
        message: "New password must be at least 8 characters.",
      });
      return;
    }
    setSavingPassword(true);
    try {
      await api.changePassword({
        current_password: currentPassword,
        new_password: newPassword,
      });
      setCurrentPassword("");
      setNewPassword("");
      setPasswordStatus({
        type: "success",
        message: "Password updated. Other active sessions were signed out.",
      });
    } catch (err) {
      setPasswordStatus({
        type: "error",
        message:
          err instanceof ApiClientError
            ? err.message
            : "Could not change password.",
      });
    } finally {
      setSavingPassword(false);
    }
  };

  const handleDeleteAccount = async (e: FormEvent) => {
    e.preventDefault();
    setDeleteError(null);
    if (!deletePassword) {
      setDeleteError("Enter your password to confirm account deletion.");
      return;
    }
    setDeleting(true);
    try {
      await api.deleteAccount({ password: deletePassword });
      setUser(null);
      navigate("/", { replace: true });
    } catch (err) {
      setDeleteError(
        err instanceof ApiClientError
          ? err.message
          : "Could not delete account.",
      );
    } finally {
      setDeleting(false);
    }
  };

  const handleLogout = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  return (
    <div className="mx-auto max-w-3xl px-4 py-8 sm:px-6 space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">
          Settings
        </h1>
        <p className="text-sm text-[var(--text-muted)]">
          Manage your profile, password, appearance, and account lifecycle.
        </p>
      </div>

      <Card className="p-6 space-y-4">
        <h2 className="text-base font-semibold text-[var(--text-primary)]">
          Profile
        </h2>
        {profileStatus && (
          <Alert variant={profileStatus.type}>{profileStatus.message}</Alert>
        )}
        <form onSubmit={handleProfileSubmit} className="space-y-4">
          <Input
            id="settings-email"
            label="Email address"
            type="email"
            value={user?.email ?? ""}
            disabled
          />
          <Input
            id="settings-name"
            label="Full name"
            type="text"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
          />
          <Button type="submit" loading={savingProfile}>
            Save changes
          </Button>
        </form>
      </Card>

      <Card className="p-6 space-y-4">
        <h2 className="text-base font-semibold text-[var(--text-primary)]">
          Appearance
        </h2>
        <div
          role="radiogroup"
          aria-label="Color theme"
          className="grid grid-cols-3 gap-2 max-w-sm"
        >
          {themeOptions.map(({ value, label, icon: Icon }) => {
            const active = preference === value;
            return (
              <button
                key={value}
                type="button"
                role="radio"
                aria-checked={active}
                onClick={() => setPreference(value)}
                className={`flex items-center justify-center gap-2 rounded-2xl border px-3 py-2.5 text-sm font-medium transition-all cursor-pointer ${
                  active
                    ? "nav-active-glow"
                    : "obsidian-well text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                <Icon className="h-4 w-4" aria-hidden="true" />
                <span>{label}</span>
              </button>
            );
          })}
        </div>
      </Card>

      <Card className="p-6 space-y-4">
        <h2 className="text-base font-semibold text-[var(--text-primary)]">
          Change password
        </h2>
        {passwordStatus && (
          <Alert variant={passwordStatus.type}>{passwordStatus.message}</Alert>
        )}
        <form onSubmit={handlePasswordSubmit} className="space-y-4">
          <Input
            id="settings-current-password"
            type="password"
            label="Current password"
            autoComplete="current-password"
            value={currentPassword}
            onChange={(e) => setCurrentPassword(e.target.value)}
            required
          />
          <Input
            id="settings-new-password"
            type="password"
            label="New password"
            autoComplete="new-password"
            hint="At least 8 characters."
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            required
          />
          <Button type="submit" loading={savingPassword}>
            Update password
          </Button>
        </form>
      </Card>

      <Card className="p-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-base font-semibold text-[var(--text-primary)]">
            Session
          </h2>
          <p className="text-sm text-[var(--text-muted)]">
            Sign out and revoke the current session token on the server.
          </p>
        </div>
        <Button variant="secondary" onClick={handleLogout}>
          <LogOut className="h-4 w-4" aria-hidden="true" />
          <span>Log out</span>
        </Button>
      </Card>

      <Card className="border-[#fca5a5] dark:border-[#991b1b] p-6 space-y-4">
        <div className="space-y-1">
          <h2 className="text-base font-semibold text-[#991b1b] dark:text-[#fca5a5]">
            Delete account
          </h2>
          <p className="text-sm text-[var(--text-secondary)]">
            Permanently deletes your account, reports, and uploaded image files.
            This action cannot be undone.
          </p>
        </div>
        {deleteError && <Alert variant="error">{deleteError}</Alert>}
        <form onSubmit={handleDeleteAccount} className="space-y-4">
          <Input
            id="settings-delete-password"
            type="password"
            label="Confirm password"
            autoComplete="current-password"
            value={deletePassword}
            onChange={(e) => setDeletePassword(e.target.value)}
            required
          />
          <Button type="submit" variant="danger" loading={deleting}>
            <Trash2 className="h-4 w-4" aria-hidden="true" />
            <span>Delete my account</span>
          </Button>
        </form>
      </Card>
    </div>
  );
}
