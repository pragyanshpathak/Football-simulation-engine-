import {
  ArrowLeftRight,
  Building2,
  Gavel,
  Home,
  LayoutGrid,
  MonitorPlay,
  Settings,
  Trophy,
  Users,
  type LucideIcon,
} from "lucide-react";
import { NavLink } from "react-router-dom";
import { NAV_SECTIONS } from "./navigation";
import { clubInitials } from "./AppShell";

const ICONS: Record<string, LucideIcon> = {
  home: Home,
  users: Users,
  "layout-grid": LayoutGrid,
  "arrow-left-right": ArrowLeftRight,
  trophy: Trophy,
  building: Building2,
  "monitor-play": MonitorPlay,
  gavel: Gavel,
  settings: Settings,
};

export function Sidebar({ club }: { club: string }) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-mark">69</div>
        <div className="brand-text">
          <div className="brand-name">FIFA-69</div>
          <div className="brand-sub">Manager</div>
        </div>
      </div>
      <nav className="nav-list" aria-label="Main navigation">
        {NAV_SECTIONS.map((section) => {
          const Icon = ICONS[section.icon] ?? Home;
          return (
            <NavLink
              key={section.path}
              to={section.path}
              end={section.path === "/"}
              className={({ isActive }) => `nav-item${isActive ? " active" : ""}`}
            >
              <Icon size={18} />
              <span className="nav-label">{section.label}</span>
            </NavLink>
          );
        })}
      </nav>
      <div className="club-tile">
        <div className="club-tile-badge">{clubInitials(club)}</div>
        <div className="club-tile-text">
          <div className="club-tile-name">{club}</div>
          <div className="club-tile-sub">Selected club</div>
        </div>
      </div>
      <div className="sidebar-footer">FIFA-69 · Simulation v3.0</div>
    </aside>
  );
}
