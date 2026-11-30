import unittest
from unittest.mock import patch

from app import app, games, players, socketio


class GameFlowTest(unittest.TestCase):
    def setUp(self):
        games.clear()
        players.clear()
        self.creator = socketio.test_client(app)
        self.joiner = socketio.test_client(app)

    def tearDown(self):
        self.creator.disconnect()
        self.joiner.disconnect()
        games.clear()
        players.clear()

    def test_create_join_and_first_move(self):
        self.creator.emit('create_game')
        game_id, game = next(iter(games.items()))
        self.assertIn('red', game.players)

        self.joiner.emit('join_game', {'game_id': game_id})
        self.assertTrue(game.is_full())

        self.creator.emit('drop_token', {'stick_index': 0})
        self.assertEqual(game.board[0], ['red'])
        self.assertEqual(game.get_current_player(), 'black')

        with patch.object(socketio, 'emit', wraps=socketio.emit) as emit:
            self.creator.emit('reset_game')
        self.assertEqual(emit.call_args.args[0], 'game_started')
        self.assertEqual(game.board[0], [])
        self.assertEqual(game.get_current_player(), 'red')


if __name__ == '__main__':
    unittest.main()
