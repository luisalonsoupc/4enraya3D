import unittest

from game_logic import GameState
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
        self.assertEqual(room.game.get_current_player(), "red")
        self.assertEqual(room.game.state, GameState.PLAYING)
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


if __name__ == "__main__":
    unittest.main()
