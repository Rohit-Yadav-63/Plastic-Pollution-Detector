import { useLocation, useNavigate } from "react-router-dom";
import { LogOut } from "lucide-react";
import Button from "../common/Button";
import useAuth from "../../hooks/useAuth";
const titles = {
  "/": "Dashboard",
  "/analyze": "Analyze image",
  "/history": "Analysis history",
  "/about": "About project",
  "/settings": "Settings",
};
export default function Header() {
  const { pathname } = useLocation(),
    navigate = useNavigate(),
    { user, logout, busy } = useAuth(),
    title = pathname.startsWith("/results/")
      ? "Analysis results"
      : titles[pathname] || "Plastic Pollution Analyzer";
  async function signOut() {
    await logout();
    navigate("/login", { replace: true });
  }
  return (
    <header className="flex min-h-[72px] items-center justify-between gap-3 border-b border-line bg-white px-4 sm:px-6">
      <div>
        <p className="text-xs text-slate-400">Plastic Pollution Analyzer</p>
        <h1 className="text-sm font-semibold">{title}</h1>
      </div>
      <div className="flex items-center gap-2 sm:gap-4">
        {/* <span className="hidden rounded-full border border-[#dcebe2] bg-[#f5faf6] px-3 py-1.5 text-xs font-medium text-forest sm:inline">
          Demo workspace
        </span> */}
        <span className="hidden max-w-32 truncate text-xs text-slate-500 md:inline">
          {user?.fullName || user?.email}
        </span>
        <Button
          variant="secondary"
          className="px-2.5 sm:px-3"
          onClick={signOut}
          loading={busy}
          aria-label="Log out"
        >
          <LogOut size={16} />
          <span className="hidden sm:inline">Log out</span>
        </Button>
      </div>
    </header>
  );
}
