import { useEffect, useState } from "react";
import { Bell, Moon, Sun, UserRound, Check } from "lucide-react";
import Button from "../components/common/Button";
import useAuth from "../hooks/useAuth";

const THEME_KEY = "plastic-pollution-analyzer.theme";
const NOTICE_KEY = "plastic-pollution-analyzer.notifications";

export default function Settings() {
  const { user, updateProfile } = useAuth();
  const [form, setForm] = useState({
    fullName: user?.fullName || "",
    email: user?.email || "",
  });
  const [theme, setTheme] = useState(() => localStorage.getItem(THEME_KEY) || "light");
  const [notifications, setNotifications] = useState(
    () => localStorage.getItem(NOTICE_KEY) !== "off",
  );
  const [message, setMessage] = useState("");

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem(THEME_KEY, theme);
  }, [theme]);

  function saveProfile(event) {
    event.preventDefault();
    const name = form.fullName.trim();
    const email = form.email.trim();
    if (!name || !email || !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) {
      setMessage("Enter a name and valid email address.");
      return;
    }
    updateProfile({ fullName: name, email });
    setMessage("Profile updated.");
  }

  function toggleNotifications() {
    const next = !notifications;
    setNotifications(next);
    localStorage.setItem(NOTICE_KEY, next ? "on" : "off");
  }

  return (
    <div className="max-w-3xl">
      <h2 className="page-title">Settings</h2>
      <p className="page-subtitle">
        Manage your profile and workspace appearance.
      </p>
      <section className="panel mt-6 p-5 sm:p-6">
        <div className="mb-5 flex items-center gap-3">
          <UserRound className="text-forest" size={20} />
          <div>
            <h3 className="section-title">Profile</h3>
            <p className="text-sm text-slate-500">
              Update your account details.
            </p>
          </div>
        </div>
        <form className="grid gap-4 sm:grid-cols-2" onSubmit={saveProfile}>
          <div>
            <label className="field-label" htmlFor="profile-name">
              Full name
            </label>
            <input
              id="profile-name"
              autoComplete="name"
              className="w-full rounded-xl border border-line bg-white px-3 py-2.5 text-sm text-ink outline-none focus:border-sage"
              value={form.fullName}
              onChange={(e) =>
                setForm({ ...form, fullName: e.target.value })
              }
            />
          </div>
          <div>
            <label className="field-label" htmlFor="profile-email">
              Email address
            </label>
            <input
              id="profile-email"
              type="email"
              autoComplete="email"
              className="w-full rounded-xl border border-line bg-white px-3 py-2.5 text-sm text-ink outline-none focus:border-sage"
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
            />
          </div>
          <div className="flex items-center gap-3 sm:col-span-2">
            <Button type="submit">Update profile</Button>
            {message && (
              <span role="status" className="flex items-center gap-1 text-sm text-forest">
                <Check size={15} />
                {message}
              </span>
            )}
          </div>
        </form>
      </section>
      <section className="panel mt-4 flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-3">
          {theme === "light" ? (
            <Sun className="text-forest" size={20} />
          ) : (
            <Moon className="text-forest" size={20} />
          )}
          <div>
            <h3 className="section-title">Appearance</h3>
            <p className="text-sm text-slate-500">
              Choose light or dark theme for the workspace.
            </p>
          </div>
        </div>
        <Button
          variant="secondary"
          onClick={() => setTheme(theme === "light" ? "dark" : "light")}
          aria-pressed={theme === "dark"}
        >
          {theme === "light" ? "Switch to dark" : "Switch to light"}
        </Button>
      </section>
      <section className="panel mt-4 flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-3">
          <Bell className="text-forest" size={20} />
          <div>
            <h3 className="section-title">Notifications</h3>
            <p className="text-sm text-slate-500">
              Enable in-app updates about your analysis activity.
            </p>
          </div>
        </div>
        <button
          type="button"
          role="switch"
          aria-label="Analysis notifications"
          aria-checked={notifications}
          onClick={toggleNotifications}
          className={`relative h-7 w-12 rounded-full transition ${notifications ? "bg-forest" : "bg-slate-300"}`}
        >
          <span
            className={`absolute top-1 h-5 w-5 rounded-full bg-white transition ${notifications ? "left-6" : "left-1"}`}
          />
        </button>
      </section>
    </div>
  );
}
