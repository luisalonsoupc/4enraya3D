import os
import time
from math import cos, pi, sin
from uuid import uuid4

import panel as pn
import plotly.graph_objects as go

from game_logic import GameState
from game_service import GameService, Player


pn.extension("plotly")
service = GameService()


def board_figure(board, is_my_turn=True, hover_index=None, dropping=None):
    figure = go.Figure()
    dimmed = not is_my_turn
    stick_color = "#756b61" if dimmed else "#ad9472"
    for index in range(16):
        x, y = index % 4, index // 4
        highlighted = index == hover_index
        figure.add_trace(go.Scatter3d(
            x=[x] * 17, y=[y] * 17, z=[step / 4 for step in range(17)], mode="lines+markers",
            line={"color": "#ffe06b" if highlighted else stick_color, "width": 14 if highlighted else 9},
            marker={"size": 5, "color": "#ffe06b" if highlighted else stick_color},
            hovertext=f"Stick {index + 1}", hoverinfo="text",
            showlegend=False,
        ))

    ring_colors = {"red": "#ff4444", "black": "#252525"}
    for color, marker_color in ring_colors.items():
        x_points, y_points, z_points = [], [], []
        i_faces, j_faces, k_faces = [], [], []

        def add_ring(center_x, center_y, center_z):
            around_steps, tube_steps = 24, 10
            start = len(x_points)
            for around in range(around_steps):
                angle = 2 * pi * around / around_steps
                for tube in range(tube_steps):
                    tube_angle = 2 * pi * tube / tube_steps
                    radius = 0.22 + 0.065 * cos(tube_angle)
                    x_points.append(center_x + radius * cos(angle))
                    y_points.append(center_y + radius * sin(angle))
                    z_points.append(center_z + 0.065 * sin(tube_angle))
            for around in range(around_steps):
                for tube in range(tube_steps):
                    first = start + around * tube_steps + tube
                    second = start + ((around + 1) % around_steps) * tube_steps + tube
                    third = start + ((around + 1) % around_steps) * tube_steps + (tube + 1) % tube_steps
                    fourth = start + around * tube_steps + (tube + 1) % tube_steps
                    i_faces.extend((first, second))
                    j_faces.extend((second, third))
                    k_faces.extend((third, fourth))
                    i_faces.append(first)
                    j_faces.append(third)
                    k_faces.append(fourth)

        for index, stick in enumerate(board):
            for level, token in enumerate(stick):
                if token != color:
                    continue
                add_ring(index % 4, index // 4, level + 0.45)
        if dropping and dropping["color"] == color:
            add_ring(dropping["index"] % 4, dropping["index"] // 4, dropping["z"])
        if x_points:
            figure.add_trace(go.Mesh3d(
                x=x_points, y=y_points, z=z_points,
                i=i_faces, j=j_faces, k=k_faces,
                color=marker_color,
                opacity=0.58 if dimmed else 1,
                lighting={"ambient": 0.45, "diffuse": 0.8, "specular": 0.35, "roughness": 0.45},
                hoverinfo="skip", showlegend=False,
            ))

    background = "#0b0c14" if dimmed else "#10111d"
    figure.update_layout(
        paper_bgcolor=background,
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        uirevision="board",
        scene={
            "bgcolor": background,
            "xaxis": {"range": [-0.7, 3.7], "visible": False},
            "yaxis": {"range": [-0.7, 3.7], "visible": False},
            "zaxis": {"range": [0, 5.2], "visible": False},
            "aspectmode": "cube",
        },
    )
    return figure


class GameView:
    def __init__(self):
        self.document = pn.state.curdoc
        self.player = Player(str(uuid4()), self.schedule_refresh)
        self.status = pn.pane.Markdown(
            "**Create or join a game.**",
            styles={
                "padding": "12px",
                "border-radius": "8px",
                "background": "#202237",
                "font-size": "1.1em",
                "font-weight": "bold",
            },
        )
        self.game_id = pn.pane.Markdown("")
        self.players = pn.pane.Markdown("Red: Waiting | Black: Waiting")
        self.tokens = pn.pane.Markdown("Red tokens: 32 | Black tokens: 32")
        self.board = pn.pane.Plotly(
            board_figure([[] for _ in range(16)]),
            config={"displayModeBar": False, "scrollZoom": True},
            sizing_mode="stretch_width", min_width=300, height=500,
            styles={"flex": "1 1 500px"},
        )
        self.board.param.watch(self.on_board_click, "click_data")
        self.board.param.watch(self.on_board_hover, "hover_data")
        self.create_button = pn.widgets.Button(name="Create Game", button_type="primary")
        self.join_id = pn.widgets.TextInput(name="Game ID")
        self.join_button = pn.widgets.Button(name="Join Game", button_type="primary")
        self.reset_button = pn.widgets.Button(name="Play Again", button_type="primary", visible=False)
        self.lobby_games = pn.Column(sizing_mode="stretch_width")
        self._lobby_game_ids = None
        self.hovered_stick = None
        self.animation = None
        self._displayed_board = None
        self.create_button.on_click(lambda event: self.perform(service.create, self.player))
        self.join_button.on_click(lambda event: self.perform(service.join, self.player, self.join_id.value))
        self.reset_button.on_click(lambda event: self.perform(service.reset, self.player))
        self.stick_buttons = []
        for index in range(16):
            button = pn.widgets.Button(name=str(index + 1), disabled=True, width=55)
            button.on_click(lambda event, index=index: self.play_move(index))
            self.stick_buttons.append(button)
        grid = pn.Column(*[
            pn.Row(*self.stick_buttons[row * 4:(row + 1) * 4])
            for row in range(4)
        ])
        controls = pn.Column(
            "## Game Status", self.status, self.game_id, self.players, self.tokens,
            self.create_button, self.join_id, self.join_button, self.reset_button,
            "### Open games", "Click a game code to join.", self.lobby_games,
            "### Select a stick", grid,
            "Drag the board to rotate. Scroll to zoom. Hover a stick to highlight it, then click to drop a ring.",
            width=300, styles={"flex": "0 1 300px"},
        )
        self.layout = pn.Column(
            "# 4enraya3D",
            pn.FlexBox(self.board, controls, flex_wrap="wrap", sizing_mode="stretch_width"),
            sizing_mode="stretch_width",
        )
        pn.state.on_session_destroyed(lambda session: service.leave(self.player))
        self.refresh()
        pn.state.add_periodic_callback(self.refresh_lobby, period=1500)

    def schedule_refresh(self):
        self.document.add_next_tick_callback(self.refresh)

    def perform(self, action, *args):
        try:
            action(*args)
        except ValueError as error:
            self.status.object = str(error)

    def on_board_click(self, event):
        if not event.new:
            return
        points = event.new.get("points", [])
        if points:
            index = points[0].get("curveNumber")
            if isinstance(index, int) and 0 <= index < 16:
                self.play_move(index)
        self.board.click_data = None

    def on_board_hover(self, event):
        points = (event.new or {}).get("points", [])
        index = points[0].get("curveNumber") if points else None
        room = service.rooms.get(self.player.game_id)
        if (
            room is None or self.player.color is None
            or not isinstance(index, int)
            or not room.game.is_valid_move(index, self.player.color)
        ):
            index = None
        if index != self.hovered_stick:
            self.hovered_stick = index
            self.refresh()

    def play_move(self, index):
        room = service.rooms.get(self.player.game_id)
        if room is None or self.player.color is None:
            self.perform(service.move, self.player, index)
            return
        board_before = [stick[:] for stick in room.game.board]
        color = self.player.color
        try:
            service.move(self.player, index)
        except ValueError as error:
            self.status.object = str(error)
            return
        self.hovered_stick = None
        self.animation = {
            "board": board_before,
            "index": index,
            "color": color,
            "level": len(board_before[index]),
            "started": time.monotonic(),
        }
        self.animate_drop()

    def animate_drop(self):
        if self.animation is None:
            return
        progress = min((time.monotonic() - self.animation["started"]) / 0.45, 1)
        self.refresh()
        if progress >= 1:
            self.animation = None
            self.refresh()
            return
        self.document.add_timeout_callback(self.animate_drop, 30)

    def refresh_lobby(self):
        available_games = tuple(sorted(
            game_id for game_id, room in service.rooms.items()
            if (
                game_id != self.player.game_id
                and room.game.state == GameState.WAITING
                and not room.game.is_full()
            )
        ))
        if available_games != self._lobby_game_ids:
            self._lobby_game_ids = available_games
            self.lobby_games.objects = [
                pn.widgets.Button(name=game_id, button_type="light", sizing_mode="stretch_width")
                for game_id in available_games
            ]
            for game_id, button in zip(available_games, self.lobby_games.objects):
                button.on_click(
                    lambda event, game_id=game_id: self.perform(service.join, self.player, game_id)
                )
            if not available_games:
                self.lobby_games.objects = [pn.pane.Markdown("_No open games right now._")]

    def refresh(self):
        self.refresh_lobby()
        room = service.rooms.get(self.player.game_id)
        if room is None:
            self.animation = None
            self._displayed_board = None
            self.status.object = self.player.message
            self.game_id.object = ""
            self.players.object = "Red: Waiting | Black: Waiting"
            self.tokens.object = "Red tokens: 32 | Black tokens: 32"
            self.status.styles = {
                **self.status.styles,
                "background": "#202237",
                "color": "#f0f1f8",
            }
            self.board.object = board_figure([[] for _ in range(16)], hover_index=self.hovered_stick)
            self.reset_button.visible = False
            for button in self.stick_buttons:
                button.disabled = True
            return

        game = room.game
        current_board = [stick[:] for stick in game.board]
        if self._displayed_board is not None:
            change = self.find_single_drop(self._displayed_board, current_board)
            if change:
                index, color, level = change
                self.animation = {
                    "board": self._displayed_board,
                    "index": index,
                    "color": color,
                    "level": level,
                    "started": time.monotonic(),
                }
            elif self._displayed_board != current_board:
                self.animation = None
        self._displayed_board = current_board
        is_my_turn = game.state == GameState.PLAYING and game.get_current_player() == self.player.color
        self.game_id.object = f"**Game ID:** `{game.game_id}`"
        self.players.object = (
            f"Red: {'You' if self.player.color == 'red' else 'Opponent'} | "
            f"Black: {'You' if self.player.color == 'black' else 'Opponent'}"
        )
        self.tokens.object = (
            f"Red tokens: {game.get_tokens_remaining('red')} | "
            f"Black tokens: {game.get_tokens_remaining('black')}"
        )
        if game.state == GameState.WAITING:
            self.status.object = "Waiting for opponent. Share the game ID."
            status_color = "#a66b19"
        elif game.state == GameState.FINISHED:
            self.status.object = (
                "It's a draw!" if room.winner == "draw"
                else "You won!" if room.winner == self.player.color
                else "You lost!"
            )
            status_color = "#202237"
        else:
            current_color = game.get_current_player().upper()
            self.status.object = (
                f"## YOUR TURN — {current_color}" if is_my_turn
                else f"**OPPONENT'S TURN — {current_color}**"
            )
            status_color = "#176b4a" if is_my_turn else "#5b472a"
        self.status.styles = {
            **self.status.styles,
            "background": status_color,
            "color": "#ffffff",
        }
        board_state = game.board
        dropping = None
        if self.animation:
            progress = min((time.monotonic() - self.animation["started"]) / 0.45, 1)
            board_state = self.animation["board"]
            target_z = self.animation["level"] + 0.45
            dropping = {
                "index": self.animation["index"],
                "color": self.animation["color"],
                "z": 4.8 + (target_z - 4.8) * progress,
            }
        self.board.object = board_figure(
            board_state, is_my_turn=is_my_turn,
            hover_index=self.hovered_stick, dropping=dropping,
        )
        self.reset_button.visible = game.state == GameState.FINISHED
        for index, button in enumerate(self.stick_buttons):
            button.disabled = not game.is_valid_move(index, self.player.color)

    @staticmethod
    def find_single_drop(previous_board, current_board):
        added = []
        for index, (previous_stick, current_stick) in enumerate(zip(previous_board, current_board)):
            if len(current_stick) == len(previous_stick) + 1 and current_stick[:-1] == previous_stick:
                added.append((index, current_stick[-1], len(previous_stick)))
            elif current_stick != previous_stick:
                return None
        return added[0] if len(added) == 1 else None


def create_app():
    return GameView().layout


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    origins = [f"localhost:{port}", f"127.0.0.1:{port}"]
    external_host = os.environ.get("RENDER_EXTERNAL_HOSTNAME")
    if external_host:
        origins.append(external_host)
    pn.serve(
        {"/": create_app}, address="0.0.0.0", port=port,
        websocket_origin=origins, show=False, title="4enraya3D",
    )
