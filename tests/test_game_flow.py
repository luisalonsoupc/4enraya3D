import unittest
from itertools import product

from game_logic import Game, GameState
from game_service import GameService, Player


class GameFlowTest(unittest.TestCase):
    def setUp(self):
        self.service = GameService()
        self.notifications = []
        self.red = Player("red", lambda: self.notifications.append("red"))
        self.black = Player("black", lambda: self.notifications.append("black"))
        self.service.create(self.red)
        self.game_id = self.red.game_id
        self.service.join(self.black, self.game_id)

    def test_create_join_move_win_and_replay(self):
        room = self.service.rooms[self.game_id]
        self.assertEqual(room.game.players, {"red": "red", "black": "black"})
        with self.assertRaises(ValueError):
            self.service.move(self.black, 0)
        for _ in range(3):
            self.service.move(self.red, 0)
            self.service.move(self.black, 1)
        self.service.move(self.red, 0)
        self.assertEqual(room.winner, "red")
        self.assertEqual(room.game.state, GameState.FINISHED)
        with self.assertRaises(ValueError):
            self.service.move(self.black, 1)
        self.service.reset(self.black)
        self.assertEqual(room.game.board, [[] for _ in range(16)])
        self.assertEqual(room.game.get_current_player(), "black")
        self.assertEqual(room.game.state, GameState.PLAYING)
        self.assertIsNone(room.last_move)
        room.game.reset()
        self.assertEqual(room.game.get_current_player(), "red")
        self.assertIn("red", self.notifications)
        self.assertIn("black", self.notifications)

    def test_invalid_join_preserves_existing_game(self):
        with self.assertRaises(ValueError):
            self.service.join(self.red, "not-a-game")
        self.assertEqual(self.red.game_id, self.game_id)
        self.assertIn(self.game_id, self.service.rooms)
        with self.assertRaises(ValueError):
            self.service.join(Player("third", lambda: None), self.game_id)

    def test_disconnect_ends_game_for_opponent(self):
        self.service.leave(self.red)
        self.assertNotIn(self.game_id, self.service.rooms)
        self.assertIsNone(self.black.game_id)
        self.assertIn("disconnected", self.black.message)

    def test_wins_are_detected_in_all_76_board_lines(self):
        directions = [
            direction for direction in product((-1, 0, 1), repeat=3)
            if direction != (0, 0, 0)
            and next(component for component in direction if component) == 1
        ]
        lines = []
        for direction in directions:
            for start in product(range(4), repeat=3):
                points = [
                    tuple(start[axis] + step * direction[axis] for axis in range(3))
                    for step in range(4)
                ]
                if all(all(0 <= coordinate < 4 for coordinate in point) for point in points):
                    lines.append(points)
        self.assertEqual(len(lines), 76)
        for color in ("red", "black"):
            for points in lines:
                with self.subTest(color=color, points=points):
                    game = Game("test")
                    for x, y, z in points:
                        stick = game.board[y * 4 + x]
                        stick.extend([None] * (z + 1 - len(stick)))
                        stick[z] = color
                    self.assertEqual(game.check_winner(), color)
                    self.assertEqual(game.winning_positions(color), set(points))
                    x, y, z = points[-1]
                    game.board[y * 4 + x][z] = None
                    self.assertIsNone(game.check_winner())
                    self.assertEqual(game.winning_positions(color), set())

    def test_multiple_winning_lines_include_only_their_rings(self):
        game = Game("test")
        for index in (0, 1, 2, 3, 4, 8, 12, 10):
            game.board[index].append("red")
        expected = {(x, 0, 0) for x in range(4)} | {(0, y, 0) for y in range(4)}
        self.assertEqual(game.winning_positions("red"), expected)

    def test_diagonal_and_blue_wins_finish_the_game(self):
        for red_moves, blue_moves, winner in (
            ([0, 5, 10, 15], [1, 2, 4], "red"),
            ([0, 1, 2, 4], [12, 13, 14, 15], "black"),
        ):
            with self.subTest(winner=winner):
                service = GameService()
                red = Player("red", lambda: None)
                blue = Player("blue", lambda: None)
                service.create(red)
                service.join(blue, red.game_id)
                for turn in range(4):
                    service.move(red, red_moves[turn])
                    if turn < len(blue_moves):
                        service.move(blue, blue_moves[turn])
                room = service.rooms[red.game_id]
                self.assertEqual(room.winner, winner)
                self.assertEqual(room.game.state, GameState.FINISHED)
                with self.assertRaises(ValueError):
                    service.move(red, 8)

    def test_playable_space_diagonal_finishes_game(self):
        moves = [0, 5, 5, 10, 10, 4, 10, 15, 1, 15, 2, 15, 15]
        for turn, index in enumerate(moves):
            self.service.move(self.red if turn % 2 == 0 else self.black, index)
            room = self.service.rooms[self.game_id]
            self.assertEqual(room.winner, "red" if turn == len(moves) - 1 else None)
        self.assertEqual(room.game.state, GameState.FINISHED)


if __name__ == "__main__":
    unittest.main()
