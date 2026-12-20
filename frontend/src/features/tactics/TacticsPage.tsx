import { PlaceholderPage } from "../../components/PlaceholderPage";

export function TacticsPage() {
  return (
    <PlaceholderPage
      title="Tactics"
      subtitle="Shape your team: formations, roles, duties and instructions."
      phase="Phase 4"
      description="An interactive pitch editor will live here. Drag players between positions, assign roles and duties, adjust mentality, tempo, pressing and width, apply tactical presets, and set individual instructions — all bound to the existing TacticsConfig the simulation already reads."
      features={[
        "Interactive formation pitch with drag-and-drop positioning",
        "Player roles and duties per position",
        "Team mentality, tempo, pressing and width controls",
        "Tactical presets and individual instructions",
      ]}
    />
  );
}
