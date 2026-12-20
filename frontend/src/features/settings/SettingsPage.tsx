import { PlaceholderPage } from "../../components/PlaceholderPage";

export function SettingsPage() {
  return (
    <PlaceholderPage
      title="Settings"
      subtitle="Application preferences and save management."
      phase="Phase 8"
      description="Settings will live here: display and simulation-speed preferences, save-game management (existing JSON saves with integrity checks), and application information."
      features={[
        "Display and match-speed preferences",
        "Save, load and delete career games",
        "About and version information",
      ]}
    />
  );
}
