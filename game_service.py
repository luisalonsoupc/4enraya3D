from dataclasses import dataclass, field
from secrets import token_hex
from typing import Callable

from game_logic import Game, GameState


@dataclass
class Player:
    player_id: str
    notify: Callable[[], None]
    game_id: str | None = None
    color: str | None = None
    message: str = "Create or join a game."


@dataclass
class Room:
    game: Game
    players: dict[str, Player] = field(default_factory=dict)
    winner: str | None = None
    last_move: tuple[int, str, int] | None = None


class GameService:
    def __init__(self):
        self.rooms: dict[str, Room] = {}

    def _notify(self, room: Room):
        for player in room.players.values():
            player.notify()

    def create(self, player: Player):
        self.leave(player)
        game_id = token_hex(6)
        while game_id in self.rooms:
            game_id = token_hex(6)
        game = Game(game_id)
        game.add_player(player.player_id, "red")
        room = Room(game, {"red": player})
        self.rooms[game_id] = room
        player.game_id, player.color = game_id, "red"
        player.message = "Waiting for opponent. Share the game ID."
        self._notify(room)

    def join(self, player: Player, game_id: str):
        room = self.rooms.get(game_id.strip())
        if room is None:
            raise ValueError("Game ID not found.")
        if player.game_id == room.game.game_id:
            raise ValueError("You are already in this game.")
        if room.game.is_full():
            raise ValueError("This game is full.")
        self.leave(player)
        player.game_id, player.color = room.game.game_id, "black"
        room.players["black"] = player
        room.game.add_player(player.player_id, "black")
        self._notify(room)

    def move(self, player: Player, stick_index: int):
        room = self.rooms.get(player.game_id)
        if room is None or player.color is None:
            raise ValueError("You are not in a game.")
        if not isinstance(stick_index, int) or not room.game.is_valid_move(stick_index, player.color):
            raise ValueError("That move is not valid.")
        level = len(room.game.board[stick_index])
        room.game.drop_token(stick_index, player.color)
        room.last_move = (stick_index, player.color, level)
        winner = room.game.check_winner()
        if winner or room.game.is_board_full():
            room.winner = winner or "draw"
            room.game.state = GameState.FINISHED
        self._notify(room)

    def reset(self, player: Player):
        room = self.rooms.get(player.game_id)
        if room is None or room.game.state != GameState.FINISHED:
            raise ValueError("The game has not finished.")
        room.game.reset()
        room.winner = None
        room.last_move = None
        self._notify(room)

    def leave(self, player: Player):
        room = self.rooms.pop(player.game_id, None)
        player.game_id, player.color = None, None
        player.message = "Create or join a game."
        if room is None:
            return
        for other in room.players.values():
            if other is not player:
                other.game_id, other.color = None, None
                other.message = "Opponent disconnected. Create or join a new game."
                other.notify()
