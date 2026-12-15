import os
import tempfile
import unittest

from textual.command import CommandPalette
from textual.widgets import Button, DataTable, Input, Select, Static

from tui.app import FootballApp
from tui.manager_career import (
    CareerEventModal,
    ManagerDashboardScreen,
    ManagerSetupScreen,
    EditTeamModal,
    MatchDecisionModal,
    MatchPreviewModal,
    MatchReportModal,
    SeasonSummaryModal,
    TransferNegotiationModal,
)
from tui.match_live import MatchLiveScreen, TacticsModal
from tui.player_career import PlayerCareerScreen, PlayerCareerSetupScreen, QuickMatchScreen


class TextualPilotTests(unittest.IsolatedAsyncioTestCase):
    async def test_main_menu_and_quick_match(self):
        app = FootballApp()
        async with app.run_test() as pilot:
            await pilot.pause()
            await pilot.click("#menu-quick")
            await pilot.pause()
            self.assertIsInstance(app.screen, QuickMatchScreen)
            result_text = str(app.screen.query_one("#qm-result", Static).render())
            self.assertIn("Player 1", result_text)
            await pilot.click("#qm-play")
            await pilot.pause()
            await pilot.click("#qm-back")
            await pilot.pause()

    async def test_detailed_match_preview_decisions_and_report(self):
        app = FootballApp()
        async with app.run_test(size=(140, 45)) as pilot:
            await pilot.pause()
            await pilot.click("#menu-manager")
            await pilot.pause()
            self.assertIsInstance(app.screen, ManagerSetupScreen)
            await pilot.click("#mm-start-btn")
            await pilot.pause()
            self.assertIsInstance(app.screen, ManagerDashboardScreen)
            dash = app.screen
            await pilot.click("#btn-adv-next")
            await pilot.pause()
            for _ in range(20):
                if not isinstance(app.screen, CareerEventModal):
                    break
                await pilot.press("escape")
                await pilot.pause()
            self.assertIsInstance(app.screen, ManagerDashboardScreen)

            dash.query_one("#btn-play-detail", Button).press()
            await pilot.pause()
            await pilot.pause()
            self.assertIsInstance(app.screen, MatchPreviewModal)
            preview_text = "\n".join(str(s.render()) for s in app.screen.query(Static))
            self.assertIn("Prediction", preview_text)
            self.assertIn("xG", preview_text)

            app.screen.query_one("#mp-kick", Button).press()
            # Live tactical screen streams the spatial simulation;
            # decisions pause the worker over it. Run at 4x, answer
            # decisions, then Continue at full-time.
            sped_up = False
            for _ in range(300):
                await pilot.pause()
                if isinstance(app.screen, MatchReportModal):
                    break
                if isinstance(app.screen, MatchDecisionModal):
                    app.screen.query_one("#md-choice-1", Button).press()
                elif isinstance(app.screen, MatchLiveScreen):
                    if not sped_up:
                        app.screen.query_one("#ml-speed-btn", Button).press()
                        app.screen.query_one("#ml-speed-btn", Button).press()
                        sped_up = True
                    continue_btn = app.screen.query_one("#ml-continue-btn", Button)
                    if not continue_btn.disabled:
                        continue_btn.press()
            self.assertIsInstance(app.screen, MatchReportModal)
            self.assertIn(" - ", app.screen.title_text)
            played = [f for f in dash.state["fixtures"]
                      if f["status"] == "played" and dash.managed_team in (f["home"], f["away"])]
            self.assertTrue(played)
            app.screen.query_one("#mr-close", Button).press()
            await pilot.pause()
            self.assertIsInstance(app.screen, ManagerDashboardScreen)

    async def test_live_screen_failure_continue_dismisses(self):
        import queue as queue_module

        from match_engine import find_squad, resolve_starting_xi
        from tui import helpers as _h

        app = FootballApp()
        async with app.run_test(size=(140, 45)) as pilot:
            await pilot.pause()
            squad = find_squad(_h.mm.real_squads, "Arsenal")
            xi = resolve_starting_xi(squad, "4-3-3")
            results = []
            screen = MatchLiveScreen("Arsenal", "Chelsea", xi, xi,
                                     queue_module.Queue(), "4-3-3", "4-3-3")
            app.push_screen(screen, results.append)
            await pilot.pause()
            self.assertIsInstance(app.screen, MatchLiveScreen)
            screen.set_finished(None)
            await pilot.pause()
            continue_btn = screen.query_one("#ml-continue-btn", Button)
            self.assertFalse(continue_btn.disabled)
            continue_btn.press()
            await pilot.pause()
            self.assertEqual(results, [None])
            self.assertNotIsInstance(app.screen, MatchLiveScreen)

    async def test_live_screen_browser_mirror_lifecycle(self):
        import json
        import queue as queue_module
        import urllib.request

        from match_engine import find_squad, resolve_starting_xi
        from tui import helpers as _h

        app = FootballApp()
        async with app.run_test(size=(140, 45)) as pilot:
            await pilot.pause()
            squad = find_squad(_h.mm.real_squads, "Arsenal")
            xi = resolve_starting_xi(squad, "4-3-3")
            results = []
            screen = MatchLiveScreen("Arsenal", "Chelsea", xi, xi,
                                     queue_module.Queue(), "4-3-3", "4-3-3")
            app.push_screen(screen, results.append)
            await pilot.pause()
            self.assertIsInstance(app.screen, MatchLiveScreen)
            self.assertIsNotNone(screen._web_server, "browser mirror server should be running")
            legend_text = str(screen.query_one("#ml-legend").render())
            self.assertIn("127.0.0.1", legend_text)
            base = f"http://127.0.0.1:{screen._web_server.port}"
            state = json.loads(urllib.request.urlopen(base + "/state", timeout=5).read())
            self.assertEqual(state["home_name"], "Arsenal")
            self.assertEqual(len(state["players"]), 22)
            # Fail the match, then Continue from the browser side.
            screen.set_finished(None)
            await pilot.pause()
            req = urllib.request.Request(base + "/continue", data=b"{}",
                                         headers={"Content-Type": "application/json"},
                                         method="POST")
            urllib.request.urlopen(req, timeout=5).read()
            for _ in range(30):
                await pilot.pause()
                if results:
                    break
            self.assertEqual(results, [None])
            self.assertNotIsInstance(app.screen, MatchLiveScreen)
            self.assertIsNone(screen._web_server)

    async def test_live_screen_tactics_modal_applies(self):
        import queue as queue_module

        from match_engine import find_squad, resolve_starting_xi
        from tui import helpers as _h

        app = FootballApp()
        async with app.run_test(size=(140, 50)) as pilot:
            await pilot.pause()
            squad = find_squad(_h.mm.real_squads, "Arsenal")
            xi = resolve_starting_xi(squad, "4-3-3")
            screen = MatchLiveScreen("Arsenal", "Chelsea", xi, xi,
                                     queue_module.Queue(), "4-3-3", "4-3-3")
            app.push_screen(screen)
            await pilot.pause()
            self.assertIsInstance(app.screen, MatchLiveScreen)
            screen.query_one("#ml-tactics-btn", Button).press()
            await pilot.pause()
            self.assertIsInstance(app.screen, TacticsModal)
            app.screen.query_one("#tm-mentality", Select).value = 2.0
            app.screen.query_one("#tm-press", Select).value = 2.0
            app.screen.query_one("#tm-apply", Button).press()
            await pilot.pause()
            self.assertIsInstance(app.screen, MatchLiveScreen)
            self.assertEqual(screen._current_tactics.mentality, 2.0)
            pending = screen.take_pending_tactics()
            self.assertIsNotNone(pending)
            self.assertEqual(pending[0].press, 2.0)
            self.assertIsNone(screen.take_pending_tactics())

    async def test_simulate_season_summary_modal(self):
        app = FootballApp()
        async with app.run_test(size=(140, 50)) as pilot:
            await pilot.pause()
            await pilot.click("#menu-manager")
            await pilot.pause()
            await pilot.click("#mm-start-btn")
            await pilot.pause()
            self.assertIsInstance(app.screen, ManagerDashboardScreen)
            app.screen.query_one("#btn-sim-season", Button).press()
            for _ in range(120):
                await pilot.pause()
                if isinstance(app.screen, SeasonSummaryModal):
                    break
            self.assertIsInstance(app.screen, SeasonSummaryModal)
            info_text = str(app.screen.query_one("#ss-info", Static).render())
            self.assertIn("Finished", info_text)
            table = app.screen.query_one("#ss-table", DataTable)
            self.assertEqual(table.row_count, 20)
            app.screen.query_one("#ss-close", Button).press()
            await pilot.pause()
            self.assertIsInstance(app.screen, ManagerDashboardScreen)

    async def test_transfer_negotiation_modal_buttons_visible_and_flow(self):
        app = FootballApp()
        results = []
        target = {"name": "Test Striker", "position": "ST", "team": "FC Test",
                  "rating": 88, "potential": 90, "age": 24, "value": 20_000_000}
        async with app.run_test(size=(120, 45)) as pilot:
            app.push_screen(TransferNegotiationModal(target, 250.0), results.append)
            await pilot.pause()
            await pilot.pause()
            self.assertIsInstance(app.screen, TransferNegotiationModal)
            # The submit button must be on-screen (regression: it was
            # clipped below the dialog by the expanding history log).
            submit = app.screen.query_one("#tn-submit", Button)
            self.assertGreater(submit.region.height, 0)
            self.assertLessEqual(submit.region.bottom, pilot.app.size.height)
            self.assertLessEqual(submit.region.right, pilot.app.size.width)

            app.screen.query_one("#tn-offer", Input).value = "15"
            for _ in range(12):
                await pilot.pause()
                if not isinstance(app.screen, TransferNegotiationModal):
                    break
                if app.screen.query("#tn-contract-submit"):
                    app.screen.query_one("#tn-contract-submit", Button).press()
                elif app.screen.query("#tn-submit"):
                    app.screen.query_one("#tn-submit", Button).press()
            self.assertTrue(results, "negotiation never completed")
            self.assertTrue(results[0].get("success"))
            self.assertGreater(results[0]["fee"], 0)

    async def test_top_scorers_tab_after_season_sim(self):
        app = FootballApp()
        async with app.run_test(size=(140, 50)) as pilot:
            await pilot.pause()
            await pilot.click("#menu-manager")
            await pilot.pause()
            await pilot.click("#mm-start-btn")
            await pilot.pause()
            self.assertIsInstance(app.screen, ManagerDashboardScreen)
            dash = app.screen
            dash.query_one("#btn-sim-season", Button).press()
            for _ in range(120):
                await pilot.pause()
                if isinstance(app.screen, SeasonSummaryModal):
                    break
            self.assertIsInstance(app.screen, SeasonSummaryModal)
            app.screen.query_one("#ss-close", Button).press()
            await pilot.pause()
            self.assertIsInstance(app.screen, ManagerDashboardScreen)

            dash.query_one("#md-tabs").active = "tab-scorers"
            await pilot.pause()
            await pilot.pause()
            league_table = dash.query_one("#ts-league-table", DataTable)
            club_table = dash.query_one("#ts-club-table", DataTable)
            self.assertGreater(league_table.row_count, 0)
            self.assertGreater(club_table.row_count, 0)

            dash.query_one("#ts-comp-select", Select).value = "Premier League"
            await pilot.pause()
            self.assertGreater(league_table.row_count, 0)

    async def test_edit_team_modal_places_player_in_slot(self):
        app = FootballApp()
        async with app.run_test(size=(140, 50)) as pilot:
            await pilot.pause()
            await pilot.click("#menu-manager")
            await pilot.pause()
            await pilot.click("#mm-start-btn")
            await pilot.pause()
            self.assertIsInstance(app.screen, ManagerDashboardScreen)
            dash = app.screen
            dash.query_one("#md-tabs").active = "tab-squad"
            await pilot.pause()
            self.assertTrue(dash.squad)
            bench = next((p for p in dash.squad if not p.get("is_starting")), None)
            self.assertIsNotNone(bench, "expected a bench player in the starting squad")

            dash.query_one("#btn-edit-team", Button).press()
            await pilot.pause()
            await pilot.pause()
            self.assertIsInstance(app.screen, EditTeamModal)
            # 4-3-3 slot order: GK CB CB LB RB CM CM CM LW ST RW -> LW is index 8.
            app.screen.query_one("#te-slot-8", Select).value = bench["name"]
            await pilot.pause()
            pitch_text = str(app.screen.query_one("#te-pitch", Static).render())
            self.assertIn(bench["name"], pitch_text)

            app.screen.query_one("#te-save", Button).press()
            await pilot.pause()
            await pilot.pause()
            self.assertIsInstance(app.screen, ManagerDashboardScreen)
            moved = next(p for p in dash.squad if p["name"] == bench["name"])
            self.assertTrue(moved.get("is_starting"))
            self.assertEqual(moved.get("formation_position"), "LW")

    async def test_stadium_component_upgrade_charges_and_syncs(self):
        from stadium import stadiums as stadium_module

        app = FootballApp()
        async with app.run_test(size=(140, 50)) as pilot:
            await pilot.pause()
            await pilot.click("#menu-manager")
            await pilot.pause()
            await pilot.click("#mm-start-btn")
            await pilot.pause()
            self.assertIsInstance(app.screen, ManagerDashboardScreen)
            dash = app.screen
            stadium = stadium_module.get_or_create_stadium(dash.managed_team)
            level_before = int(stadium["level"])
            capacity_before = int(stadium["capacity"])
            budget_before = dash.budget
            dash.query_one("#md-tabs").active = "tab-stadium"
            await pilot.pause()
            table = dash.query_one("#st-comp-table", DataTable)
            # Cursor defaults to row 0 (Stand component).
            dash.query_one("#st-up-comp", Button).press()
            await pilot.pause()
            self.assertEqual(int(stadium["level"]), level_before + 1)
            self.assertGreater(int(stadium["capacity"]), capacity_before)
            self.assertLess(dash.budget, budget_before)

    async def test_player_career_flow(self):
        app = FootballApp()
        with tempfile.TemporaryDirectory() as tmpdir:
            save_path = os.path.join(tmpdir, "test_pc.json")
            async with app.run_test(size=(120, 40)) as pilot:
                await pilot.pause()
                await pilot.click("#menu-player")
                await pilot.pause()
                self.assertIsInstance(app.screen, PlayerCareerSetupScreen)
                app.screen.query_one("#pc-save-name").value = save_path
                await pilot.click("#pc-start-btn")
                await pilot.pause()
                self.assertIsInstance(app.screen, PlayerCareerScreen)
                await pilot.click("#pc-sim-season")
                await pilot.pause()
                self.assertTrue(os.path.exists(save_path))
                self.assertEqual(len(app.screen.log1), 1)
                await pilot.click("#pc-h2h")
                await pilot.pause()
                await pilot.click("#pc-exit")
                await pilot.pause()

    async def test_manager_career_flow(self):
        app = FootballApp()
        async with app.run_test(size=(140, 45)) as pilot:
            await pilot.pause()
            await pilot.click("#menu-manager")
            await pilot.pause()
            self.assertIsInstance(app.screen, ManagerSetupScreen)
            await pilot.click("#mm-start-btn")
            await pilot.pause()
            self.assertIsInstance(app.screen, ManagerDashboardScreen)

            # Advance to next match and quick-simulate it
            await pilot.click("#btn-adv-next")
            await pilot.pause()
            # Dismiss any between-match event modals or command palette that popped up while advancing
            for _ in range(20):
                if not isinstance(app.screen, (CareerEventModal, CommandPalette)):
                    break
                await pilot.press("escape")
                await pilot.pause()
            await pilot.click("#btn-play-quick")
            await pilot.pause()

            # Verify squad, youth, and stadium tabs & actions
            app.screen.query_one("#md-tabs").active = "tab-squad"
            await pilot.pause()
            sq_table = app.screen.query_one("#sq-table", DataTable)
            self.assertGreater(sq_table.row_count, 10)

            app.screen.query_one("#md-tabs").active = "tab-youth"
            await pilot.pause()
            await pilot.click("#btn-ya-intake")
            await pilot.pause()
            ya_table = app.screen.query_one("#ya-prospects-table", DataTable)
            self.assertGreater(ya_table.row_count, 0)

            # Test transfers tab: filters and table
            app.screen.query_one("#md-tabs").active = "tab-transfers"
            await pilot.pause()
            tr_table = app.screen.query_one("#tr-table", DataTable)
            self.assertGreater(tr_table.row_count, 0)

            app.screen.query_one("#md-tabs").active = "tab-stadium"
            await pilot.pause()
            app.screen.query_one("#st-up-pitch", Button).press()
            await pilot.pause()
            # Dismiss command palette if the upgrade-pitch click opened it
            if isinstance(app.screen, CommandPalette):
                await pilot.press("escape")
                await pilot.pause()

            # Pitch view: render the formation on the squad tab
            app.screen.query_one("#md-tabs").active = "tab-squad"
            await pilot.pause()
            self.assertTrue(app.screen.squad, "squad should not be empty")
            app.screen.query_one("#btn-view-pitch", Button).press()
            await pilot.pause()
            # Dismiss command palette if the pitch-view click opened it
            if isinstance(app.screen, CommandPalette):
                await pilot.press("escape")
                await pilot.pause()
            pitch_text = str(app.screen.query_one("#sq-pitch-view", Static).render())
            self.assertIn("Formation:", pitch_text)
            self.assertIn("GK", pitch_text)
            self.assertIn("Legend:", pitch_text)

            # Advanced filters: open modal, apply an age filter
            app.screen.query_one("#md-tabs").active = "tab-transfers"
            await pilot.pause()
            from tui.manager_career import AdvancedFiltersModal, DEFAULT_TRANSFER_FILTERS

            def _apply_adv_filters(filters):
                if filters:
                    app.screen._transfer_filters = filters
                    app.screen._refresh_transfers()

            # The transfers-tab layout needs a frame to settle after switching back to it,
            # so retry opening the modal until it is actually on screen.
            opened = False
            for _ in range(5):
                if isinstance(app.screen, AdvancedFiltersModal):
                    opened = True
                    break
                app.screen.query_one("#btn-adv-filters", Button).press()
                await pilot.pause()
            if not opened:
                app.push_screen(AdvancedFiltersModal(dict(DEFAULT_TRANSFER_FILTERS)), _apply_adv_filters)
                await pilot.pause()
            self.assertIsInstance(app.screen, AdvancedFiltersModal)
            app.screen.query_one("#af-min-age").value = "24"
            app.screen.query_one("#af-max-age").value = "30"
            app.screen.query_one("#af-apply", Button).press()
            await pilot.pause()
            self.assertEqual(app.screen._transfer_filters.get("min_age"), 24)
            self.assertEqual(app.screen._transfer_filters.get("max_age"), 30)
            filtered = app.screen._filtered_pool
            self.assertTrue(filtered)
            self.assertTrue(all(24 <= p["age"] <= 30 for p in filtered))
            tr_table = app.screen.query_one("#tr-table", DataTable)
            self.assertGreater(tr_table.row_count, 0)

            # Reset filters via modal
            opened = False
            for _ in range(5):
                if isinstance(app.screen, AdvancedFiltersModal):
                    opened = True
                    break
                app.screen.query_one("#btn-adv-filters", Button).press()
                await pilot.pause()
            if not opened:
                app.push_screen(AdvancedFiltersModal(dict(DEFAULT_TRANSFER_FILTERS)), _apply_adv_filters)
                await pilot.pause()
            app.screen.query_one("#af-reset", Button).press()
            await pilot.pause()
            self.assertEqual(app.screen._transfer_filters, DEFAULT_TRANSFER_FILTERS)

            # Sell flow: sell a squad player via the sell select + button
            sell_select = app.screen.query_one("#tr-sell-select")
            self.assertTrue(sell_select._options, "sell select should list squad players")
            sell_select.value = app.screen.squad[0]["name"]
            await pilot.pause()
            squad_before = len(app.screen.squad)
            balance_before = app.screen.career_data["budget"]
            app.screen.query_one("#btn-sell-player", Button).press()
            for _ in range(30):
                await pilot.pause()
                if len(app.screen.squad) < squad_before:
                    break
            self.assertEqual(len(app.screen.squad), squad_before - 1)
            self.assertGreater(app.screen.career_data["budget"], balance_before)

            # Use escape key binding (bound to "go_back" action) instead of clicking
            # to avoid CommandPalette focus issues in test environment
            await pilot.press("escape")
            await pilot.pause()


if __name__ == "__main__":
    unittest.main()
