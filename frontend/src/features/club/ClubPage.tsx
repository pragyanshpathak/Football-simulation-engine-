import { PlaceholderPage } from "../../components/PlaceholderPage";

export function ClubPage() {
  return (
    <PlaceholderPage
      title="Club"
      subtitle="Club overview, finances, staff and facilities."
      phase="Phase 2"
      description="The club hub will live here: identity and history cards, finances, staff and scouting teams, facilities and squad news — populated from your career state."
      features={[
        "Club overview, history and honours",
        "Finances, budgets and contract expiry overview",
        "Staff, scouts and facilities",
      ]}
    />
  );
}
