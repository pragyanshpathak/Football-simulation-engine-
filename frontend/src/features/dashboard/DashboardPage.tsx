import { useCareer } from "../../app/AppShell";
import { Card } from "../../components/Card";
import { LoadingState } from "../../components/LoadingState";
import { CareerDashboardPage } from "./CareerDashboardPage";
import { EntryView } from "./EntryView";

/**
 * Home route: entry screen when no career is active, the real manager
 * career dashboard once one is created/loaded. The Phase 1 database
 * explorer lives at /database and is unchanged.
 */
export function DashboardPage() {
  const career = useCareer();

  if (career.status === null) {
    return (
      <Card>
        <LoadingState rows={5} />
      </Card>
    );
  }
  return career.status.active ? <CareerDashboardPage /> : <EntryView />;
}
