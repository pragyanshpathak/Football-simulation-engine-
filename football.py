import threading
import random
import time
import json
import os
import shutil
import sys

def _configure_console_encoding():
    for stream in (sys.stdout, sys.stderr):
        try:
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

from real_squads import real_squads
from manager_mode_career_3 import main as manager_mode_main


player1 = None
player2 = None
career_log_p1 = []
career_log_p2 = []

# At top of your file
premier_league_teams = [
    "Arsenal", "Manchester City", "Liverpool", "Chelsea", "Manchester United",
    "Tottenham", "Newcastle", "Brighton", "Aston Villa", "West Ham",
    "Brentford", "Crystal Palace", "Fulham", "Wolves", "Everton",
    "Bournemouth", "Nottingham Forest", "Burnley", "Sheffield United", "Luton Town"
]


positions = ['Defender', 'Midfielder', 'Forward']
clubs = [
    # 🇬🇧 Premier League
    "Arsenal", "Aston Villa", "Bournemouth", "Brentford", "Brighton", "Burnley", 
    "Chelsea", "Crystal Palace", "Everton", "Fulham", "Liverpool", "Luton Town",
    "Manchester City", "Manchester United", "Newcastle", "Nottingham Forest", 
    "Sheffield United", "Tottenham", "West Ham", "Wolves",

    # 🇪🇸 La Liga
    "Alaves", "Almeria", "Athletic Bilbao", "Atletico Madrid", "Barcelona", 
    "Cadiz", "Celta Vigo", "Getafe", "Girona", "Granada", "Las Palmas", 
    "Mallorca", "Osasuna", "Rayo Vallecano", "Real Betis", "Real Madrid", 
    "Real Sociedad", "Sevilla", "Valencia", "Villarreal",

    # 🇮🇹 Serie A
    "AC Milan", "Atalanta", "Bologna", "Cagliari", "Empoli", "Fiorentina", 
    "Frosinone", "Genoa", "Hellas Verona", "Inter Milan", "Juventus", 
    "Lazio", "Lecce", "Monza", "Napoli", "Roma", "Salernitana", "Sassuolo", 
    "Torino", "Udinese",

    # 🇩🇪 Bundesliga
    "Augsburg", "Bayer Leverkusen", "Bayern Munich", "Bochum", "Borussia Dortmund", 
    "Borussia Monchengladbach", "Darmstadt", "Eintracht Frankfurt", "Freiburg", 
    "Heidenheim", "Hoffenheim", "Mainz", "RB Leipzig", "Union Berlin", "Werder Bremen", 
    "Wolfsburg", "Stuttgart", "Nurnberg",

    # 🇫🇷 Ligue 1
    "Ajaccio", "Angers", "Auxerre", "Brest", "Clermont Foot", "Lens", "Lille", 
    "Lorient", "Lyon", "Marseille", "Metz", "Monaco", "Montpellier", 
    "Nantes", "Nice", "Paris SG", "Reims", "Rennes", "Strasbourg", "Toulouse",

    # 🇵🇹 Primeira Liga
    "Arouca", "Benfica", "Boavista", "Braga", "Casa Pia", "Chaves", "Estoril", 
    "Famalicao", "Gil Vicente", "Maritimo", "Moreirense", "Portimonense", 
    "Porto", "Rio Ave", "Santa Clara", "Sporting CP", "Vizela", "Vitoria SC"
]
club_color= "Blue"
nations = ['Brazil', 'England', 'Germany', 'Argentina', 'France', 'Spain', 'Portugal', 'Netherlands', 'Italy', 'Belgium','Pakistan','India']
nation_Color="Yellow"
idols = ['Lionel Messi', 'Cristiano Ronaldo', 'Neymar Jr.', 'Kylian Mbappe', 'Kevin De Bruyne', 'Mohamed Salah','Sunil Chettri']
idols_color="Cyan"

background_stories = [
    "Grew up playing street football and dreaming big.",
    "Comes from a family of footballers and has football in their blood.",
    "Had to overcome injuries early in life to pursue the dream.",
    "Discovered at a local club by scouts at a young age.",
    "Known for hard work and dedication since childhood.",
    "A natural talent spotted in school tournaments.",
    "Immigrated to pursue football opportunities abroad.",
    "Overcame poverty through football talent.",
    "Was rejected by multiple academies before finally making it.",
    "Started as a goalkeeper but converted to outfield player.",
    "Almost quit football after a family tragedy.",
    "Became the youngest player to debut for their local club."
]
# Update the trophies list in your global variables section
trophies = [
    # Domestic trophies
    {'name': 'League Title', 'type': 'domestic', 'prestige': 3, 'skill_boost': 3, 'fame_boost': 5},
    {'name': 'Domestic Cup', 'type': 'domestic', 'prestige': 2, 'skill_boost': 2, 'fame_boost': 3},
    {'name': 'League Cup', 'type': 'domestic', 'prestige': 1, 'skill_boost': 1, 'fame_boost': 2},
    {'name': 'Super Cup', 'type': 'domestic', 'prestige': 1, 'skill_boost': 1, 'fame_boost': 1},
    
    # Continental trophies
    {'name': 'Champions League', 'type': 'continental', 'prestige': 5, 'skill_boost': 5, 'fame_boost': 10},
    {'name': 'Europa League', 'type': 'continental', 'prestige': 3, 'skill_boost': 3, 'fame_boost': 5},
    {'name': 'Conference League', 'type': 'continental', 'prestige': 2, 'skill_boost': 2, 'fame_boost': 3},
    {'name': 'Continental Super Cup', 'type': 'continental', 'prestige': 2, 'skill_boost': 2, 'fame_boost': 2},
    
    # International trophies
    {'name': 'World Cup', 'type': 'international', 'prestige': 6, 'skill_boost': 7, 'fame_boost': 15},
    {'name': 'Continental Championship', 'type': 'international', 'prestige': 4, 'skill_boost': 4, 'fame_boost': 8},
    {'name': 'Nations League', 'type': 'international', 'prestige': 3, 'skill_boost': 3, 'fame_boost': 5},
    
    # Individual awards
    {'name': 'Ballon d\'Or', 'type': 'individual', 'prestige': 6, 'skill_boost': 5, 'fame_boost': 12},
    {'name': 'Golden Boot', 'type': 'individual', 'prestige': 4, 'skill_boost': 3, 'fame_boost': 8},
    {'name': 'Player of the Year', 'type': 'individual', 'prestige': 3, 'skill_boost': 2, 'fame_boost': 5},
    {'name': 'Young Player of the Year', 'type': 'individual', 'prestige': 2, 'skill_boost': 2, 'fame_boost': 4},
    {'name': 'Team of the Season', 'type': 'individual', 'prestige': 1, 'skill_boost': 1, 'fame_boost': 2},
    
    # Special achievements
    {'name': 'Treble Winner', 'type': 'special', 'prestige': 6, 'skill_boost': 6, 'fame_boost': 12},
    {'name': 'Double Winner', 'type': 'special', 'prestige': 4, 'skill_boost': 4, 'fame_boost': 8},
    {'name': 'Invincible Season', 'type': 'special', 'prestige': 5, 'skill_boost': 5, 'fame_boost': 10},
    {'name': 'Centurion', 'type': 'special', 'prestige': 3, 'skill_boost': 3, 'fame_boost': 6},
    {'name': 'Golden Generation', 'type': 'special', 'prestige': 4, 'skill_boost': 4, 'fame_boost': 8}
]

drama_events = [
    "Caught in a nightclub scandal! Fame takes a hit.",
    "Got into a fight with a teammate! Team morale drops.",
    "Fan controversy - you're under media scrutiny!",
    "Rival player insulted you in an interview - will you respond?",
    "Club accused of financial fraud - your career is under a cloud.",
    "Leaked video goes viral! Fame skyrockets unexpectedly.",
    "Rumors of betrayal - agent plotting a secret transfer!",
    "Featured in a popular football video game! Fame boost.",
    "Started a charity foundation - public image improves.",
    "Caught using performance-enhancing drugs! Career in jeopardy.",
    "Went on a miraculous goal-scoring streak!",
    "Became captain of your national team!",
    "Suffered a career-threatening injury!",
    "Signed a major sponsorship deal!"
]

import time

def print_ai_summaries(ai_rivals):
    print("\n🏛️ AI Career Summaries:")
    for ai in ai_rivals:
        print(f"{ai.name} - Age: {ai.age}, Goals: {ai.goals}, Assists: {ai.assists}, Skill: {ai.skill}, Fame: {ai.fame}, Trophies: {', '.join(ai.trophies) if ai.trophies else 'None'}")


def delay_print(text, delay=0.03, color=""):
    color_codes = {
        "red": "\033[91m",
        "green": "\033[92m",
        "yellow": "\033[93m",
        "blue": "\033[94m",
        "magenta": "\033[95m",
        "cyan": "\033[96m",
        "white": "\033[97m",
        "reset": "\033[0m"
    }
    colored_text = f"{color_codes.get(color, '')}{text}{color_codes['reset'] if color else ''}"
    for char in colored_text:
        print(char, end='', flush=True)
        time.sleep(delay)
    print()



def display_stat_bars(skill, fame):
    max_width = 50
    skill_bar_length = int((skill / 100) * max_width)
    fame_bar_length = int((fame / 100) * max_width)

    skill_bar = '█' * skill_bar_length + '-' * (max_width - skill_bar_length)
    fame_bar = '█' * fame_bar_length + '-' * (max_width - fame_bar_length)

    print("\n+---------------------------- Player Stats ----------------------------+")
    print(f"| Skill: [{skill:>3}] | {skill_bar} |")
    print(f"| Fame : [{fame:>3}] | {fame_bar} |")
    print("+------------------------------------------------------------------------+")

def display_player_ratings(player):
    overall = round((player.pace + player.dribbling + player.shooting +
                     player.passing + player.defense + player.skill) / 6)
    
    # Rating stars (1-5)
    star_rating = min(5, max(1, overall // 20))
    
    print("\n" + "="*80)
    print(f"| {'⭐'*star_rating}{'☆'*(5-star_rating)} {player.name.upper():^50} {'⭐'*star_rating}{'☆'*(5-star_rating)} |")
    print("="*80)
    print(f"| Age: {player.age:<3} | Nation: {player.nation:<15} | Club: {player.club:<30} |")
    print(f"| Position: {player.position:<12} | Idol: {player.idol:<35} |")
    print("-"*80)
    print(f"| Pace      : {player.pace:<3} | ", end="")
    print(f"{'■'*(player.pace//10)}{'□'*(10-player.pace//10)}", end=" | ")
    print(f"Dribbling: {player.dribbling:<3} | {'■'*(player.dribbling//10)}{'□'*(10-player.dribbling//10)} |")
    print(f"| Shooting  : {player.shooting:<3} | ", end="")
    print(f"{'■'*(player.shooting//10)}{'□'*(10-player.shooting//10)}", end=" | ")
    print(f"Passing : {player.passing:<3} | {'■'*(player.passing//10)}{'□'*(10-player.passing//10)} |")
    print(f"| Defense   : {player.defense:<3} | ", end="")
    print(f"{'■'*(player.defense//10)}{'□'*(10-player.defense//10)}", end=" | ")
    print(f"Skill   : {player.skill:<3} | {'■'*(player.skill//10)}{'□'*(10-player.skill//10)} |")
    print("-"*80)
    print(f"| {'OVERALL: '+str(overall):^76} |")
    print("="*80)
def display_player_stats(player):
    print("\n" + "-"*40)
    print(f"| PLAYER STATS - {player.name:<26}|")
    print(f"| Club       : {player.club:<24}|")
    print(f"| Position   : {player.position:<24}|")
    print(f"| Nation     : {player.nation:<24}|")
    print(f"| Matches    : {player.matches:<24}|")
    print(f"| Goals      : {player.goals:<24}|")
    print(f"| Assists    : {player.assists:<24}|")
    print(f"| Fame       : {player.fame:<24}|")
    print(f"| Skill      : {player.skill:<24}|")
    print("-"*40)
    display_player_ratings(player)

def generate_news(player):
    events = [
        f"{player.name} featured on the cover of 'World Football Weekly'!",
        f"Fans chant {player.name}'s name after a stellar season!",
        f"{player.name}'s volley goal goes viral!",
        f"{player.name} rumored to be on a mega transfer deal!",
        f"Commentators call {player.name} the future of football!"
    ]
    delay_print(f"\n🗞️ NEWS: {random.choice(events)}", color="cyan")


    opponent = random.choice(clubs )
    player_goals = random.randint(0, 5)
    opponent_goals = random.randint(0, 5)

def simulate_random_match(player):
    opponent = random.choice(clubs)
    match_importance = random.choices(
        ['Friendly', 'League', 'Cup', 'Derby', 'Final'],
        weights=[1, 4, 2, 2, 1],
        k=1
    )[0]
    opponent_goals = random.randint(0, 4)

    # Base goal chance
    base_chance = (player.skill + player.shooting + player.pace + player.dribbling) / 400

    # Position effect
    if player.position == "Forward":
        base_chance *= 1.3
    elif player.position == "Midfielder":
        base_chance *= 1.1
    elif player.position == "Defender":
        base_chance *= 0.6

    # Match intensity effect
    if match_importance == "Final":
        base_chance *= 1.2
    elif match_importance == "Friendly":
        base_chance *= 0.9

    # Simulate attacking attempts
    chances = random.randint(3, 6)
    player_goals = 0
    for _ in range(chances):
        if random.random() < base_chance:
            player_goals += 1

    # Simulate assists (based on passing and skill)
    assist_chance = (player.passing + player.skill) / 300
    player_assists = 0
    for _ in range(random.randint(1, 4)):
        if random.random() < assist_chance:
            player_assists += 1

    # Outcome
    if player_goals > opponent_goals:
        result = "Win"
    elif player_goals < opponent_goals:
        result = "Loss"
    else:
        result = "Draw"

    delay_print(f"\n⚽ Match vs {opponent} ({match_importance}): {player_goals} - {opponent_goals} ({result})", color="cyan")

    # Update stats
    player.matches += 1
    player.goals += player_goals
    player.assists += player_assists

    # Stat bonuses
    if player_goals >= 3:
        player.fame += 3
        player.skill += 1
        delay_print("🔥 Hat-trick performance! Fame increased by 3, Skill +1.", color="yellow")
    elif player_goals >= 2:
        player.fame += 2
        delay_print("💪 Great scoring performance! Fame +2", color="green")
    elif player_goals > 0:
        player.fame += 1
        delay_print("⚽ Good effort. Goal scored!", color="green")

    if player_assists >= 2:
        player.skill += 1
        delay_print("🎯 Playmaker Mode! Multiple assists — Skill +1", color="blue")

    if match_importance == "Final" and result == "Win":
        player.fame += 5
        player.skill += 2
        delay_print("🏆 You won a final! Huge fame and skill boost!", color="magenta")
    elif match_importance == "Derby" and result == "Win":
        player.fame += 2
        delay_print("🔊 Derby day win! Fans love it! Fame +2", color="cyan")

    if result == "Win":
        player.skill += 1
        delay_print("👏 Match won — Skill +1", color="green")






def show_rivalry(player1, player2):
    print("\n" + "="*60)
    print("🏆 PLAYER RIVALRY GRID 🏆".center(60))
    print("="*60)
    headers = f"| {'STAT':<10} | {player1.name[:10]:^15} | {player2.name[:10]:^15} | LEADER         |"
    print(headers)
    print("-"*60)

    stats = ['goals', 'assists', 'fame', 'skill']
    for stat in stats:
        p1_val = getattr(player1, stat)
        p2_val = getattr(player2, stat)
        if p1_val > p2_val:
            leader = f"{player1.name} 🔼"
        elif p2_val > p1_val:
            leader = f"{player2.name} 🔼"
        else:
            leader = "Tied ⚖️"
        print(f"| {stat.capitalize():<10} | {p1_val:^15} | {p2_val:^15} | {leader:<14} |")

    print("-"*60)

    overall1 = (player1.skill + player1.fame + player1.goals + player1.assists) // 4
    overall2 = (player2.skill + player2.fame + player2.goals + player2.assists) // 4

    if overall1 > overall2:
        verdict = f"{player1.name} is currently the better player overall! 💪"
        color = "green"
    elif overall2 > overall1:
        verdict = f"{player2.name} is currently the better player overall! 🔥"
        color = "red"
    else:
        verdict = "It's a neck-and-neck battle! ⚖️"
        color = "yellow"

    delay_print(f"\n🏁 Verdict: {verdict}", color=color)
    print("="*60)


def simulate_head_to_head(player1, player2):
    print("\n" + "="*50)
    print("⚔️  HEAD TO HEAD SHOWDOWN ⚔️".center(50))
    print("="*50)

    # Each player simulates a personal match performance
    p1_goals = random.randint(0, max(1, player1.skill // 20))
    p2_goals = random.randint(0, max(1, player2.skill // 20))
    p1_assists = random.randint(0, max(1, player1.skill // 25))
    p2_assists = random.randint(0, max(1, player2.skill // 25))

    print(f"{player1.name:<20} 🆚  {player2.name}")
    print(f"Goals : {p1_goals:<3}              Goals : {p2_goals}")
    print(f"Assists : {p1_assists:<3}           Assists : {p2_assists}")

    # Determine result
    if p1_goals > p2_goals:
        result = f"{player1.name} wins the showdown! 💥"
        player1.fame += 2
        player1.skill += 1
    elif p2_goals > p1_goals:
        result = f"{player2.name} wins the showdown! ⚡"
        player2.fame += 2
        player2.skill += 1
    else:
        result = "It's a draw! Respect earned. 🤝"
        player1.fame += 1
        player2.fame += 1

    print("\n" + "-"*50)
    delay_print(f"🎯 RESULT: {result}", color="cyan")
    print("-"*50)


class Player:
    def __init__(self, name):
        self.name = name
        self.nation = random.choice(nations)
        self.position = random.choice(positions)
        self.club = random.choice(clubs)
        self.idol = random.choice(idols)
        self.background = random.choice(background_stories)
        self.age = 16
        self.skill = random.randint(40, 60)
        self.fame = 0
        self.matches = 0
        self.goals = 0
        self.assists = 0
        self.trophy_cabinet = []
        self.achievements = []
        self.milestones = {
            'first_goal': False,
            'first_assist': False,
            'first_trophy': False,
            'first_transfer': False,
            'ballon_dor': False,
            'world_cup': False
        }
        self.pace = random.randint(40, 60)
        self.dribbling = random.randint(40, 60)
        self.shooting = random.randint(40, 60)
        self.passing = random.randint(40, 60)
        self.defense = 0
        self.init_ratings()
        self.specialization = None



    def simulate_match(self):
        base_matches = 3
        bonus_matches = int((self.fame + self.skill) / 40)
        matches_this_season = min(10, base_matches + bonus_matches + random.randint(0, 2))

        goals_this_season = 0
        assists_this_season = 0

        goal_chance = self.skill / 100
        assist_chance = self.skill / 120

    # Adjust by position
        if self.position == "Forward":
            goal_chance *= 1.3
        elif self.position == "Midfielder":
            assist_chance *= 1.3
        elif self.position == "Defender":
             goal_chance *= 0.6
             assist_chance *= 0.8

        for _ in range(matches_this_season):
            scored = 1 if random.random() < goal_chance else 0
            assisted = 1 if random.random() < assist_chance else 0
            goals_this_season += scored
            assists_this_season += assisted

        self.matches += matches_this_season
        self.goals += goals_this_season
        self.assists += assists_this_season

        return matches_this_season, goals_this_season, assists_this_season






    def check_milestones(self):
        if self.goals > 0 and not self.milestones['first_goal']:
            self.milestones['first_goal'] = True
            self.achievements.append(f"First goal scored at age {self.age}")
            delay_print(f"\U0001F31F Milestone: {self.name} scored their first professional goal!", color="yellow")

        if self.assists > 0 and not self.milestones['first_assist']:
            self.milestones['first_assist'] = True
            self.achievements.append(f"First assist at age {self.age}")
            delay_print(f"\U0001F31F Milestone: {self.name} made their first professional assist!", color="yellow")

    def improve_stats(self, choice):
        if choice == '1':  # Technical
            self.skill += 3
            self.pace += 2
            self.dribbling += 2
            self.shooting += 2
            self.passing += 2
            fame_gain = 1
            skill_gain = 3
        elif choice == '2':  # Public Image
            fame_gain = random.randint(5, 10)
            self.fame += fame_gain
            skill_gain = 0
        else:  # Balanced
            self.skill += 1
            self.pace += 1
            self.dribbling += 1
            self.shooting += 1
            self.passing += 1
            fame_gain = random.randint(2, 4)
            self.fame += fame_gain
            skill_gain = 1

        return skill_gain, fame_gain

    def init_ratings(self):
        base = self.skill
        self.pace = self._rating_variation(base, 10)
        self.dribbling = self._rating_variation(base, 10)
        self.shooting = self._rating_variation(base, 10)
        self.passing = self._rating_variation(base, 10)
        self.defense = self._rating_variation(base, 10)

        if self.position == 'Goalkeeper':
            self.pace = max(20, self.pace - 20)
            self.dribbling = max(15, self.dribbling - 25)
            self.shooting = max(10, self.shooting - 30)
            self.passing = max(20, self.passing - 15)
            self.defense += 10
        elif self.position == 'Defender':
            self.shooting = max(20, self.shooting - 20)
            self.dribbling = max(20, self.dribbling - 15)
            self.defense += 15
        elif self.position == 'Midfielder':
            self.defense = max(25, self.defense - 5)
            self.shooting = max(30, self.shooting - 5)
            self.passing += 10
        elif self.position == 'Forward':
            self.defense = max(15, self.defense - 15)
            self.pace += 10
            self.shooting += 15

    def _rating_variation(self, base, max_variance):
        return max(10, min(99, base + random.randint(-max_variance, max_variance)))

    def update_ratings(self):
        def vary_stat(stat):
            change = random.randint(-2, 3)
            return max(10, min(99, stat + change))

        self.pace = vary_stat(self.pace)
        self.dribbling = vary_stat(self.dribbling)
        self.shooting = vary_stat(self.shooting)
        self.passing = vary_stat(self.passing)
        self.defense = vary_stat(self.defense)

    def suffer_injury(self):
        if random.random() < 0.1:
            loss = random.randint(2, 4)
            self.skill = max(30, self.skill - loss)
            return True, loss
        return False, 0

    def check_for_transfer(self):
        if random.random() < 0.25:
            new_clubs = [c for c in clubs if c != self.club]
            return random.choice(new_clubs)
        return None

    def attempt_trophy_win(self, goals, assists):
        performance = goals + assists + (self.fame // 10)
        possible_trophies = []

        if performance > 15:
            possible_trophies.extend([t for t in trophies if t['type'] == 'domestic'])

        if self.age >= 18 and performance > 25:
            possible_trophies.extend([t for t in trophies if t['type'] == 'continental'])

        if self.fame >= 50 and random.random() < 0.3 and performance > 30:
            possible_trophies.extend([t for t in trophies if t['type'] == 'international'])

        if performance > 20:
            possible_trophies.extend([t for t in trophies if t['type'] == 'individual'])

        if performance > 40:
            possible_trophies.extend([t for t in trophies if t['type'] == 'special'])

        trophy_won = None
        if possible_trophies:
            weights = [t['prestige'] for t in possible_trophies]
            trophy_won = random.choices(possible_trophies, weights=weights, k=1)[0]

            win_chance = min(0.9, (performance / 50) * (1 + self.fame / 100))
            if random.random() > win_chance:
                trophy_won = None

        if trophy_won:
            self.fame += trophy_won['fame_boost']
            self.skill += trophy_won['skill_boost']
            self.trophy_cabinet.append(trophy_won['name'])
            self.achievements.append(f"Won {trophy_won['name']} at age {self.age}")

            if trophy_won['name'] == "Ballon d'Or":
                delay_print(f"\U0001F3C6\U0001F31F HISTORIC ACHIEVEMENT: {self.name} wins the Ballon d'Or! \U0001F31F\U0001F3C6", color="yellow")
            elif trophy_won['name'] == "World Cup":
                delay_print(f"\U0001F3C6\U0001F30E UNBELIEVABLE: {self.name} wins the World Cup with {self.nation}! \U0001F30E\U0001F3C6", color="cyan")
            elif trophy_won['prestige'] >= 5:
                delay_print(f"\U0001F3C6\U0001F525 INCREDIBLE: {self.name} wins the {trophy_won['name']}! \U0001F525\U0001F3C6", color="green")
            else:
                delay_print(f"\U0001F3C6 Congratulations! {self.name} wins the {trophy_won['name']}!", color="cyan")

            return trophy_won['name']

        return None

    def display_trophies(self):
        if not self.trophy_cabinet:
            print(f"\n{self.name} hasn't won any trophies yet.")
            return

        print(f"\n\U0001F3C6 {self.name}'s Trophy Cabinet \U0001F3C6")
        trophy_counts = {}
        for trophy in self.trophy_cabinet:
            trophy_counts[trophy] = trophy_counts.get(trophy, 0) + 1

        sorted_trophies = sorted(
            trophy_counts.items(),
            key=lambda x: next(t['prestige'] for t in trophies if t['name'] == x[0]),
            reverse=True
        )

        for trophy, count in sorted_trophies:
            trophy_info = next(t for t in trophies if t['name'] == trophy)
            print(f"- {trophy}: {count} time{'s' if count > 1 else ''} (Prestige: {trophy_info['prestige']})")

        total_prestige = sum(
            next(t['prestige'] for t in trophies if t['name'] == trophy) * count
            for trophy, count in trophy_counts.items()
        )
        print(f"\nTotal Career Prestige: {total_prestige}")

    @classmethod
    def from_dict(cls, data):
        obj = cls(data["name"])
        obj.__dict__.update(data)
        return obj

    def to_dict(self):
        return dict(self.__dict__)

class AIPlayer:
    def __init__(self, name):
        self.name = name
        self.age = 16
        self.club = random.choice(clubs)
        self.skill = random.randint(45, 70)
        self.fame = random.randint(10, 30)
        self.goals = 0
        self.assists = 0
        self.matches = 0
        self.trophies = []

    def simulate_season(self):
        self.age += 1
        self.matches += random.randint(20, 35)
        goals_this_season = random.randint(5, 30)
        assists_this_season = random.randint(3, 15)
        self.goals += goals_this_season
        self.assists += assists_this_season
        self.skill += random.randint(1, 3)
        self.fame += random.randint(1, 4)

        if goals_this_season >= 25:
            self.trophies.append("Golden Boot")
        if self.skill >= 90 and self.fame >= 85 and "Ballon d'Or" not in self.trophies:
            self.trophies.append("Ballon d'Or")

        return goals_this_season, assists_this_season






def player_chat(player1, player2):
    talks = [
        f"{player1.name}: 'I'm aiming to be the best like {player1.idol}.'",
        f"{player1.name}: 'This season I'm feeling unstoppable!'",
        f"{player1.name}: 'You better watch out, I'm coming for the top spot!'",
        f"{player1.name}: 'Let's push the limits this year!'",
        f"{player1.name}: 'The fans expect a lot, gotta deliver!'"
    ]

    replies = [
        ["That's the spirit!", "Don't get cocky!", "We'll see about that!"],
        ["Keep it up!", "Stay humble!", "Pressure's on now!"],
        ["Bring it on!", "You're no match for me!", "Game on!"],
        ["Let's do this together!", "I'm ready for the challenge!", "You're dreaming!"],
        ["Fans always hungry for goals!", "No pressure, only passion!", "Gotta keep the streak alive!"]
    ]

    print("\n--- Chat ---")
    chosen_idx = random.randint(0, len(talks) - 1)
    print(talks[chosen_idx])
    for i, reply in enumerate(replies[chosen_idx]):
        print(f"{i+1}. {reply}")
    choice = input("Choose your reply (1-3): ").strip()

    try:
        choice = int(choice)
        if choice in [1, 2, 3]:
            print(f"{player2.name}: {replies[chosen_idx][choice-1]}")
            if choice == 1:
                player2.fame += 1
                player2.skill += 1
            elif choice == 3:
                player2.fame -= 1
    except:
        print(f"{player2.name}: ... (No reply)")

    # Reverse chat
    print("\n--- Reversal Chat ---")
    reverse_talks = [
        f"{player2.name}: 'I won't stop until I'm better than {player2.idol}.'",
        f"{player2.name}: 'This season is mine!'",
        f"{player2.name}: 'I've trained harder than ever.'",
        f"{player2.name}: 'You'll remember my name by the end.'",
        f"{player2.name}: 'Ready to take the crown!'"
    ]
    reverse_replies = [
        ["Prove it!", "Talk is cheap!", "Let's see it."],
        ["Confident, huh?", "We'll see!", "You wish!"],
        ["I respect that.", "Good luck with that!", "Not if I stop you first!"],
        ["You're on fire!", "I'm not backing down!", "Sounds like a challenge!"],
        ["That's the spirit!", "Don't get ahead of yourself!", "Game on!"]
    ]

    reverse_idx = random.randint(0, len(reverse_talks) - 1)
    print(reverse_talks[reverse_idx])
    for i, r in enumerate(reverse_replies[reverse_idx]):
        print(f"{i+1}. {r}")
    choice = input("Your reply (1-3): ").strip()
    try:
        choice = int(choice)
        if choice == 1:
            player1.skill += 1
        elif choice == 2:
            player1.fame += 1
        elif choice == 3:
            player1.skill -= 1
    except:
        print(f"{player1.name}: ... (No reply)")


def football_quiz(player):
    questions = [
        {
            "question": "Which country has won the most FIFA World Cups?",
            "options": ["1. Germany", "2. Argentina", "3. Brazil", "4. Italy"],
            "answer": "3"
        },
        {
            "question": "Who holds the record for the most Ballon d'Or awards?",
            "options": ["1. Cristiano Ronaldo", "2. Lionel Messi", "3. Luka Modric", "4. Zinedine Zidane"],
            "answer": "2"
        },
        {
            "question": "Which club has the most UEFA Champions League titles?",
            "options": ["1. Bayern Munich", "2. Barcelona", "3. Real Madrid", "4. Liverpool"],
            "answer": "3"
        },
        {
            "question": "Which team completed an 'Invincible' season in the Premier League?",
            "options": ["1. Chelsea", "2. Manchester United", "3. Arsenal", "4. Liverpool"],
            "answer": "3"
        },
        {
            "question": "Who scored the infamous 'Hand of God' goal?",
            "options": ["1. Pelé", "2. Maradona", "3. Messi", "4. Ronaldinho"],
            "answer": "2"
        },
        {
            "question": "Which player has the most international goals?",
            "options": ["1. Cristiano Ronaldo", "2. Ali Daei", "3. Messi", "4. Neymar"],
            "answer": "1"
        },
        {
            "question": "Which country hosted the 2022 FIFA World Cup?",
            "options": ["1. Russia", "2. Qatar", "3. USA", "4. Brazil"],
            "answer": "2"
        },
        {
            "question": "Which manager has won the most UEFA Champions Leagues?",
            "options": ["1. Zinedine Zidane", "2. Carlo Ancelotti", "3. Pep Guardiola", "4. Jose Mourinho"],
            "answer": "2"
        }
    ]

    import random
    random.shuffle(questions)
    score = 0

    delay_print("\n🧠 End-of-Season Football Quiz Time!", color="magenta")

    for q in questions[:3]:
        print("\n" + q["question"])
        for opt in q["options"]:
            print(opt)
        answer = input("Your answer (1-4): ").strip()
        if answer == q["answer"]:
            delay_print("✅ Correct! Fame +3", color="green")
            player.fame += 3
            score += 1
        else:
            delay_print("❌ Incorrect.", color="red")

    delay_print(f"\n📊 You got {score}/3 correct.", color="cyan")

def fan_event(player):
    events = [
        f"A young fan named their dog after {player.name} 🐶",
        f"{player.name} goes viral on social media for an epic goal! 📱",
        f"{player.name} signs a major sponsorship deal with Nike 👟",
        f"Fans unveil a giant banner of {player.name} in the stadium 🏟️",
        f"{player.name} gets featured on a football video game cover 🎮",
        f"{player.name} surprises a kid in hospital – fans adore it ❤️",
        f"{player.name} trends worldwide on Twitter after a goal 🌍",
        f"{player.name} gets a fan chant sung in their honor 🎶",
        f"Legendary player {player.idol} praises {player.name} publicly! 🙌",
        f"{player.name}'s jersey becomes the top-selling kit this season 🛍️"
    ]

    outcome = random.choice(events)
    fame_boost = random.randint(1, 4)

    delay_print(f"\n🎤 FAN INTERACTION EVENT:\n{outcome}", color="cyan")
    delay_print(f"📈 Fame increased by {fame_boost}!", color="yellow")

    player.fame += fame_boost



    
def training_focus_prompt(player):
    print("\nChoose your training focus this season:")
    print("1. Technical (Increases Skill, Pace, Dribbling, Shooting, Passing)")
    print("2. Public Image (Increases Fame significantly)")
    print("3. Balanced Growth (Moderate increase in all stats)")
    choice = input("Your choice (1/2/3): ").strip()

    skill_gain, fame_gain = player.improve_stats(choice)
    return choice, skill_gain, fame_gain

def simulate_season(player):
    season_number = player.age - 15
    delay_print(f"\n📅 Season {season_number} for {player.name} ({player.position})")
    delay_print(f"Background: {player.background}")
    delay_print(f"Idol: {player.idol}")
    delay_print(f"Nation: {player.nation}")
    delay_print(f"Current Club: {player.club}")

    simulate_random_match(player)
    generate_news(player)

    # Training focus
    choice, skill_gain, fame_gain = training_focus_prompt(player)
    delay_print(f"You focused on {'Technical' if choice == '1' else 'Public Image' if choice == '2' else 'Balanced Growth'}.")
    delay_print(f"Skill increased by {skill_gain}, Fame increased by {fame_gain}.")

    # Injury event
    injury, loss = player.suffer_injury()
    if injury:
        delay_print(f"⚠️ Injury this season cost you {loss} skill points.")

    # Transfer offers
    transfer_offer = player.check_for_transfer()
    if transfer_offer:
        delay_print(f"📩 Transfer offer from {transfer_offer}!")
        transfer_decision = input("Do you want to transfer? (y/n): ").strip().lower()
        if transfer_decision == 'y':
            player.club = transfer_offer
            delay_print(f"✅ Transferred to {player.club}!")

    # Simulate matches
    matches, goals, assists = player.simulate_match()
    delay_print(f"Matches played: {matches}, Goals scored: {goals}, Assists: {assists}")

    # Check first goal/assist milestone
    if goals > 0 and not player.milestones['first_goal']:
        player.milestones['first_goal'] = True
        player.achievements.append(f"First goal scored at age {player.age}")
        delay_print(f"🌟 Milestone: {player.name} scored their first professional goal!", color="yellow")

    if assists > 0 and not player.milestones['first_assist']:
        player.milestones['first_assist'] = True
        player.achievements.append(f"First assist made at age {player.age}")
        delay_print(f"🌟 Milestone: {player.name} made their first professional assist!", color="yellow")

    # Performance feedback
    performance_score = goals + assists
    if performance_score >= 10:
        delay_print("🔥 Outstanding season performance! You're on fire!")
    elif performance_score >= 5:
        delay_print("👏 Solid season! You're making a name for yourself.")
    elif performance_score > 0:
        delay_print("🙂 Decent effort. Keep pushing to improve.")
    else:
        delay_print("😕 Tough season with little impact. Time to bounce back!")

    # Trophy chance
    trophy = player.attempt_trophy_win(goals, assists)
    if trophy:
        delay_print(f"🏆 Congratulations! You won the {trophy} this season!")

    # Drama event
    if random.random() < 0.25:
        drama = random.choice(drama_events)
        delay_print(f"🎭 Drama this season: {drama}")
        fame_change = random.randint(-4, 6)
        skill_change = random.choice([0, -2, 1])
        player.fame += fame_change
        player.skill += skill_change
        delay_print(f"Drama impact: Skill {skill_change:+}, Fame {fame_change:+}")

    # Update stats and age
    player.update_ratings()
    player.age += 1

    # Reveal updated card
    reveal = input("Do you want to reveal your updated FIFA-style card? (y/n): ").strip().lower()
    if reveal == 'y':
        print("\n📋 End of Season Player Card:")
        display_player_ratings(player)



import json
import os

from datetime import datetime

def save_game(player1, player2, log1, log2, filename=None):
    prompted = filename is None
    if prompted:
        filename = input("Enter a name for your save file: ").strip()
        if not filename.endswith(".json"):
            filename += ".json"

    if os.path.exists(filename):
        backup_name = filename.replace(".json", "_backup.json")
        os.replace(filename, backup_name)
        print(f"🛡️ Existing save backed up as '{backup_name}'.")

    data = {
        "meta": {
            "saved_on": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "player1_name": player1.name,
            "player2_name": player2.name,
            "age1": player1.age,
            "age2": player2.age,
            "filename": filename  # Store the filename in the save data
        },
        "player1": player1.__dict__,
        "player2": player2.__dict__,
        "log1": log1,
        "log2": log2
    }

    with open(filename, "w") as f:
        json.dump(data, f)

    if prompted:
        print(f"💾 Game saved as '{filename}'.")
    return filename  # Return the filename for future auto-saves



def load_game():
    saves = [f for f in os.listdir() if f.endswith(".json")]
    valid_saves = []

    for filename in saves:
        try:
            with open(filename, "r") as f:
                data = json.load(f)
            if "player1" in data and "player2" in data:
                meta = data.get("meta", {})
                valid_saves.append((filename, meta))
        except:
            continue

    if not valid_saves:
        print("❌ No valid save files found.")
        return None, None, None, None, None

    print("\n📂 Valid save files:")
    for i, (fname, meta) in enumerate(valid_saves):
        meta_line = f"{meta.get('player1_name', '?')} (age {meta.get('age1', '?')}) vs {meta.get('player2_name', '?')} (age {meta.get('age2', '?')}), saved on {meta.get('saved_on', '?')}"
        print(f"{i+1}. {fname} — {meta_line}")

    try:
        choice = int(input("Enter the number of the save you want to load: ").strip())
        selected_file = valid_saves[choice - 1][0]
    except:
        print("❌ Invalid selection.")
        return None, None, None, None, None

    with open(selected_file, "r") as f:
        data = json.load(f)

    p1 = Player(data["player1"]["name"])
    p1.__dict__.update(data["player1"])

    p2 = Player(data["player2"]["name"])
    p2.__dict__.update(data["player2"])

    print(f"✅ Loaded save: {selected_file}")
    return p1, p2, data["log1"], data["log2"], selected_file

def auto_save_log(player, career_log):
    filename = f"{player.name}_career_log.json"
    try:
        with open(filename, 'w') as f:
            json.dump(career_log, f, indent=4)
        print(f"💾 Auto-saved {player.name}'s career log to {filename}")
    except Exception as e:
        print(f"❌ Failed to auto-save {player.name}'s log: {e}")

import json





import socket
import pickle

def host_game(player1):
    HOST = '0.0.0.0'
    PORT = 9999
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind((HOST, PORT))
    server.listen(1)
    print("🌐 Waiting for Player 2 to connect...")

    conn, addr = server.accept()
   

    print(f"✅ Player 2 connected from {addr}")

    # Send Player 1
    conn.sendall(pickle.dumps(player1.to_dict()))

    # Receive Player 2
    data = conn.recv(4096)
    player2 = Player.from_dict(pickle.loads(data))

    return conn, player2

def join_game(ip=None):
    if not ip:
        ip = input("Enter the host IP address: ")

    PORT = 9999
    client = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    client.connect((ip, PORT))
    print("✅ Connected to host.")

    # Receive Player 1
    data = client.recv(4096)
    player1 = Player.from_dict(pickle.loads(data))

    # Create and send Player 2
    name = input("Enter your name for Player 2: ")
    player2 = Player(name)
    client.sendall(pickle.dumps(player2.to_dict()))

    return client, player1, player2


    

def multiplayer_loop_host(conn, player1, player2, log1, log2):
    while True:
        delay_print("🔁 Simulating next season (host)...")
        simulate_season(player1)

        conn.sendall(pickle.dumps(player1.to_dict()))
        data = conn.recv(4096)
        player2.__dict__.update(pickle.loads(data))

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

        save_game(player1, player2, log1, log2)

        if player1.age >= 40 or player2.age >= 40:
            delay_print("🏁 Career ended.")
            break

        cont = input("Continue to next season? (y/n): ").strip().lower()
        if cont != 'y':
            break
        # After show_rivalry(...) and log appending
        msg = input("💬 Send a message to your rival: ").strip()
        conn.sendall(msg.encode())

        reply = conn.recv(1024).decode()
        delay_print(f"📨 {player2.name} says: {reply}", color="cyan")



def multiplayer_loop_client(client, player1, player2, log1, log2):
    while True:
        delay_print("⏳ Waiting for host's season results...")
        data = client.recv(4096)
        player1.__dict__.update(pickle.loads(data))

        delay_print("🕹️ Simulating your season...")
        simulate_season(player2)

        client.sendall(pickle.dumps(player2.to_dict()))
        show_rivalry(player1, player2)

        # In client loop
        msg = client.recv(1024).decode()
        delay_print(f"📨 {player1.name} says: {msg}", color="cyan")

        reply = input("💬 Reply to your rival: ").strip()
        client.sendall(reply.encode())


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

        save_game(player1, player2, log1, log2)

        if player1.age >= 40 or player2.age >= 40:
            delay_print("🏁 Career ended.")
            break

        cont = input("Continue to next season? (y/n): ").strip().lower()
        if cont != 'y':
            break





def create_new_game():
    name1 = input("Enter name for Player 1: ")
    name2 = input("Enter name for Player 2: ")
    player1 = Player(name1)
    player2 = Player(name2)
    return player1, player2, [], []


def print_summary(player, career_log):
    delay_print(f"\n--- Career Summary for {player.name} ---")
    print(f"Retired at age {player.age}")
    print(f"Final Club: {player.club}")
    print(f"Total Matches Played: {player.matches}")
    print(f"Total Goals Scored: {player.goals}")
    print(f"Total Assists: {player.assists}")
    print(f"Final Skill: {player.skill}")
    print(f"Final Fame: {player.fame}")
    display_player_ratings(player)
    print("\nSeason Progression:")
    for season in career_log:
        print(f"Age {season['age']} - Skill: {season['skill']}, Fame: {season['fame']}, Club: {season['club']}")

def discover_hosts(timeout=5):
    found = set()
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(("", 54545))
    sock.settimeout(timeout)
    print("🔍 Scanning LAN for available hosts...")
    start = time.time()
    while time.time() - start < timeout:
        try:
            data, addr = sock.recvfrom(1024)
            if data == b"FOOTBALL_HOST_AVAILABLE":
                found.add(addr[0])
        except socket.timeout:
            break
    return list(found)

def simulate_ai_season(ai_rivals):
    for ai in ai_rivals:
        goals, assists = ai.simulate_season()
        if goals >= 20:
            delay_print(f"📰 {ai.name} scored {goals} goals this season!", color="cyan")
        if "Golden Boot" in ai.trophies and goals >= 25:
            delay_print(f"🏆 {ai.name} wins the Golden Boot with {goals} goals!", color="yellow")
        if "Ballon d'Or" in ai.trophies:
            delay_print(f"🌟 {ai.name} claims the Ballon d'Or at age {ai.age}!", color="magenta")

def show_ai_comparisons(player1, player2, ai_rivals):
    print("\n📊 Stat Comparison with AI Rivals:")
    print(f"{player1.name}: {player1.goals} goals, {player1.fame} fame")
    print(f"{player2.name}: {player2.goals} goals, {player2.fame} fame")
    for ai in ai_rivals:
        print(f"{ai.name}: {ai.goals} goals, {ai.fame} fame, Skill: {ai.skill}")







def get_logo_path():
    """Return the first existing logo path."""
    base_dir = os.path.dirname(os.path.abspath(__file__))
    candidate_paths = [
        os.path.join(base_dir, "assets", "game_logo.png"),
        os.path.join(base_dir, "assets", "football_game_logo.png"),
        os.path.join(base_dir, "assets", "logo.png"),
        os.path.join("assets", "game_logo.png"),
    ]
    for path in candidate_paths:
        if os.path.exists(path):
            return path
    return None

def ensure_local_logo_copy():
    """Copy discovered logo into local assets folder for stable loading."""
    source = get_logo_path()
    if not source:
        return None
    target_dir = "assets"
    target_path = os.path.join(target_dir, "game_logo.png")
    try:
        os.makedirs(target_dir, exist_ok=True)
        if os.path.abspath(source) != os.path.abspath(target_path):
            shutil.copy2(source, target_path)
        return target_path
    except OSError:
        return source

def display_logo():
    """Display logo image path and keep terminal-friendly fallback."""
    logo_path = ensure_local_logo_copy()
    if logo_path:
        print(f"\n🖼️ Logo loaded: {logo_path}")
    else:
        print("\n⚽ FOOTBALL GAME")

def start_lan_broadcast(port=9999):
    def broadcast():
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        msg = b"FOOTBALL_HOST_AVAILABLE"
        while True:
            sock.sendto(msg, ("<broadcast>", 54545))
            time.sleep(2)

    thread = threading.Thread(target=broadcast, daemon=True)
    thread.start()

def display_start_screen():
    display_logo()
    print("\n" + "═" * 70)
    print("⚽ FOOTBALL CAREER SIMULATOR ⚽".center(70))
    print("═" * 70)
    print("\n" + "Welcome to the Ultimate Football Experience!".center(70))
    print("Your Journey from Rookie to Legend Begins Here".center(70))
    print("─" * 70)
    print("\n🎮 MAIN MENU")
    print("─" * 70)
    print("1. Player Career Mode")
    print("2. Quick Match")
    print("3. Exit")
    print("4. Manager Mode")
    print("═" * 70)

def display_game_menu():
    print("\n" + "═" * 70)
    print("🎮 FOOTBALL CAREER SIMULATOR".center(70))
    print("═" * 70)
    
    # Career Mode Options
    print("\n📊 CAREER MODE")
    print("─" * 70)
    print("1. Simulate Next Season")
    print("2. View Player 1 Stats")
    print("3. View Player 2 Stats")
    
    # Match Options
    print("\n⚽ MATCH OPTIONS")
    print("─" * 70)
    print("4. Play Random Match")
    print("5. Head-to-Head Match")
    
    # Game Modes
    print("\n🌟 GAME MODES")
    print("─" * 70)
   
    print("7. Multiplayer Mode")
    print("8. Premier League Season Simulation")
    
    # Save/Load Options
    print("\n💾 SAVE OPTIONS")
    print("─" * 70)
    print("9.  Save Game")
    print("10. Load Game")
    print("11. Return to Main Menu")
    print("12. Quit Game")
    print("═" * 70)

def main_game_loop():
    player1 = None
    player2 = None
    log1 = []
    log2 = []
    save_filename = None
    ai_rivals = [
        AIPlayer("Takumi Ishida"),
        AIPlayer("Maximiliano Cruz"),
        AIPlayer("Liam O'Brien"),
        AIPlayer("Jean-Luc Mbaye"),
        AIPlayer("Matteo Rossi")
    ]
    season_limit = 20  # Default season limit

    # Ask to load save or start new career
    print("\n" + "─" * 70)
    print("1. New Career")
    print("2. Load Career")
    load_choice = input("\nChoose option (1-2): ").strip()

    if load_choice == "2":
        # Load existing career
        print("\n📂 LOAD CAREER")
        print("─" * 70)
        loaded_player1, loaded_player2, loaded_log1, loaded_log2, loaded_filename = load_game()
        if loaded_player1 is not None:
            player1, player2, log1, log2 = loaded_player1, loaded_player2, loaded_log1, loaded_log2
            save_filename = loaded_filename
            try:
                season_limit = int(input("Set remaining seasons limit (e.g. 20): "))
            except ValueError:
                season_limit = 20
                print("Invalid input. Using default 20 seasons.")
        else:
            print("❌ Failed to load game. Starting new career...")
            input("\nPress Enter to continue...")
            load_choice = "1"

    if load_choice == "1":
        # Start new career
        print("\n🌟 NEW CAREER")
        print("─" * 70)
        try:
            season_limit = int(input("How many seasons should the career last? (e.g. 20): "))
        except ValueError:
            season_limit = 20
            print("Invalid input. Using default 20 seasons.")
        
        player1, player2, log1, log2 = create_new_game()
        if player1 and player2:
            save_filename = save_game(player1, player2, log1, log2)

    if player1 and player2:
        # Career mode game loop
        while player1.age - 15 < season_limit and player2.age - 15 < season_limit:
            print("\n📅 SEASON SIMULATION")
            print("─" * 70)
            simulate_season(player1)
            simulate_season(player2)
            simulate_ai_season(ai_rivals)
            show_ai_comparisons(player1, player2, ai_rivals)
            player_chat(player1, player2)
            show_rivalry(player1, player2)
            
            # Update logs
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
            
            # Auto-save using the original filename
            save_game(player1, player2, log1, log2, save_filename)
            print("💾 Progress auto-saved.")
            
            if input("\nContinue to next season? (y/n): ").lower() != 'y':
                break
        
        # Career Summary
        print("\n🏁 CAREER SUMMARY")
        print("─" * 70)
        print_summary(player1, log1)
        print_summary(player2, log2)
        print_ai_summaries(ai_rivals)

def main(cli_only=False):
    _configure_console_encoding()
    if not cli_only and "--cli" not in sys.argv:
        try:
            from tui.app import main as tui_main
            tui_main()
            return
        except ImportError:
            pass
    while True:
        display_start_screen()
        choice = input("\nSelect option (1-4): ").strip()
        
        if choice == "1":
            main_game_loop()
        
        elif choice == "2":
            # Quick Match
            temp_player1 = Player("Player 1")
            temp_player2 = Player("Player 2")
            simulate_head_to_head(temp_player1, temp_player2)
            input("\nPress Enter to continue...")
        
        elif choice == "3":
            print("\n👋 Thanks for playing!")
            break

        elif choice == "4":
            manager_mode_main()
        
        else:
            print("❌ Invalid option!")
            input("\nPress Enter to continue...")

if __name__ == "__main__":
    main()

