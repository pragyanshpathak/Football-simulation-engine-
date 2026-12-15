import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from football import Player, join_game, delay_print, simulate_season, show_rivalry, discover_hosts, auto_save_log
import pickle

def run_join_mode():
    hosts = discover_hosts()
    if not hosts:
        print("❌ No hosts found on LAN.")
        return

    print("\n🌐 Available hosts:")
    for i, ip in enumerate(hosts):
        print(f"{i+1}. {ip}")
    choice = int(input("Choose a host to connect to: "))
    target_ip = hosts[choice - 1]

    client, player1, player2 = join_game(target_ip)

    log1, log2 = [], []
    delay_print("🏁 Starting multiplayer career mode...", color="cyan")

    while player2.age < 40 and player1.age < 40:
        print("[CLIENT] Waiting for Player 1's data...")
        data = client.recv(4096)
        player1.__dict__.update(pickle.loads(data))
        print("[CLIENT] Received Player 1 data.")

        print("[CLIENT] Simulating Player 2's season...")
        simulate_season(player2)

        print("[CLIENT] Sending Player 2 data to host...")
        client.sendall(pickle.dumps(player2.to_dict()))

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
    client.close()

if __name__ == "__main__":
    run_join_mode()
