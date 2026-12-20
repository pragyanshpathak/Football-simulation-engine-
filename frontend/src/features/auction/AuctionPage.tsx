import { PlaceholderPage } from "../../components/PlaceholderPage";

export function AuctionPage() {
  return (
    <PlaceholderPage
      title="Auction"
      subtitle="Multiplayer fantasy auction rooms, drafts and trading."
      phase="Phase 7"
      description="The multiplayer auction mode will live here, reusing the existing auction engine, LAN/browser rooms and trading centre behind this navigation."
      features={[
        "Local and online auction rooms",
        "Draft, bidding and trading centre",
        "Auction tournaments and season stats",
      ]}
    />
  );
}
