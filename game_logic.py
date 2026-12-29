from enum import Enum


class GameState(Enum):
    WAITING = 'waiting'
    PLAYING = 'playing'
    FINISHED = 'finished'


class Game:
    def __init__(self, game_id):
        self.game_id = game_id
        self.state = GameState.WAITING
        
        self.board = [[] for _ in range(16)]
        self.players = {}
        self.current_player_color = None
        self.starting_color = 'red'
        self.tokens_per_player = {
            'red': 32,
            'black': 32
        }
        self.disconnected_players = set()
        self.board_positions = self._generate_positions()
        
    def _generate_positions(self):
        positions = []
        for i in range(4):
            for j in range(4):
                positions.append({
                    'index': i * 4 + j,
                    'x': i,
                    'y': j,
                    'z': 0
                })
        return positions
    
    def add_player(self, player_id, color):
        self.players[color] = player_id
        if self.current_player_color is None:
            self.current_player_color = 'red'
        if len(self.players) == 2:
            self.state = GameState.PLAYING
    
    def is_full(self):
        return len(self.players) >= 2
    
    def set_disconnected(self, player_id):
        self.disconnected_players.add(player_id)
    
    def is_valid_move(self, stick_index, color):
        if self.state != GameState.PLAYING:
            return False
        if self.current_player_color != color:
            return False
        if not (0 <= stick_index < 16):
            return False
        if len(self.board[stick_index]) >= 4:
            return False
        return True
    
    def drop_token(self, stick_index, color):
        self.board[stick_index].append(color)
        self.tokens_per_player[color] -= 1
        self.switch_player()
    
    def switch_player(self):
        self.current_player_color = 'black' if self.current_player_color == 'red' else 'red'
    
    def get_current_player(self):
        return self.current_player_color
    
    def get_board(self):
        return self.board
    
    def get_tokens_remaining(self, color):
        return self.tokens_per_player[color]
    
    def is_board_full(self):
        return all(len(stick) >= 4 for stick in self.board)
    
    def check_winner(self):
        for color in ['red', 'black']:
            if self.winning_positions(color):
                return color
        return None

    def winning_positions(self, color):
        positions = set()
        for stick_idx, tokens in enumerate(self.board):
            x = stick_idx % 4
            y = stick_idx // 4
            for z, token_color in enumerate(tokens):
                if token_color == color:
                    positions.add((x, y, z))

        directions = [
            (1, 0, 0),   # horizontal x
            (0, 1, 0),   # horizontal y
            (0, 0, 1),   # vertical z
            (1, 1, 0),   # diagonal xy
            (1, -1, 0),  # diagonal xy reverse
            (1, 0, 1),   # diagonal xz
            (1, 0, -1),  # diagonal xz reverse
            (0, 1, 1),   # diagonal yz
            (0, 1, -1),  # diagonal yz reverse
            (1, 1, 1),   # 3D diagonal
            (1, 1, -1),  # 3D diagonal
            (1, -1, 1),  # 3D diagonal
            (1, -1, -1)  # 3D diagonal
        ]
        winning = set()
        for x, y, z in positions:
            for dx, dy, dz in directions:
                line = {(x + dx * step, y + dy * step, z + dz * step) for step in range(4)}
                if line <= positions:
                    winning.update(line)
        return winning
    
    def reset(self):
        self.board = [[] for _ in range(16)]
        self.state = GameState.PLAYING
        self.starting_color = 'black' if self.starting_color == 'red' else 'red'
        self.current_player_color = self.starting_color
        self.tokens_per_player = {
            'red': 32,
            'black': 32
        }
