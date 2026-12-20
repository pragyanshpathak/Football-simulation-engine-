export interface NavSection {
  path: string;
  label: string;
  icon: string;
}

export const NAV_SECTIONS: NavSection[] = [
  { path: "/", label: "Home", icon: "home" },
  { path: "/squad", label: "Squad", icon: "users" },
  { path: "/tactics", label: "Tactics", icon: "layout-grid" },
  { path: "/transfers", label: "Transfers", icon: "arrow-left-right" },
  { path: "/competitions", label: "Competitions", icon: "trophy" },
  { path: "/club", label: "Club", icon: "building" },
  { path: "/matchday", label: "Matchday", icon: "monitor-play" },
  { path: "/auction", label: "Auction", icon: "gavel" },
  { path: "/settings", label: "Settings", icon: "settings" },
];

export function sectionForPath(pathname: string): NavSection {
  return NAV_SECTIONS.find((s) => s.path === pathname) ?? NAV_SECTIONS[0];
}
