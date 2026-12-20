import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./app/AppShell";
import { DashboardPage } from "./features/dashboard/DashboardPage";
import { SquadPage } from "./features/squad/SquadPage";
import { TacticsPage } from "./features/tactics/TacticsPage";
import { TransfersPage } from "./features/transfers/TransfersPage";
import { CompetitionsPage } from "./features/competitions/CompetitionsPage";
import { ClubPage } from "./features/club/ClubPage";
import { MatchdayPage } from "./features/matchday/MatchdayPage";
import { AuctionPage } from "./features/auction/AuctionPage";
import { SettingsPage } from "./features/settings/SettingsPage";
import { DatabaseExplorerPage } from "./features/database/DatabaseExplorerPage";
import { NewCareerPage } from "./features/newcareer/NewCareerPage";

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route element={<AppShell />}>
          <Route index element={<DashboardPage />} />
          <Route path="squad" element={<SquadPage />} />
          <Route path="tactics" element={<TacticsPage />} />
          <Route path="transfers" element={<TransfersPage />} />
          <Route path="competitions" element={<CompetitionsPage />} />
          <Route path="club" element={<ClubPage />} />
          <Route path="matchday" element={<MatchdayPage />} />
          <Route path="auction" element={<AuctionPage />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="database" element={<DatabaseExplorerPage />} />
          <Route path="new-career" element={<NewCareerPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </BrowserRouter>
  );
}
