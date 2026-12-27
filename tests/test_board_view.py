import unittest
from types import SimpleNamespace
from unittest.mock import patch

import plotly.graph_objects as go

from app import (
    GameView, board_figure, ring_cursor, stick_index_from_point,
    stick_index_from_points, update_stick_highlight,
)
from game_logic import Game, GameState


class BoardViewTest(unittest.TestCase):
    def test_hover_highlights_a_stick_and_opponent_turn_dims_board(self):
        board = [[] for _ in range(16)]
        active = board_figure(board, hover_index=4)
        inactive = board_figure(board, is_my_turn=False)

        self.assertEqual(active.data[4].color, "#39ff88")
        self.assertEqual(active.data[4].name, "Stick 5")
        self.assertEqual(active.data[4].hoverinfo, "none")
        self.assertIsNone(active.data[4].hovertext)
        self.assertAlmostEqual(max(active.data[4].x) - min(active.data[4].x), 0.38)
        self.assertAlmostEqual(max(inactive.data[4].x) - min(inactive.data[4].x), 0.32)
        self.assertEqual(
            len([trace for trace in inactive.data[:16] if isinstance(trace, go.Mesh3d)]),
            16,
        )
        self.assertIn("Board", [trace.name for trace in inactive.data])
        self.assertIn("Soft stick shadows", [trace.name for trace in inactive.data])
        self.assertNotEqual(active.layout.scene.bgcolor, inactive.layout.scene.bgcolor)
        self.assertEqual(active.layout.hovermode, "closest")
        self.assertEqual(active.layout.scene.dragmode, "orbit")
        self.assertEqual(active.layout.scene.xaxis.range, active.layout.scene.yaxis.range)
        board_trace = next(trace for trace in active.data if trace.name == "Board")
        self.assertAlmostEqual(max(board_trace.x) - min(board_trace.x), max(board_trace.y) - min(board_trace.y))
        self.assertAlmostEqual(
            min(board_trace.x) - active.layout.scene.xaxis.range[0],
            active.layout.scene.xaxis.range[1] - max(board_trace.x),
        )
        self.assertAlmostEqual(active.data[0].lighting.specular, 0.06)
        self.assertGreater(active.data[0].lighting.roughness, 0.9)
        self.assertNotEqual(ring_cursor("#ff4444"), ring_cursor("#3c424b"))

    def test_hover_highlight_does_not_change_camera_or_stick_geometry(self):
        figure = board_figure([[] for _ in range(16)])
        camera = figure.layout.scene.camera.to_plotly_json()
        stick_coordinates = tuple(figure.data[4].x), tuple(figure.data[4].y), tuple(figure.data[4].z)

        update_stick_highlight(figure, 4, "#a97648")
        self.assertEqual(figure.data[4].color, "#39ff88")
        self.assertEqual(figure.data[4].lighting.fresnel, 1)
        self.assertEqual(
            [trace.color for trace in figure.data[:16]].count("#39ff88"), 1
        )
        update_stick_highlight(figure, 7, "#a97648")
        self.assertEqual(figure.data[4].color, "#a97648")
        self.assertEqual(figure.data[7].color, "#39ff88")
        self.assertEqual(
            [trace.color for trace in figure.data[:16]].count("#39ff88"), 1
        )
        update_stick_highlight(figure, None, "#a97648")

        self.assertEqual(figure.data[4].color, "#a97648")
        self.assertEqual(figure.data[4].lighting.fresnel, 0)
        self.assertNotIn("#39ff88", [trace.color for trace in figure.data[:16]])
        self.assertEqual(figure.layout.scene.camera.to_plotly_json(), camera)
        self.assertEqual(
            (tuple(figure.data[4].x), tuple(figure.data[4].y), tuple(figure.data[4].z)),
            stick_coordinates,
        )

    def test_stick_selection_uses_stable_identity_or_nearby_hit_coordinates(self):
        self.assertEqual(stick_index_from_point({"customdata": 6, "curveNumber": 19}), 6)
        self.assertEqual(stick_index_from_point({"curveNumber": 7}), 7)
        self.assertEqual(stick_index_from_point({"curveNumber": 20, "customdata": 9}), 9)
        self.assertIsNone(stick_index_from_point({"curveNumber": 20, "x": 1.2, "y": 2.1}))
        self.assertEqual(
            stick_index_from_points([
                {"curveNumber": 20},
                {"curveNumber": 3},
                {"curveNumber": 7},
            ]),
            3,
        )

    def test_board_gesture_selects_only_valid_stick_indices(self):
        view = GameView.__new__(GameView)
        view._board_render_pending = False
        moves = []
        view.play_move = moves.append

        for value in ("install", "clicked-9-1", "clicked-16-2", "clicked-x-3"):
            view.on_board_gesture_state(SimpleNamespace(new=value))
        self.assertEqual(moves, [9])

    def test_camera_is_preserved_when_board_is_rebuilt(self):
        view = GameView()
        camera = {"eye": {"x": -2, "y": 1, "z": 0.5}}
        view.board.relayout_data = {"scene.camera": camera}
        with patch("app.service.rooms", {"game": SimpleNamespace(
            game=SimpleNamespace(
                board=[[] for _ in range(16)],
                state=GameState.WAITING,
                get_current_player=lambda: "red",
                get_tokens_remaining=lambda color: 32,
                game_id="game",
                is_full=lambda: False,
            ),
            winner=None,
        )}):
            view.player.game_id = "game"
            view.refresh()
        self.assertEqual(view.board.object.layout.scene.camera.eye.x, -2)

    def test_consecutive_moves_are_animated_in_order(self):
        view = GameView()
        game = Game("game")
        game.add_player("red", "red")
        game.add_player("black", "black")
        room = SimpleNamespace(game=game, winner=None)
        view.player.game_id = "game"
        view.player.color = "red"

        with patch("app.service.rooms", {"game": room}):
            view.refresh()
            game.drop_token(3, "red")
            view.refresh()
            first = view.animation["id"]
            original_figure = view.board.object
            game.drop_token(7, "black")
            view.refresh()
            self.assertIs(view.board.object, original_figure)
            self.assertEqual(view.animation["index"], 3)
            self.assertEqual([item["index"] for item in view._animation_queue], [7])

            view.on_board_gesture_state(SimpleNamespace(new=f"finished-{first}"))
            second = view.animation["id"]
            self.assertEqual(view.animation["index"], 7)
            self.assertEqual(view.animation["board"][3], ["red"])
            view.on_board_gesture_state(SimpleNamespace(new=f"finished-{first}"))
            self.assertEqual(view.animation["id"], second)
            view.on_board_gesture_state(SimpleNamespace(new=f"finished-{second}"))
            self.assertIsNone(view.animation)
            self.assertEqual(len(view.board.object.data), 21)

    def test_move_waits_for_rotation_gesture_to_finish(self):
        view = GameView()
        game = Game("game")
        game.add_player("red", "red")
        game.add_player("black", "black")
        view.player.game_id = "game"
        view.player.color = "black"
        with patch("app.service.rooms", {"game": SimpleNamespace(game=game, winner=None)}):
            view.refresh()
            original_figure = view.board.object
            view.on_board_gesture_state(SimpleNamespace(new="pressed-1"))
            game.drop_token(3, "red")
            view.refresh()
            self.assertIs(view.board.object, original_figure)
            self.assertIsNone(view.animation)
            view.on_board_gesture_state(SimpleNamespace(new="released-1"))
            self.assertEqual(view.animation["index"], 3)
            self.assertFalse(view._board_render_pending)

    def test_drop_ring_uses_animated_vertical_position(self):
        board = [[] for _ in range(16)]
        board[9].append("red")
        placed = board_figure(board)
        low = board_figure(board, dropping={"index": 0, "color": "red", "z": 1})
        high = board_figure(board, dropping={"index": 0, "color": "red", "z": 2})

        self.assertEqual(set(placed.data[-1].customdata), {9})
        self.assertIsInstance(low.data[-1], go.Mesh3d)
        self.assertEqual(low.data[-1].name, "Dropping ring")
        self.assertEqual(set(low.data[-1].customdata), {0})
        self.assertAlmostEqual(
            sum(high.data[-1].z) / len(high.data[-1].z)
            - sum(low.data[-1].z) / len(low.data[-1].z),
            1,
        )


if __name__ == "__main__":
    unittest.main()
