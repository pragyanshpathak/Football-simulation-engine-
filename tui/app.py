"""Main Textual application and launcher screen."""

from __future__ import annotations

import pathlib

from textual.app import App, ComposeResult
from textual.containers import Vertical
from textual.screen import Screen
from textual.widgets import Button, Footer, Header, Label, Static

from tui.auction_setup import AuctionSetupScreen
from tui.manager_career import ManagerSetupScreen
from tui.player_career import PlayerCareerSetupScreen, QuickMatchScreen

CSS_PATH = pathlib.Path(__file__).resolve().parent / "styles.tcss"


class MainMenuScreen(Screen):
    """Top-level mode selection screen."""

    BINDINGS = [("q", "quit_app", "Quit")]

    def compose(self) -> ComposeResult:
        yield Header(show_clock=True)
        with Vertical(classes="hero-box"):
            yield Label("FOOTBALL CAREER & MANAGER SIMULATOR", classes="hero-title")
            yield Static("Your Journey from Rookie to Legend Begins Here", classes="hero-subtitle")
        with Vertical(classes="menu-container"):
            yield Button("1. Manager Career Mode 3.0", variant="success", id="menu-manager", classes="menu-btn")
            yield Button("2. Player Career Mode", variant="primary", id="menu-player", classes="menu-btn")
            yield Button("3. Quick Match (Head-to-Head)", variant="warning", id="menu-quick", classes="menu-btn")
            yield Button("4. Multiplayer Auction", variant="primary", id="menu-auction", classes="menu-btn")
            yield Button("5. Quit", variant="error", id="menu-quit", classes="menu-btn")
        yield Footer()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        bid = event.button.id
        if bid == "menu-manager":
            self.app.push_screen(ManagerSetupScreen())
        elif bid == "menu-player":
            self.app.push_screen(PlayerCareerSetupScreen())
        elif bid == "menu-quick":
            self.app.push_screen(QuickMatchScreen())
        elif bid == "menu-auction":
            self.app.push_screen(AuctionSetupScreen())
        elif bid == "menu-quit":
            self.app.exit()

    def action_quit_app(self) -> None:
        self.app.exit()


class FootballApp(App):
    """Root Textual application."""

    TITLE = "Football Career & Manager Simulator"
    SUB_TITLE = "Textual TUI"
    CSS_PATH = CSS_PATH
    # No custom commands exist in this app; the palette only intercepts
    # clicks aimed at hidden widgets (see tests/test_tui.py history).
    ENABLE_COMMAND_PALETTE = False

    def on_mount(self) -> None:
        self.push_screen(MainMenuScreen())


def main() -> None:
    app = FootballApp()
    app.run()


if __name__ == "__main__":
    main()
