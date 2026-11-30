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
            if self._check_color_winner(color):
                return color
        return None
    
    def _check_color_winner(self, color):
        positions = self._get_color_positions(color)
        
        if self._check_line_in_positions(positions, 4):
            return True
        return False
    
    def _get_color_positions(self, color):
        positions = set()
        for stick_idx, tokens in enumerate(self.board):
            x = stick_idx % 4
            y = stick_idx // 4
            for z, token_color in enumerate(tokens):
                if token_color == color:
                    positions.add((x, y, z))
        return positions
    
    def _check_line_in_positions(self, positions, line_length):
        if len(positions) < line_length:
            return False
        
        positions_list = list(positions)
        
        for i in range(len(positions_list)):
            if self._check_line_from_position(positions_list[i], positions, line_length):
                return True
        return False
    
    def _check_line_from_position(self, start_pos, all_positions, length):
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
        
        for direction in directions:
            count = 0
            for step in range(-length + 1, length):
                x = start_pos[0] + direction[0] * step
                y = start_pos[1] + direction[1] * step
                z = start_pos[2] + direction[2] * step
                
                if (x, y, z) in all_positions:
                    count += 1
                    if count >= length:
                        return True
                else:
                    count = 0
            
            count = 0
            for step in range(length):
                x = start_pos[0] + direction[0] * step
                y = start_pos[1] + direction[1] * step
                z = start_pos[2] + direction[2] * step
                
                if (x, y, z) in all_positions:
                    count += 1
                else:
                    break
            
            if count >= length:
                return True
        
        return False
    
    def reset(self):
        self.board = [[] for _ in range(16)]
        self.state = GameState.PLAYING
        self.current_player_color = 'red'
        self.tokens_per_player = {
            'red': 32,
            'black': 32
        }
