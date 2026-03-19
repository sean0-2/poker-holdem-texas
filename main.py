import pygame
import random
import itertools

# --- Pygame setup ---
pygame.init()
WIDTH, HEIGHT = 1280, 720
FPS = 60
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Texas Hold'em Poker")
clock = pygame.time.Clock()

# Colors
GREEN = (27, 147, 91)
DARK_GREEN = (17, 97, 60)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GRAY = (220, 220, 220)
RED = (220, 40, 50)
BLUE = (33, 144, 241)
YELLOW = (252, 209, 22)

# Font
FONT_SMALL = pygame.font.SysFont("Arial", 18)
FONT_MEDIUM = pygame.font.SysFont("Arial", 26)
FONT_LARGE = pygame.font.SysFont("Arial", 38)

RANKS = ['2', '3', '4', '5', '6', '7', '8', '9', '10', 'J', 'Q', 'K', 'A']
SUITS = ['♥', '♦', '♣', '♠']
RANK_VALUES = {r: i + 2 for i, r in enumerate(RANKS)}


class Card:
    def __init__(self, rank, suit):
        self.rank = rank
        self.suit = suit
        self.value = RANK_VALUES[rank]

    def __str__(self):
        return f"{self.rank}{self.suit}"


class Deck:
    def __init__(self):
        self.cards = [Card(rank, suit) for suit in SUITS for rank in RANKS]

    def shuffle(self):
        random.shuffle(self.cards)

    def deal(self, n=1):
        dealt = self.cards[:n]
        self.cards = self.cards[n:]
        return dealt


class Player:
    def __init__(self, name, is_human=True, start_chips=1000):
        self.name = name
        self.is_human = is_human
        self.stack = start_chips
        self.current_bet = 0
        self.hole_cards = []
        self.status = 'active'  # active / folded / all-in

    def place_bet(self, amount):
        if self.status != 'active':
            return 0

        amount = int(amount)
        amount = min(amount, self.stack)
        self.stack -= amount
        self.current_bet += amount
        if self.stack <= 0:
            self.status = 'all-in'
        return amount

    def fold(self):
        self.status = 'folded'

    def reset_for_new_round(self):
        self.current_bet = 0
        self.hole_cards = []
        if self.stack > 0 and self.status != 'all-in':
            self.status = 'active'


def is_straight(values):
    values = sorted(set(values))
    if len(values) < 5:
        return None
    # A-2-3-4-5 straight special case
    if set([14, 2, 3, 4, 5]).issubset(values):
        return 5
    for i in range(len(values) - 4):
        window = values[i:i + 5]
        if window[4] - window[0] == 4 and len(window) == 5:
            return window[4]
    return None


def evaluate_hand(cards):
    # cards: list of Card, compute best 5-card score from up to 7 cards
    best_score = (-1, [])

    for combo in itertools.combinations(cards, 5):
        score = evaluate_5_card(combo)
        if score > best_score:
            best_score = score

    return best_score


def evaluate_5_card(cards):
    values = sorted((card.value for card in cards), reverse=True)
    suits = [card.suit for card in cards]

    is_flush = len(set(suits)) == 1
    straight_high = is_straight(values)

    counts = {v: values.count(v) for v in set(values)}
    groups = sorted(counts.items(), key=lambda i: (-i[1], -i[0]))
    sorted_values = sorted(values, reverse=True)

    if straight_high and is_flush:
        # straight flush
        return (8, [straight_high])
    if groups[0][1] == 4:
        # four of kind
        quad = groups[0][0]
        kicker = max(v for v in values if v != quad)
        return (7, [quad, kicker])
    if groups[0][1] == 3 and groups[1][1] == 2:
        # full house
        triple, pair = groups[0][0], groups[1][0]
        return (6, [triple, pair])
    if is_flush:
        return (5, sorted_values)
    if straight_high:
        return (4, [straight_high])
    if groups[0][1] == 3:
        triple = groups[0][0]
        kickers = [v for v in sorted_values if v != triple][:2]
        return (3, [triple] + kickers)
    if groups[0][1] == 2 and groups[1][1] == 2:
        high_pair = groups[0][0]
        low_pair = groups[1][0]
        kicker = max(v for v in values if v not in (high_pair, low_pair))
        return (2, [high_pair, low_pair, kicker])
    if groups[0][1] == 2:
        pair = groups[0][0]
        kickers = [v for v in sorted_values if v != pair][:3]
        return (1, [pair] + kickers)
    return (0, sorted_values[:5])


def compare_hands(score_a, score_b):
    if score_a[0] != score_b[0]:
        return score_a[0] - score_b[0]
    # tie-breaker lexicographically
    for a, b in zip(score_a[1], score_b[1]):
        if a != b:
            return a - b
    return 0


class Button:
    def __init__(self, rect, text, color=BLUE, text_color=WHITE):
        self.rect = pygame.Rect(rect)
        self.text = text
        self.color = color
        self.text_color = text_color

    def draw(self, surface):
        pygame.draw.rect(surface, self.color, self.rect, border_radius=8)
        pygame.draw.rect(surface, BLACK, self.rect, 2, border_radius=8)
        label = FONT_MEDIUM.render(self.text, True, self.text_color)
        label_rect = label.get_rect(center=self.rect.center)
        surface.blit(label, label_rect)

    def is_hover(self, pos):
        return self.rect.collidepoint(pos)


class PokerGame:
    def __init__(self):
        self.state = 'menu'
        self.num_human = 1
        self.game_mode = 'normal'
        self.total_rounds = 10
        self.round_counter = 0

        self.deck = None
        self.community_cards = []
        self.pot = 0
        self.current_bet = 0
        self.min_raise = 50
        self.current_player_idx = 0
        self.betting_cycle = []
        self.betting_turn = 0

        self.players = []
        self.active_players = []

        self.winner = None
        self.tutorial_step = 0
        self.action_choice = None
        self.message = ""

        self.setup_buttons()

    def setup_buttons(self):
        self.button_fold = Button((40, 620, 160, 50), 'Fold', RED)
        self.button_check = Button((220, 620, 160, 50), 'Check', GRAY)
        self.button_call = Button((400, 620, 160, 50), 'Call', BLUE)
        self.button_raise = Button((580, 620, 160, 50), 'Raise', YELLOW, BLACK)

        self.menu_buttons = {
            'one': Button((420, 200, 200, 50), '1 Human', BLUE),
            'two': Button((660, 200, 200, 50), '2 Humans', BLUE),
            'normal': Button((420, 280, 200, 50), 'Normal', BLUE),
            'infinite': Button((660, 280, 200, 50), 'Infinite', BLUE),
            'start': Button((540, 360, 200, 60), 'Start Game', GREEN),
        }

        self.tutorial_next = Button((540, 620, 200, 50), 'Next', GREEN)

    def reset_round(self):
        self.deck = Deck()
        self.deck.shuffle()

        for player in self.players:
            player.reset_for_new_round()

        self.community_cards = []
        self.pot = 0
        self.current_bet = 0
        self.betting_turn = 0
        self.current_player_idx = 0
        self.action_choice = None
        self.message = "Pre-flop betting"

        # Deal hole cards
        for player in self.players:
            if player.stack > 0:
                player.hole_cards = self.deck.deal(2)
                player.status = 'active'
            else:
                player.status = 'folded'

        self.update_active_players()

        # Pre-flop round starts with all active players
        self.betting_cycle = [i for i, p in enumerate(self.players) if p.status == 'active']
        self.current_player_idx = self.betting_cycle[0] if self.betting_cycle else 0
        self.current_bet = 0

    def update_active_players(self):
        self.active_players = [p for p in self.players if p.status == 'active' or p.status == 'all-in']

    def start_game(self):
        self.players = []
        if self.num_human >= 1:
            self.players.append(Player('You', True))
        if self.num_human == 2:
            self.players.append(Player('Player 2', True))
        if self.num_human == 1:
            self.players.append(Player('Computer', False))

        self.round_counter = 0
        self.start_round()

    def start_round(self):
        if self.game_mode == 'normal' and self.round_counter >= self.total_rounds:
            self.state = 'game_over'
            self.message = "Normal mode rounds complete"
            return

        self.round_counter += 1
        self.reset_round()
        self.state = 'play'

    def get_active_player(self):
        if not self.betting_cycle:
            return None
        idx = self.betting_cycle[self.current_player_idx]
        return self.players[idx]

    def next_player_index(self):
        if not self.betting_cycle:
            return 0
        return (self.current_player_idx + 1) % len(self.betting_cycle)

    def in_betting(self):
        return self.state == 'play' and len(self.betting_cycle) > 1

    def apply_action(self, player, action):
        if player.status != 'active':
            return

        action = action.lower()
        if action == 'fold':
            player.fold()
            self.message = f"{player.name} folded."
            self.update_active_players()
            self.betting_cycle = [i for i in self.betting_cycle if self.players[i].status == 'active' or self.players[i].status == 'all-in']

        elif action == 'check':
            self.message = f"{player.name} checked."

        elif action == 'call':
            to_call = self.current_bet - player.current_bet
            bet = player.place_bet(to_call)
            self.pot += bet
            self.message = f"{player.name} called {bet}."

        elif action == 'raise':
            to_call = self.current_bet - player.current_bet
            raise_amount = max(self.min_raise, to_call + self.min_raise)
            total_amount = to_call + raise_amount
            bet = player.place_bet(total_amount)
            if bet > 0:
                self.current_bet = player.current_bet
                self.pot += bet
                self.message = f"{player.name} raised {bet} (total bet {player.current_bet})."
            else:
                self.message = f"{player.name} cannot raise (insufficient chips)."

    def ai_decision(self, player):
        # Basic hand estimate with available cards
        all_cards = player.hole_cards + self.community_cards
        score = evaluate_hand(all_cards) if len(all_cards) >= 2 else ((0, [0]))

        max_bet = self.current_bet
        call_cost = max_bet - player.current_bet

        if score[0] >= 4 and player.stack > call_cost:  # straight or better
            return 'raise'
        if score[0] >= 2 and player.stack > call_cost:  # two pair+ maybe call
            return 'call' if call_cost <= player.stack else 'fold'
        if call_cost == 0:
            return 'check'
        if call_cost <= player.stack * 0.2:
            return 'call'
        return 'fold'

    def proceed_betting(self):
        if len(self.active_players) <= 1:
            return

        player = self.get_active_player()
        if not player:
            return

        if player.is_human:
            # wait for click action via self.action_choice set from input
            if self.action_choice is None:
                return
            action = self.action_choice
            self.action_choice = None
        else:
            action = self.ai_decision(player)

        self.apply_action(player, action)

        if len(self.active_players) <= 1:
            return

        # Move next
        self.current_player_idx = self.next_player_index()

        # when loop completes around and all have matched bets, resolve stage
        if self.current_player_idx == 0:
            all_matched = True
            target_bet = max(p.current_bet for p in self.active_players if p.status == 'active' or p.status == 'all-in')
            for p in self.active_players:
                if p.status == 'active' and p.current_bet != target_bet:
                    all_matched = False
                    break
            if all_matched:
                self.advance_stage()

    def advance_stage(self):
        for p in self.players:
            p.current_bet = 0

        stages = ['preflop', 'flop', 'turn', 'river', 'showdown']
        if self.betting_turn >= len(stages) - 1:
            self.resolve_round()
            return

        self.betting_turn += 1
        self.current_bet = 0
        self.betting_cycle = [i for i, p in enumerate(self.players) if p.status == 'active' or p.status == 'all-in']
        self.current_player_idx = 0

        if stages[self.betting_turn] == 'flop':
            self.community_cards += self.deck.deal(3)
            self.message = 'Flop dealt.'
        elif stages[self.betting_turn] == 'turn':
            self.community_cards += self.deck.deal(1)
            self.message = 'Turn dealt.'
        elif stages[self.betting_turn] == 'river':
            self.community_cards += self.deck.deal(1)
            self.message = 'River dealt.'
        elif stages[self.betting_turn] == 'showdown':
            self.resolve_round()

    def resolve_round(self):
        active = [p for p in self.players if p.status != 'folded']
        if len(active) == 1:
            winner = active[0]
            winner.stack += self.pot
            self.message = f"{winner.name} wins pot {self.pot} by default."
            self.pot = 0
            self.state = 'round_end'
            return

        best_score = None
        winners = []
        for p in active:
            score = evaluate_hand(p.hole_cards + self.community_cards)
            if best_score is None or compare_hands(score, best_score) > 0:
                best_score = score
                winners = [p]
            elif compare_hands(score, best_score) == 0:
                winners.append(p)

        share = self.pot // len(winners)
        for w in winners:
            w.stack += share
        winner_names = ", ".join(w.name for w in winners)
        self.message = f"Winner(s): {winner_names}. Each wins {share}."

        self.pot = 0
        self.state = 'round_end'

    def draw_card(self, card, pos):
        card_w, card_h = 60, 90
        x, y = pos
        pygame.draw.rect(screen, WHITE, (x, y, card_w, card_h), border_radius=8)
        pygame.draw.rect(screen, BLACK, (x, y, card_w, card_h), 2, border_radius=8)

        rank_surface = FONT_SMALL.render(card.rank, True, BLACK)
        suit_surface = FONT_SMALL.render(card.suit, True, BLACK)
        screen.blit(rank_surface, (x + 6, y + 6))
        screen.blit(suit_surface, (x + 6, y + 26))

    def draw(self):
        screen.fill(DARK_GREEN)

        # Table region
        pygame.draw.rect(screen, GREEN, (40, 40, WIDTH - 80, HEIGHT - 160), border_radius=20)

        # HUD
        info_text = FONT_MEDIUM.render(f"Round {self.round_counter} - Pot: {self.pot}", True, WHITE)
        screen.blit(info_text, (50, 50))
        mode_text = FONT_SMALL.render(f"Mode: {self.game_mode} | Remaining rounds: {max(0, self.total_rounds - self.round_counter)}", True, WHITE)
        screen.blit(mode_text, (50, 90))

        # Community cards
        for i, card in enumerate(self.community_cards):
            self.draw_card(card, (450 + i * 70, 200))

        # Players
        for i, player in enumerate(self.players):
            base_x = 100 + i * 540
            base_y = 320
            status_color = WHITE
            if player.status == 'folded':
                status_color = GRAY
            elif player.status == 'all-in':
                status_color = YELLOW

            pygame.draw.rect(screen, BLACK, (base_x - 10, base_y - 10, 380, 180), 2, border_radius=12)
            name_text = FONT_MEDIUM.render(player.name, True, status_color)
            stack_text = FONT_MEDIUM.render(f"Stack: {player.stack}", True, status_color)
            bet_text = FONT_SMALL.render(f"Bet: {player.current_bet}", True, status_color)
            status_text = FONT_SMALL.render(f"Status: {player.status}", True, status_color)

            screen.blit(name_text, (base_x + 10, base_y + 10))
            screen.blit(stack_text, (base_x + 10, base_y + 50))
            screen.blit(bet_text, (base_x + 10, base_y + 80))
            screen.blit(status_text, (base_x + 10, base_y + 110))

            # Hole card display
            card_x = base_x + 220
            for j, card in enumerate(player.hole_cards):
                if not player.is_human and player.status != 'folded' and self.state == 'play' and player.name == 'Computer':
                    # hide opponent hole cards until showdown
                    pygame.draw.rect(screen, BLUE, (card_x + j * 70, base_y + 40, 60, 90), border_radius=8)
                    pygame.draw.rect(screen, BLACK, (card_x + j * 70, base_y + 40, 60, 90), 2, border_radius=8)
                else:
                    self.draw_card(card, (card_x + j * 70, base_y + 40))

        # Highlight current player
        if self.state == 'play' and self.betting_cycle:
            current_idx = self.betting_cycle[self.current_player_idx]
            player = self.players[current_idx]
            highlight_x = 90 + current_idx * 540
            pygame.draw.rect(screen, YELLOW, (highlight_x, 310, 400, 200), 4, border_radius=14)

        # Buttons and messages
        if self.state == 'play' and self.get_active_player() and self.get_active_player().is_human:
            self.button_fold.draw(screen)
            self.button_check.draw(screen)
            self.button_call.draw(screen)
            self.button_raise.draw(screen)

        message_surf = FONT_MEDIUM.render(self.message, True, WHITE)
        screen.blit(message_surf, (50, 640))

        if self.state == 'menu':
            title = FONT_LARGE.render('Texas Hold\'em Poker', True, WHITE)
            screen.blit(title, (430, 110))
            self.menu_buttons['one'].draw(screen)
            self.menu_buttons['two'].draw(screen)
            self.menu_buttons['normal'].draw(screen)
            self.menu_buttons['infinite'].draw(screen)
            self.menu_buttons['start'].draw(screen)
            self.draw_selected_menu_options()

        if self.state == 'tutorial':
            self.draw_tutorial()

        if self.state == 'round_end':
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 180))
            screen.blit(overlay, (0, 0))
            text = FONT_LARGE.render('Round complete', True, WHITE)
            info = FONT_MEDIUM.render(self.message, True, WHITE)
            cont = FONT_SMALL.render('Click to continue', True, WHITE)
            screen.blit(text, (520, 260))
            screen.blit(info, (500, 310))
            screen.blit(cont, (540, 370))

        if self.state == 'game_over':
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((0, 0, 0, 220))
            screen.blit(overlay, (0, 0))
            text = FONT_LARGE.render('Game Over', True, WHITE)
            info = FONT_MEDIUM.render(self.message, True, WHITE)
            screen.blit(text, (540, 280))
            screen.blit(info, (470, 330))

        pygame.display.flip()

    def draw_selected_menu_options(self):
        label = FONT_SMALL.render(f"Selected: {self.num_human} human(s), {self.game_mode}", True, WHITE)
        screen.blit(label, (520, 440))

    def draw_tutorial(self):
        points = [
            'Tutorial: basic rules and controls',
            '1) Each player gets 2 hole cards.',
            '2) Community cards are revealed in stages: flop, turn, river.',
            '3) Use Fold, Check, Call, Raise when it is your turn.',
            '4) Best 5-card poker hand wins the pot.',
            '5) If only one opponent remains, you win automatically.',
        ]
        y = 180
        for i, text in enumerate(points):
            color = WHITE if i != self.tutorial_step else YELLOW
            line = FONT_MEDIUM.render(text, True, color)
            screen.blit(line, (220, y + i * 40))

        self.tutorial_next.draw(screen)

    def handle_menu_click(self, pos):
        if self.menu_buttons['one'].is_hover(pos):
            self.num_human = 1
        elif self.menu_buttons['two'].is_hover(pos):
            self.num_human = 2
        elif self.menu_buttons['normal'].is_hover(pos):
            self.game_mode = 'normal'
        elif self.menu_buttons['infinite'].is_hover(pos):
            self.game_mode = 'infinite'
        elif self.menu_buttons['start'].is_hover(pos):
            self.state = 'tutorial'
            self.tutorial_step = 0
            self.message = 'Welcome to Texas Hold\'em tutorial.'

    def handle_tutorial_click(self, pos):
        if self.tutorial_next.is_hover(pos):
            self.tutorial_step += 1
            if self.tutorial_step > 4:
                self.start_game()
                self.state = 'play'

    def handle_play_click(self, pos):
        if self.state == 'round_end':
            # continue to next round
            if self.game_mode == 'infinite' or self.round_counter < self.total_rounds:
                self.start_round()
            else:
                self.state = 'game_over'
            return

        if self.state == 'game_over':
            return

        active = self.get_active_player()
        if active and active.is_human:
            if self.button_fold.is_hover(pos):
                self.action_choice = 'fold'
            elif self.button_check.is_hover(pos):
                if self.current_bet > active.current_bet:
                    self.action_choice = 'call'
                else:
                    self.action_choice = 'check'
            elif self.button_call.is_hover(pos):
                self.action_choice = 'call'
            elif self.button_raise.is_hover(pos):
                self.action_choice = 'raise'

    def update(self):
        if self.state != 'play':
            return

        if self.round_counter == 0:
            self.start_round()
            return

        # run betting if not end
        self.proceed_betting()

        if self.state == 'play':
            # automatic fallback if only one player remains
            active = [p for p in self.players if p.status != 'folded']
            if len(active) == 1:
                self.resolve_round()


def main():
    game = PokerGame()
    running = True

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                pos = event.pos
                if game.state == 'menu':
                    game.handle_menu_click(pos)
                elif game.state == 'tutorial':
                    game.handle_tutorial_click(pos)
                elif game.state in ('play', 'round_end', 'game_over'):
                    game.handle_play_click(pos)

        game.update()
        game.draw()
        clock.tick(FPS)

    pygame.quit()


if __name__ == '__main__':
    main()
