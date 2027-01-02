import json
import shutil
import subprocess
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import plotly.graph_objects as go
from bokeh.document import Document

from app import (
    GameView, RING_COLORS, RING_TEMPLATE, board_figure, create_app, ring_cursor,
)
from game_logic import Game, GameState
from game_service import GameService, Room


class BoardViewTest(unittest.TestCase):
    def test_application_renders_server_document(self):
        document = create_app().server_doc(Document())
        self.assertTrue(document.roots)

    @unittest.skipUnless(shutil.which("node"), "Node.js is required for browser callback tests")
    def test_touch_and_mouse_interactions(self):
        with patch("app.pn.state.onload") as onload, patch("app.pn.state.add_periodic_callback"):
            view = GameView()
            root = view.layout.get_root()
            onload.call_args.args[0]()
        model = view._gesture_state._models[root.id][0]
        code = model.js_property_callbacks["change:value"][0].code
        result = subprocess.run(
            [shutil.which("node"), str(Path(__file__).with_name("touch_interaction.js"))],
            input=json.dumps(code), text=True, capture_output=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_hover_highlights_a_stick_and_opponent_turn_dims_board(self):
        active = board_figure(hover_index=4)
        inactive = board_figure(is_my_turn=False)

        self.assertEqual(active.data[4].color, "#39ff88")
        self.assertEqual(active.data[4].name, "Stick 5")
        self.assertEqual(active.data[4].hoverinfo, "none")
        self.assertIsNone(active.data[4].hovertext)
        for trace, body_width in ((active.data[4], 0.38), (inactive.data[4], 0.32)):
            body = [x for x, z in zip(trace.x, trace.z) if z < 4]
            cap = [x for x, z in zip(trace.x, trace.z) if 4.1 <= z < 4.15]
            self.assertAlmostEqual(max(body) - min(body), body_width)
            self.assertGreater(max(cap) - min(cap), body_width)
            self.assertGreater(max(trace.z), 4.1)
            self.assertEqual(set(trace.customdata), {4})
        self.assertEqual(set(active.data[4].vertexcolor), {"#39ff88"})
        self.assertGreater(len(set(inactive.data[4].vertexcolor)), 4)
        self.assertEqual(
            len([trace for trace in inactive.data[:16] if isinstance(trace, go.Mesh3d)]),
            16,
        )
        self.assertIn("Board", [trace.name for trace in inactive.data])
        self.assertIn("Soft stick shadows", [trace.name for trace in inactive.data])
        self.assertNotEqual(active.layout.scene.bgcolor, inactive.layout.scene.bgcolor)
        self.assertEqual(active.layout.hovermode, "closest")
        self.assertEqual(active.layout.scene.dragmode, "orbit")
        self.assertAlmostEqual(active.layout.scene.camera.center.z, -0.23)
        self.assertEqual(active.layout.scene.xaxis.range, active.layout.scene.yaxis.range)
        board_trace = next(trace for trace in active.data if trace.name == "Board")
        self.assertAlmostEqual(max(board_trace.x) - min(board_trace.x), max(board_trace.y) - min(board_trace.y))
        self.assertAlmostEqual(
            min(board_trace.x) - active.layout.scene.xaxis.range[0],
            active.layout.scene.xaxis.range[1] - max(board_trace.x),
        )
        def luminance(color):
            channels = [int(color[offset:offset + 2], 16) / 255 for offset in (1, 3, 5)]
            linear = [value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in channels]
            return sum(value * weight for value, weight in zip(linear, (0.2126, 0.7152, 0.0722)))

        for figure in (active, inactive):
            base = next(trace for trace in figure.data if trace.name == "Board")
            board_light = luminance(base.color)
            stick_light = luminance(figure.data[0].color)
            self.assertGreater((board_light + 0.05) / (stick_light + 0.05), 2)
            grain_light = [luminance(color) for color in base.vertexcolor]
            self.assertGreater(len(set(base.vertexcolor)), 20)
            self.assertGreater(max(grain_light) - min(grain_light), 0.1)
            self.assertGreater(
                (sum(grain_light) / len(grain_light) + 0.05) / (stick_light + 0.05), 1.8,
            )
            self.assertEqual(len(set(base.z)), 1)
        self.assertAlmostEqual(active.data[0].lighting.specular, 0.06)
        self.assertGreater(active.data[0].lighting.roughness, 0.9)
        self.assertNotEqual(ring_cursor(RING_COLORS["red"]), ring_cursor(RING_COLORS["black"]))

    def test_board_spacing_and_thicker_rings(self):
        figure = board_figure()
        center = lambda values: (min(values) + max(values)) / 2
        self.assertAlmostEqual(center(figure.data[1].x) - center(figure.data[0].x), 1.5)
        self.assertAlmostEqual(center(figure.data[4].y) - center(figure.data[0].y), 1.5)
        self.assertGreater(max(RING_TEMPLATE["z"]) - min(RING_TEMPLATE["z"]), 0.18)
        self.assertGreater(max(RING_TEMPLATE["x"]) - min(RING_TEMPLATE["x"]), 0.8)

    def test_browser_restyle_is_not_echoed_back_to_figure(self):
        view = GameView()
        with patch.object(view.board.object, "plotly_restyle") as restyle:
            view.board.restyle_data = [{"z": [[4.5, 4.6]]}, [0]]
            restyle.assert_not_called()

    def test_selectable_sticks_and_blue_turn_label_follow_game_state(self):
        view = GameView()
        game = Game("game")
        game.add_player("red", "red")
        game.add_player("black", "black")
        game.board[0] = ["red", "black", "red", "black"]
        view.player.game_id = "game"
        view.player.color = "red"
        with patch("app.service.rooms", {"game": SimpleNamespace(game=game, winner=None, last_move=None)}):
            view.refresh()
            selectable = json.loads(view._board_state.value)["selectable"]
            self.assertNotIn(0, selectable)
            self.assertIn(1, selectable)
            self.assertIn(">YOU PLAY RED</div>", view.identity.object)
            self.assertIn(f'background:{RING_COLORS["red"]}', view.identity.object)
            self.assertIn("color:#10111d", view.identity.object)
            game.current_player_color = "black"
            view.refresh()
            self.assertEqual(json.loads(view._board_state.value)["selectable"], [])
            self.assertIn(">BLUE's TURN</div>", view.turn.object)
            self.assertIn(f'background:{RING_COLORS["black"]}', view.turn.object)
            self.assertIn('aria-label="BLUE: 32 tokens remaining"', view.tokens.object)
            view.player.color = "black"
            view.refresh()
            self.assertIn(">YOU PLAY BLUE</div>", view.identity.object)
            self.assertIn(f'background:{RING_COLORS["black"]}', view.identity.object)
            self.assertIn("color:#10111d", view.identity.object)

    def test_lobby_game_and_token_indicators_follow_game_flow(self):
        service = GameService()
        red, blue = GameView(), GameView()
        red.player.notify = red.refresh
        blue.player.notify = blue.refresh
        with patch("app.service", service):
            red.refresh()
            blue.refresh()
            self.assertTrue(red.lobby_screen.visible)
            self.assertFalse(red.game_screen.visible)
            red.perform(service.join, red.player, "missing")
            self.assertTrue(red.lobby_notice.visible)
            self.assertIn("not found", red.lobby_notice.object)
            red.create_button.clicks += 1
            self.assertFalse(red.lobby_screen.visible)
            self.assertTrue(red.game_screen.visible)
            self.assertFalse(red.lobby_notice.visible)
            self.assertTrue(red.game_id.visible)
            self.assertFalse(red.turn.visible)
            self.assertFalse(red.board_area.visible)
            self.assertNotEqual(red._gesture_state.value, "install")
            self.assertEqual(red.tokens.object.count('aria-hidden="true"'), 64)

            blue.refresh_lobby()
            self.assertEqual(blue.lobby_games[0].name, red.player.game_id)
            blue.lobby_games[0].clicks += 1
            self.assertTrue(blue.game_screen.visible)
            self.assertFalse(red.game_id.visible)
            self.assertTrue(red.turn.visible)
            self.assertTrue(red.board_area.visible)
            self.assertEqual(red._gesture_state.value, "install")
            self.assertIn(">RED's TURN</div>", blue.turn.object)
            self.assertIn(">YOU PLAY BLUE</div>", blue.identity.object)

            self.assertFalse(blue.play_move(3))
            self.assertTrue(blue.status.visible)
            self.assertIn("not valid", blue.status.object)
            service.move(red.player, 3)
            for view in (red, blue):
                self.assertIn('aria-label="RED: 31 tokens remaining"', view.tokens.object)
                self.assertIn('aria-label="BLUE: 32 tokens remaining"', view.tokens.object)
                self.assertEqual(view.tokens.object.count('aria-hidden="true"'), 63)
                self.assertIn(">BLUE's TURN</div>", view.turn.object)

            game = service.rooms[red.player.game_id].game
            game.tokens_per_player["red"] = 0
            red.refresh()
            self.assertIn('aria-label="RED: 0 tokens remaining"', red.tokens.object)
            self.assertEqual(red.tokens.object.count('aria-hidden="true"'), 32)
            service.leave(red.player)
            self.assertTrue(blue.lobby_screen.visible)
            self.assertFalse(blue.game_screen.visible)
            self.assertIn("disconnected", blue.lobby_notice.object)

    def test_leave_button_returns_to_the_lobby(self):
        service = GameService()
        red, blue = GameView(), GameView()
        red.player.notify = red.refresh
        blue.player.notify = blue.refresh
        with patch("app.service", service):
            red.create_button.clicks += 1
            service.join(blue.player, red.player.game_id)
            red.leave_button.clicks += 1
            self.assertEqual(service.rooms, {})
            for view in (red, blue):
                self.assertTrue(view.lobby_screen.visible)
                self.assertFalse(view.game_screen.visible)
            self.assertFalse(red.lobby_notice.visible)
            self.assertIn("disconnected", blue.lobby_notice.object)

    def test_moves_send_only_a_small_state_and_keep_the_board_figure(self):
        service = GameService()
        red, blue = GameView(), GameView()
        red.player.notify = red.refresh
        blue.player.notify = blue.refresh
        with patch("app.service", service):
            service.create(red.player)
            service.join(blue.player, red.player.game_id)
            figures = [red.board.object, blue.board.object]
            red._move_request.value = "clicked-9-1"
            for view in (red, blue):
                state = json.loads(view._board_state.value)
                self.assertEqual(state["board"][9], ["red"])
                self.assertEqual(state["last"], [9, "red", 0])
                self.assertLess(len(view._board_state.value), 1000)
            self.assertEqual([red.board.object, blue.board.object], figures)
            self.assertTrue(json.loads(blue._board_state.value)["active"])
            self.assertFalse(json.loads(red._board_state.value)["active"])
            red.leave_game()
            self.assertEqual(red._board_state.value, "")

    def test_state_lists_winning_ring_positions(self):
        game = Game("game")
        game.add_player("red", "red")
        game.add_player("black", "black")
        game.board[0] = ["black"] * 4
        game.state = GameState.FINISHED
        view = GameView()
        view.player.game_id = "game"
        view.player.color = "red"
        room = SimpleNamespace(game=game, winner="black", last_move=(0, "black", 3))
        with patch("app.service.rooms", {"game": room}):
            view.refresh()
        self.assertEqual(
            json.loads(view._board_state.value)["winning"], [[0, 0], [0, 1], [0, 2], [0, 3]],
        )

    def test_board_gesture_selects_only_valid_stick_indices(self):
        view = GameView.__new__(GameView)
        moves = []
        view.play_move = moves.append

        for value in ("install", "clicked-9-1", "clicked-16-2", "clicked-x-3"):
            view.on_board_gesture_state(SimpleNamespace(new=value))
        self.assertEqual(moves, [9])

    def test_rejected_move_cancels_the_matching_preview(self):
        view = GameView.__new__(GameView)
        view._gesture_state = SimpleNamespace(value="")
        view.play_move = lambda index: False
        view.on_board_gesture_state(SimpleNamespace(new="clicked-9-12"))
        self.assertEqual(view._gesture_state.value, "rejected-12")


if __name__ == "__main__":
    unittest.main()
