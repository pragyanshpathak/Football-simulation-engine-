import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from textual.widgets import Button, DataTable, Input, Select, Static

from tui.app import FootballApp
from tui.auction_room import (
    AuctionDashboardScreen,
    AuctionLoadScreen,
    AuctionRoomScreen,
    AuctionStatsScreen,
)
from tui.auction_setup import AuctionSetupScreen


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
