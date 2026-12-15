import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from football import Player, host_game, delay_print, simulate_season, show_rivalry, auto_save_log
import pickle

def run_host_mode():
    name = input("Enter your name (Player 1): ")
    player1 = Player(name)
    conn, player2 = host_game(player1)

    log1, log2 = [], []
    delay_print("🏁 Starting multiplayer career mode...", color="cyan")

    while player1.age < 40 and player2.age < 40:
        print("[HOST] Simulating Player 1's season...")
        simulate_season(player1)

        print("[HOST] Sending Player 1 data to client...")
        conn.sendall(pickle.dumps(player1.to_dict()))

        print("[HOST] Waiting to receive Player 2's data...")
        data = conn.recv(4096)
        player2.__dict__.update(pickle.loads(data))
        print("[HOST] Received Player 2's data.")

        show_rivalry(player1, player2)

        log1.append({
            "age": player1.age,
            "goals": player1.goals,
            "assists": player1.assists,
            "skill": player1.skill,
            "fame": player1.fame,
            "club": player1.club
        })

        log2.append({
            "age": player2.age,
            "goals": player2.goals,
            "assists": player2.assists,
            "skill": player2.skill,
            "fame": player2.fame,
            "club": player2.club
        })

        auto_save_log(player1, log1)
        auto_save_log(player2, log2)

        cont = input("▶️ Continue to next season? (y/n): ").strip().lower()
        if cont != 'y':
            break

    print("🏁 Career simulation ended.")
    conn.close()

if __name__ == "__main__":
    run_host_mode()
