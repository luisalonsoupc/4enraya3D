import json
import shutil
import subprocess
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import plotly.graph_objects as go

from app import (
    ANIMATION_TIMEOUT_MS, GameView, RING_COLORS, board_figure, ring_cursor,
)
from game_logic import Game, GameState
from game_service import GameService, Room


class BoardViewTest(unittest.TestCase):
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
        board = [[] for _ in range(16)]
        active = board_figure(board, hover_index=4)
        inactive = board_figure(board, is_my_turn=False)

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

    def test_board_spacing_and_thicker_blue_rings(self):
        board = [[] for _ in range(16)]
        board[9].append("black")
        figure = board_figure(board, dropping={"index": 9, "color": "black", "z": 4.8})
        center = lambda values: (min(values) + max(values)) / 2
        self.assertAlmostEqual(center(figure.data[1].x) - center(figure.data[0].x), 1.5)
        self.assertAlmostEqual(center(figure.data[4].y) - center(figure.data[0].y), 1.5)
        for ring in figure.data[-2:]:
            self.assertEqual(ring.color, RING_COLORS["black"])
            self.assertAlmostEqual(center(ring.x), center(figure.data[9].x))
            self.assertAlmostEqual(center(ring.y), center(figure.data[9].y))
            self.assertGreater(max(ring.z) - min(ring.z), 0.18)
            self.assertGreater(max(ring.x) - min(ring.x), 0.8)

    def test_dense_board_contains_every_ring_for_both_turns(self):
        board = [
            ["red" if (index + level) % 2 == 0 else "black" for level in range(4)]
            for index in range(16)
        ]
        for is_my_turn in (True, False):
            figure = board_figure(board, is_my_turn=is_my_turn)
            for color in RING_COLORS:
                trace = next(trace for trace in figure.data if trace.color == RING_COLORS[color])
                self.assertEqual(len(trace.x), 32 * 240)
                self.assertEqual(trace.opacity, 1)
                actual = {
                    (trace.customdata[start], round(sum(trace.z[start:start + 240]) / 240, 2))
                    for start in range(0, len(trace.x), 240)
                }
                expected = {
                    (index, level + 0.45)
                    for index, stick in enumerate(board)
                    for level, token in enumerate(stick) if token == color
                }
                self.assertEqual(actual, expected)

            dropping = board_figure(
                board, is_my_turn=is_my_turn,
                dropping={"index": 0, "color": "red", "z": 4.8},
            )
            self.assertEqual(dropping.data[-1].opacity, 1)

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
        with patch("app.service.rooms", {"game": SimpleNamespace(game=game, winner=None)}):
            view.refresh()
            self.assertNotIn("0", view._selectable_sticks.value.split(","))
            self.assertIn("1", view._selectable_sticks.value.split(","))
            self.assertIn(">YOU PLAY RED</div>", view.identity.object)
            self.assertIn(f'background:{RING_COLORS["red"]}', view.identity.object)
            self.assertIn("color:#10111d", view.identity.object)
            game.current_player_color = "black"
            view.refresh()
            self.assertEqual(view._selectable_sticks.value, "")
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
            self.assertEqual(blue.status.styles["order"], "1")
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

    def test_move_and_drop_results_use_their_own_channels(self):
        view = GameView()
        moves = []
        view.play_move = moves.append
        view._move_request.value = "clicked-9-1"
        view._gesture_state.value = "pressed-2"
        self.assertEqual(moves, [9])
        view.animation = {"id": 4}
        finished = []
        view.finish_animation = finished.append
        view._drop_result.value = "finished-4"
        self.assertEqual(finished, [4])

    def test_board_gesture_selects_only_valid_stick_indices(self):
        view = GameView.__new__(GameView)
        view._board_render_pending = False
        moves = []
        view.play_move = moves.append

        for value in ("install", "clicked-9-1", "clicked-16-2", "clicked-x-3"):
            view.on_board_gesture_state(SimpleNamespace(new=value))
        self.assertEqual(moves, [9])

    def test_rejected_move_cancels_the_matching_preview(self):
        view = GameView.__new__(GameView)
        view._board_render_pending = False
        view._gesture_state = SimpleNamespace(value="")
        view.play_move = lambda index: False
        view.on_board_gesture_state(SimpleNamespace(new="clicked-9-12"))
        self.assertEqual(view._gesture_state.value, "rejected-12")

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
            view.player.color = "red"
            view.refresh()
        self.assertEqual(view.board.object.layout.scene.camera.eye.x, -2)

    def test_new_move_replaces_old_animation_with_latest_board(self):
        view = GameView()
        game = Game("game")
        game.add_player("red", "red")
        game.add_player("black", "black")
        room = Room(game)
        view.player.game_id = "game"
        view.player.color = "red"

        with patch("app.service.rooms", {"game": room}):
            view.refresh()
            game.drop_token(3, "red")
            room.last_move = (3, "red", 0)
            view.refresh()
            first = view.animation["id"]
            original_figure = view.board.object
            game.drop_token(7, "black")
            room.last_move = (7, "black", 0)
            view.refresh()
            self.assertIsNot(view.board.object, original_figure)
            second = view.animation["id"]
            self.assertEqual(view.animation["index"], 7)
            self.assertEqual(view.animation["board"][3], ["red"])
            view.on_board_gesture_state(SimpleNamespace(new=f"finished-{first}"))
            self.assertEqual(view.animation["id"], second)
            view.on_board_gesture_state(SimpleNamespace(new=f"finished-{second}"))
            self.assertIsNone(view.animation)
            self.assertEqual(len(view.board.object.data), 21)

    def test_coalesced_moves_show_all_rings_before_latest_drop(self):
        view = GameView()
        game = Game("game")
        game.add_player("red", "red")
        game.add_player("black", "black")
        room = Room(game)
        view.player.game_id = "game"
        view.player.color = "red"
        with patch("app.service.rooms", {"game": room}):
            view.refresh()
            game.drop_token(3, "red")
            game.drop_token(7, "black")
            room.last_move = (7, "black", 0)
            view.refresh()
            self.assertEqual(view.animation["board"][3], ["red"])
            self.assertEqual(view.animation["board"][7], [])
            self.assertEqual(view.animation["index"], 7)
            view.on_board_gesture_state(SimpleNamespace(new=f"finished-{view.animation['id']}"))
            self.assertEqual(view._displayed_board, game.board)

    def test_local_move_renders_coalesced_opponent_move_during_animation(self):
        view = GameView()
        game = Game("game")
        game.add_player("red", "red")
        game.add_player("black", "black")
        room = Room(game)
        view.player.game_id = "game"
        view.player.color = "red"

        def move(player, index):
            level = len(game.board[index])
            game.drop_token(index, player.color)
            room.last_move = (index, player.color, level)

        with patch("app.service.rooms", {"game": room}), patch("app.service.move", side_effect=move):
            for index in range(12):
                game.board[index] = ["red", "black", "red", "black"]
            game.board[3] = ["red", "black"]
            game.board[7] = ["red", "black"]
            view.refresh()
            game.drop_token(7, "black")
            room.last_move = (7, "black", 2)
            self.assertTrue(view.play_move(3))
            black_rings = [
                trace for trace in view.board.object.data
                if trace.color == RING_COLORS["black"]
            ]
            self.assertEqual(len(black_rings), 1)
            trace = black_rings[0]
            rings = {
                (trace.customdata[start], round(sum(trace.z[start:start + 240]) / 240, 2))
                for start in range(0, len(trace.x), 240)
            }
            self.assertIn((7, 2.45), rings)

    def test_local_move_rebuilds_a_deferred_board(self):
        view = GameView()
        game = Game("game")
        game.add_player("red", "red")
        game.add_player("black", "black")
        room = Room(game)
        view.player.game_id = "game"
        view.player.color = "red"

        def move(player, index):
            game.drop_token(index, player.color)
            room.last_move = (index, player.color, 0)

        with patch("app.service.rooms", {"game": room}), patch("app.service.move", side_effect=move):
            view.refresh()
            view._board_render_pending = True
            self.assertTrue(view.play_move(3))
            self.assertFalse(view.animation["local"])
            self.assertEqual(view.board.object.data[-1].name, "Dropping ring")

    def test_animation_timeout_settles_the_authoritative_board(self):
        view = GameView()
        callbacks = []
        view.document = SimpleNamespace(
            add_timeout_callback=lambda callback, delay: callbacks.append((callback, delay))
        )
        game = Game("game")
        game.add_player("red", "red")
        game.add_player("black", "black")
        room = Room(game)
        view.player.game_id = "game"
        view.player.color = "red"
        clock = [100.0]
        with patch("app.service.rooms", {"game": room}), patch("app.monotonic", lambda: clock[0]):
            view.refresh()
            game.drop_token(3, "red")
            room.last_move = (3, "red", 0)
            view.refresh()
            self.assertEqual(callbacks[0][1], ANIMATION_TIMEOUT_MS)
            clock[0] += 7
            view.on_board_gesture_state(SimpleNamespace(new=f"progress-{view.animation['id']}-1"))
            clock[0] += 1
            callbacks[0][0]()
            self.assertIsNotNone(view.animation)
            clock[0] += 8
            callbacks[1][0]()
            self.assertIsNone(view.animation)
            self.assertNotEqual(view.board.object.data[-1].name, "Dropping ring")
            self.assertEqual(set(view.board.object.data[-1].customdata), {3})

    def test_local_preview_is_kept_until_animation_finishes(self):
        view = GameView()
        game = Game("game")
        game.add_player("red", "red")
        game.add_player("black", "black")
        room = Room(game)
        view.player.game_id = "game"
        view.player.color = "red"

        def move(player, index):
            game.drop_token(index, player.color)
            room.last_move = (index, player.color, 0)

        with patch("app.service.rooms", {"game": room}), patch("app.service.move", side_effect=move):
            view.refresh()
            original_figure = view.board.object
            self.assertTrue(view.play_move(3))
            self.assertIs(view.board.object, original_figure)
            self.assertEqual(view._gesture_state.value, "animate-1-0-3-red-local")
            view.on_board_gesture_state(SimpleNamespace(new="finished-1"))
            self.assertIsNot(view.board.object, original_figure)
            self.assertEqual(set(view.board.object.data[-1].customdata), {3})

    def test_missing_local_preview_falls_back_to_server_trace(self):
        view = GameView()
        game = Game("game")
        game.add_player("red", "red")
        game.add_player("black", "black")
        room = Room(game)
        view.player.game_id = "game"
        view.player.color = "red"

        def move(player, index):
            game.drop_token(index, player.color)
            room.last_move = (index, player.color, 0)

        with patch("app.service.rooms", {"game": room}), patch("app.service.move", side_effect=move):
            view.refresh()
            view.play_move(3)
            view.on_board_gesture_state(SimpleNamespace(new="needtrace-1"))
            self.assertFalse(view.animation["local"])
            self.assertEqual(view._gesture_state.value, "animate-1-0-3-red-remote")
            self.assertEqual(view.board.object.data[-1].name, "Dropping ring")

    def test_local_move_catches_up_an_unfinished_opponent_animation(self):
        view = GameView()
        game = Game("game")
        game.add_player("red", "red")
        game.add_player("black", "black")
        room = Room(game)
        view.player.game_id = "game"
        view.player.color = "red"

        def move(player, index):
            game.drop_token(index, player.color)
            room.last_move = (index, player.color, 0)

        with patch("app.service.rooms", {"game": room}), patch("app.service.move", side_effect=move):
            view.refresh()
            game.drop_token(7, "black")
            room.last_move = (7, "black", 0)
            view.refresh()
            self.assertTrue(view.play_move(3))
            self.assertFalse(view.animation["local"])
            self.assertEqual(view.animation["board"][7], ["black"])
            self.assertEqual(view.board.object.data[-1].name, "Dropping ring")
            previous_ring = next(trace for trace in view.board.object.data if trace.color == RING_COLORS["black"])
            self.assertEqual(set(previous_ring.customdata), {7})

    def test_move_waits_for_rotation_gesture_to_finish(self):
        view = GameView()
        game = Game("game")
        game.add_player("red", "red")
        game.add_player("black", "black")
        view.player.game_id = "game"
        view.player.color = "black"
        room = Room(game)
        with patch("app.service.rooms", {"game": room}):
            view.refresh()
            original_figure = view.board.object
            view.on_board_gesture_state(SimpleNamespace(new="pressed-1"))
            game.drop_token(3, "red")
            room.last_move = (3, "red", 0)
            view.refresh()
            self.assertIs(view.board.object, original_figure)
            self.assertTrue(view._animation_pending)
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

    def test_winning_rings_glow_in_both_views_after_drop_and_clear_on_reset(self):
        game = Game("game")
        game.add_player("red", "red")
        game.add_player("black", "black")
        game.board[0] = ["black"] * 3
        game.board[1] = ["red"]
        room = Room(game)
        views = [GameView(), GameView()]
        for view, color in zip(views, ("red", "black")):
            view.player.game_id = "game"
            view.player.color = color
        with patch("app.service.rooms", {"game": room}):
            for view in views:
                view.refresh()
            game.board[0].append("black")
            room.last_move = (0, "black", 3)
            room.winner = "black"
            game.state = GameState.FINISHED
            for view in views:
                view.refresh()
                self.assertEqual(view.board.object.data[-1].name, "Dropping ring")
                self.assertNotIn("Winning ring", [trace.name for trace in view.board.object.data])
                view.finish_animation(view.animation["id"])
                traces = view.board.object.data
                winning = [trace for trace in traces if trace.name == "Winning ring"]
                self.assertEqual(len(winning), 4)
                self.assertTrue(all(trace.color == RING_COLORS["black"] and trace.opacity == 1 for trace in winning))
                self.assertTrue(all(0.6 <= trace.lighting.ambient < 1 and trace.lighting.diffuse >= 0.8 for trace in winning))
                self.assertTrue(all(trace.lighting.specular >= 0.9 for trace in winning))
                self.assertTrue(all(trace.meta == "black" for trace in winning))
                self.assertEqual(
                    {round(sum(trace.z) / len(trace.z), 2) for trace in winning},
                    {0.45, 1.45, 2.45, 3.45},
                )
            game.reset()
            room.winner = None
            room.last_move = None
            for view in views:
                view.refresh()
                self.assertNotIn("Winning ring", [trace.name for trace in view.board.object.data])


if __name__ == "__main__":
    unittest.main()
