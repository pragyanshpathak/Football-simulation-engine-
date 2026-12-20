import { PlaceholderPage } from "../../components/PlaceholderPage";

export function MatchdayPage() {
  return (
    <PlaceholderPage
      title="Matchday"
      subtitle="Watch the frozen spatial simulation unfold live in 2D."
      phase="Phase 5"
      description="The live match presentation will live here: animated 22-player pitch driven by the real simulation, scoreboard and clock, match events and statistics, live tactical adjustments, substitutions and speed controls with pause."
      features={[
        "Live 2D pitch with all 22 players and the ball",
        "Scoreboard, clock, statistics and event feed",
        "Live tactics adjustments and substitutions",
        "Pause, resume and speed controls",
      ]}
    />
  );
}
