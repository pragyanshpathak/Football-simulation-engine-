import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from textual.widgets import Button, DataTable, Input, Select, Static

from tui.app import FootballApp
from auction.models import PoolPlayer
from tui.auction_room import (
    AuctionDashboardScreen,
    AuctionLoadScreen,
    AuctionPitchScreen,
    AuctionRoomScreen,
    AuctionStatsScreen,
    display_xi,
)
from tui.auction_setup import AuctionSetupScreen
from tui.auction_online import AuctionOnlineMenuScreen, AuctionOnlineRoomScreen
from tui.auction_tournament import AuctionTournamentScreen
from tui.auction_trade import AuctionTradeScreen


def _pool_player(name, position, group, rating):
    return PoolPlayer(player_id=f"L::C::{name}", name=name, position=position,
                      group=group, rating=rating, age=25, club="C", league="L",
                      value_eur=10_000_000)


class DisplayXiTests(unittest.TestCase):
    def test_partial_squad_places_players_in_natural_slots(self):
        squad = [
            _pool_player("Star Striker", "ST", "FWD", 91),
            _pool_player("Second Striker", "ST", "FWD", 85),
            _pool_player("Safe Keeper", "GK", "GK", 84),
        ]
        xi, bench = display_xi(squad, "4-3-3")
        by_slot = {d["formation_position"]: d["name"] for d in xi}
        self.assertEqual(by_slot["GK"], "Safe Keeper")
        self.assertEqual(by_slot["ST"], "Star Striker")
        # Second striker fills a forward slot (LW) via group matching.
        self.assertEqual(by_slot["LW"], "Second Striker")
        self.assertEqual(bench, [])

    def test_extra_players_go_to_bench_by_rating(self):
        # 13 midfielders for 11 slots: top 11 are shown, weakest 2 bench.
        squad = [_pool_player(f"Mid {i}", "CM", "MID", 80 + i) for i in range(13)]
        xi, bench = display_xi(squad, "4-3-3")
        self.assertEqual(len(xi), 11)
        self.assertEqual([p.rating for p in bench], [81, 80])

    def test_empty_squad(self):
        xi, bench = display_xi([], "4-4-2")
        self.assertEqual(xi, [])
        self.assertEqual(bench, [])


class AuctionPilotTests(unittest.IsolatedAsyncioTestCase):
    async def _start_two_human_game(self, pilot, app):
        """Menu -> auction setup -> start a 2-human turn-based game."""
        await pilot.pause()
        await pilot.click("#menu-auction")
        await pilot.pause()
        self.assertIsInstance(app.screen, AuctionSetupScreen)

        app.screen.query_one("#au-count", Select).value = "2"
        await pilot.pause()
        app.screen.query_one("#au-format", Select).value = "turn"
        app.screen.query_one("#au-kind-2", Select).value = "human"
        await pilot.pause()
        await pilot.click("#au-start-btn")
        await pilot.pause()
        self.assertIsInstance(app.screen, AuctionRoomScreen)
        return app.screen

    async def test_main_menu_auction_entry(self):
        app = FootballApp()
        async with app.run_test(size=(140, 50)) as pilot:
            await pilot.pause()
            await pilot.click("#menu-auction")
            await pilot.pause()
            self.assertIsInstance(app.screen, AuctionSetupScreen)

    async def test_full_first_bid_flow_two_humans(self):
        app = FootballApp()
        async with app.run_test(size=(140, 50)) as pilot:
            room = await self._start_two_human_game(pilot, app)
            engine = room.engine
            self.assertEqual(engine.settings.min_nomination_rating, 80)
            self.assertEqual(len(engine.managers), 2)
            self.assertTrue(all(m.kind == "human" for m in engine.managers))

            await pilot.click("#ar-start-btn")
            await pilot.pause()
            lot = engine.current_lot
            self.assertIsNotNone(lot)
            self.assertEqual(lot.status, "awaiting_first_bid")
            first_bidder = lot.first_bidder_id
            other = next(m.manager_id for m in engine.managers if m.manager_id != first_bidder)

            player_text = str(room.query_one("#ar-player", Static).render())
            self.assertIn(lot.player.name, player_text)
            self.assertIn(f"OVR {lot.player.rating}", player_text)

            # First bidder makes a custom €5M first bid by pressing Enter in
            # the amount box (the visible way to submit a bid locally).
            room.query_one("#ar-manager-select", Select).value = first_bidder
            amount_input = room.query_one("#ar-bid-amount", Input)
            amount_input.value = "5"
            amount_input.focus()
            await pilot.pause()
            await pilot.press("enter")
            await pilot.pause()
            self.assertEqual(lot.status, "active")
            self.assertEqual(lot.current_bid_eur, 5_000_000)
            self.assertEqual(lot.leader_id, first_bidder)

            # The other manager passes -> first bidder wins at his own price.
            room.query_one("#ar-manager-select", Select).value = other
            await pilot.pause()
            room.query_one("#ar-pass-btn", Button).press()
            await pilot.pause()
            self.assertEqual(lot.status, "sold")
            self.assertEqual(lot.winner_id, first_bidder)
            winner = engine.manager(first_bidder)
            self.assertEqual(winner.total_spent_eur, 5_000_000)
            self.assertEqual(len(winner.squad), 1)

            sold_text = str(room.query_one("#ar-player", Static).render())
            self.assertIn("SOLD", sold_text)

    async def test_dashboard_privacy_cover_and_reveal(self):
        app = FootballApp()
        async with app.run_test(size=(140, 50)) as pilot:
            room = await self._start_two_human_game(pilot, app)
            await pilot.click("#ar-dashboard-btn")
            await pilot.pause()
            self.assertIsInstance(app.screen, AuctionDashboardScreen)
            cover = app.screen.query_one("#ad-cover", Static)
            content = app.screen.query_one("#ad-content")
            self.assertNotEqual(cover.styles.display, "none")
            self.assertEqual(content.styles.display, "none")

            await pilot.click("#ad-reveal-btn")
            await pilot.pause()
            self.assertEqual(cover.styles.display, "none")
            self.assertNotEqual(content.styles.display, "none")
            summary = str(app.screen.query_one("#ad-summary", Static).render())
            self.assertIn("Budget left", summary)

    async def test_save_from_room_writes_file_and_load_screen_lists_it(self):
        app = FootballApp()
        with tempfile.TemporaryDirectory() as tmp:
            with patch("auction.savegame.get_auction_save_dir", return_value=Path(tmp)):
                async with app.run_test(size=(140, 50)) as pilot:
                    room = await self._start_two_human_game(pilot, app)
                    room.query_one("#ar-save-btn", Button).press()
                    await pilot.pause()
                    await pilot.pause()
                    app.screen.query_one("#asv-name", Input).value = "pilot-save"
                    app.screen.query_one("#asv-save-btn", Button).press()
                    await pilot.pause()
                    await pilot.pause()
                    saved = Path(tmp) / "pilot-save.json"
                    self.assertTrue(saved.exists())

                    app.push_screen(AuctionLoadScreen())
                    await pilot.pause()
                    await pilot.pause()
                    self.assertIsInstance(app.screen, AuctionLoadScreen)
                    table = app.screen.query_one("#al-table", DataTable)
                    self.assertEqual(table.row_count, 1)

    async def test_trade_centre_cash_for_player_flow(self):
        app = FootballApp()
        async with app.run_test(size=(140, 50)) as pilot:
            room = await self._start_two_human_game(pilot, app)
            engine = room.engine
            player = next(p for p in engine.pool.players if p.position == "ST")
            player.status = "sold"
            player.sold_to_manager_id = "m1"
            engine.manager("m1").squad.append(player)

            room.query_one("#ar-trade-btn", Button).press()
            await pilot.pause()
            await pilot.pause()
            self.assertIsInstance(app.screen, AuctionTradeScreen)
            trade = app.screen
            trade.query_one("#at-from-select", Select).value = "m1"
            trade.query_one("#at-to-select", Select).value = "m2"
            await pilot.pause()
            trade.query_one("#at-give-player", Select).value = player.player_id
            trade.query_one("#at-receive-cash", Input).value = "15"
            trade.query_one("#at-add-give-btn", Button).press()
            await pilot.pause()
            summary = str(trade.query_one("#at-offer-summary", Static).render())
            self.assertIn(player.name, summary)

            trade.query_one("#at-send-btn", Button).press()
            await pilot.pause()
            await pilot.pause()
            self.assertEqual(len(engine.trading.proposals), 1)
            self.assertEqual(trade.query_one("#at-proposals-table", DataTable).row_count, 1)

            trade.query_one("#at-accept-btn", Button).press()
            await pilot.pause()
            await pilot.pause()
            self.assertIn(player, engine.manager("m2").squad)
            self.assertEqual(engine.manager("m1").budget_eur,
                             engine.settings.budget_per_manager_eur + 15_000_000)

    async def test_tournament_hub_create_xi_and_sim_all(self):
        # Direct engine with small complete squads (faster than the setup UI).
        from auction.engine import AuctionEngine
        from auction.models import FORMAT_FREE, AuctionSettings

        settings = AuctionSettings(
            format=FORMAT_FREE, squad_size=4, min_goalkeepers=1,
            min_defenders=1, min_midfielders=1, min_forwards=1,
            min_nomination_rating=0)
        specs = [
            {"manager_id": f"m{i + 1}", "name": f"Manager {i + 1}",
             "club_name": f"FC {i + 1}"}
            for i in range(4)
        ]
        engine = AuctionEngine.create(settings, specs, rng=__import__("random").Random(5))
        used = set()
        for mgr in engine.managers:
            for group in ("GK", "DEF", "MID", "FWD"):
                cand = next(p for p in engine.pool.players
                            if p.group == group and p.player_id not in used)
                used.add(cand.player_id)
                cand.status = "sold"
                cand.sold_to_manager_id = mgr.manager_id
                mgr.squad.append(cand)

        app = FootballApp()
        async with app.run_test(size=(140, 50)) as pilot:
            app.push_screen(AuctionTournamentScreen(engine))
            await pilot.pause()
            await pilot.pause()
            hub = app.screen
            self.assertIsInstance(hub, AuctionTournamentScreen)
            hub.query_one("#at-create-btn", Button).press()
            await pilot.pause()
            await pilot.pause()
            self.assertIsNotNone(engine.tournament)
            self.assertEqual(
                hub.query_one("#at-fixtures-table", DataTable).row_count, 12)

            # Manual XI: put m1's GK in slot 1 and save.
            hub.query_one("#at-manager-select", Select).value = "m1"
            await pilot.pause()
            gk = next(p for p in engine.manager("m1").squad if p.group == "GK")
            hub.query_one("#at-xi-0", Select).value = gk.player_id
            hub.query_one("#at-save-xi-btn", Button).press()
            await pilot.pause()
            self.assertEqual(engine.tournament.states["m1"].starting_xi[0], gk.player_id)

            hub.query_one("#at-sim-all-btn", Button).press()
            await pilot.pause()
            await pilot.pause()
            self.assertTrue(engine.tournament.is_complete)
            self.assertEqual(
                hub.query_one("#at-standings-table", DataTable).row_count, 4)
            info = str(hub.query_one("#at-info", Static).render())
            self.assertIn("Champion", info)

    async def test_online_create_room_and_start_lot(self):
        import asyncio

        from auction.net.server import AuctionServer

        with tempfile.TemporaryDirectory() as tmp:
            server = AuctionServer(host="127.0.0.1", port=0, save_dir=tmp)
            server.start()
            try:
                app = FootballApp()
                async with app.run_test(size=(140, 50)) as pilot:
                    app.push_screen(AuctionOnlineMenuScreen())
                    await pilot.pause()
                    await pilot.pause()
                    menu = app.screen
                    self.assertIsInstance(menu, AuctionOnlineMenuScreen)
                    menu.query_one("#ao-port", Input).value = str(server.port)
                    menu.query_one("#ao-name", Input).value = "Pilot Host"
                    menu.query_one("#ao-create-btn", Button).press()
                    await pilot.pause()
                    await pilot.pause()
                    self.assertIsInstance(app.screen, AuctionOnlineRoomScreen)
                    welcome = app.screen.welcome
                    self.assertEqual(len(welcome["room_code"]), 6)
                    self.assertIn(welcome["room_code"], server.rooms)

                    app.screen.query_one("#aor-start-btn", Button).press()
                    await asyncio.sleep(1.5)
                    await pilot.pause()
                    room = server.rooms[welcome["room_code"]]
                    self.assertIsNotNone(room.engine.current_lot)
                    player_text = str(app.screen.query_one("#aor-player", Static).render())
                    self.assertIn("OVR", player_text)
            finally:
                server.stop()

    async def test_online_create_room_autostarts_embedded_server(self):
        import socket

        # Reserve then release a free port so no external server is running.
        probe = socket.socket()
        probe.bind(("127.0.0.1", 0))
        free_port = probe.getsockname()[1]
        probe.close()

        app = FootballApp()
        async with app.run_test(size=(140, 50)) as pilot:
            app.push_screen(AuctionOnlineMenuScreen())
            await pilot.pause()
            await pilot.pause()
            menu = app.screen
            menu.query_one("#ao-port", Input).value = str(free_port)
            menu.query_one("#ao-name", Input).value = "Auto Host"
            menu.query_one("#ao-create-btn", Button).press()
            await pilot.pause()
            await pilot.pause()
            self.assertIsInstance(app.screen, AuctionOnlineRoomScreen)
            room_screen = app.screen
            self.assertIsNotNone(room_screen._embedded_server)
            self.assertIn(room_screen.welcome["room_code"],
                          room_screen._embedded_server.rooms)

            # Leaving the room shuts the embedded server down.
            room_screen.query_one("#aor-back-btn", Button).press()
            await pilot.pause()
            await pilot.pause()
            with self.assertRaises(OSError):
                socket.create_connection(("127.0.0.1", free_port), timeout=2).close()

    async def test_pitch_view_shows_each_managers_team(self):
        app = FootballApp()
        async with app.run_test(size=(140, 50)) as pilot:
            room = await self._start_two_human_game(pilot, app)
            engine = room.engine
            gk = max((p for p in engine.pool.players if p.group == "GK"),
                     key=lambda p: p.rating)
            st = max((p for p in engine.pool.players if p.group == "FWD"),
                     key=lambda p: p.rating)
            engine.manager("m1").squad.extend([gk, st])

            room.query_one("#ar-pitch-btn", Button).press()
            await pilot.pause()
            await pilot.pause()
            self.assertIsInstance(app.screen, AuctionPitchScreen)
            pitch_text = str(app.screen.query_one("#ap-pitch", Static).render())
            self.assertIn("Formation: 4-3-3", pitch_text)
            self.assertIn(gk.name, pitch_text)
            self.assertIn(st.name, pitch_text)
            self.assertIn("Legend:", pitch_text)

            # Switch to the other manager: empty squad is handled.
            app.screen.query_one("#ap-manager-select", Select).value = "m2"
            await pilot.pause()
            bench_text = str(app.screen.query_one("#ap-bench", Static).render())
            self.assertIn("No players bought yet", bench_text)

            # Formation switch re-renders.
            app.screen.query_one("#ap-manager-select", Select).value = "m1"
            app.screen.query_one("#ap-formation-select", Select).value = "4-4-2"
            await pilot.pause()
            pitch_text = str(app.screen.query_one("#ap-pitch", Static).render())
            self.assertIn("Formation: 4-4-2", pitch_text)

    async def test_stats_screen_lists_all_managers(self):
        app = FootballApp()
        async with app.run_test(size=(140, 50)) as pilot:
            room = await self._start_two_human_game(pilot, app)
            await pilot.click("#ar-stats-btn")
            await pilot.pause()
            self.assertIsInstance(app.screen, AuctionStatsScreen)
            table = app.screen.query_one("#as-table", DataTable)
            self.assertEqual(table.row_count, 2)


if __name__ == "__main__":
    unittest.main()
