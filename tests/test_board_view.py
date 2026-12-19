import unittest

import plotly.graph_objects as go

from app import board_figure


class BoardViewTest(unittest.TestCase):
    def test_hover_highlights_a_stick_and_opponent_turn_dims_board(self):
        board = [[] for _ in range(16)]
        active = board_figure(board, hover_index=4)
        inactive = board_figure(board, is_my_turn=False)

        self.assertEqual(active.data[4].line.color, "#ffe06b")
        self.assertEqual(active.data[4].line.width, 14)
        self.assertEqual(len(inactive.data), 16)
        self.assertNotEqual(active.layout.scene.bgcolor, inactive.layout.scene.bgcolor)

    def test_drop_ring_uses_animated_vertical_position(self):
        board = [[] for _ in range(16)]
        low = board_figure(board, dropping={"index": 0, "color": "red", "z": 1})
        high = board_figure(board, dropping={"index": 0, "color": "red", "z": 2})

        self.assertIsInstance(low.data[-1], go.Mesh3d)
        self.assertAlmostEqual(
            sum(high.data[-1].z) / len(high.data[-1].z)
            - sum(low.data[-1].z) / len(low.data[-1].z),
            1,
        )


if __name__ == "__main__":
    unittest.main()
