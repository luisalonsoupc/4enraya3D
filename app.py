import os
from math import cos, pi, sin
from uuid import uuid4

import panel as pn
import plotly.graph_objects as go

from game_logic import GameState
from game_service import GameService, Player


pn.extension("plotly")
service = GameService()


def board_figure(board):
    figure = go.Figure()
    for index in range(16):
        x, y = index % 4, index // 4
        figure.add_trace(go.Scatter3d(
            x=[x] * 17, y=[y] * 17, z=[step / 4 for step in range(17)], mode="lines+markers",
            line={"color": "#ad9472", "width": 9},
            marker={"size": 5, "color": "#ad9472"},
            hovertext=f"Stick {index + 1}", hoverinfo="text",
            showlegend=False,
        ))

    for color, marker_color in (("red", "#ff4444"), ("black", "#252525")):
        x_points, y_points, z_points = [], [], []
        for index, stick in enumerate(board):
            for level, token in enumerate(stick):
                if token != color:
                    continue
                for step in range(25):
                    angle = 2 * pi * step / 24
                    x_points.append(index % 4 + 0.24 * cos(angle))
                    y_points.append(index // 4 + 0.24 * sin(angle))
                    z_points.append(level + 0.45)
                x_points.append(None)
                y_points.append(None)
                z_points.append(None)
        if x_points:
            figure.add_trace(go.Scatter3d(
                x=x_points, y=y_points, z=z_points, mode="lines",
                line={"width": 10, "color": marker_color},
                hoverinfo="skip", showlegend=False,
            ))

    figure.update_layout(
        paper_bgcolor="#10111d",
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        uirevision="board",
        scene={
            "bgcolor": "#10111d",
            "xaxis": {"range": [-0.7, 3.7], "visible": False},
            "yaxis": {"range": [-0.7, 3.7], "visible": False},
            "zaxis": {"range": [0, 4.5], "visible": False},
            "aspectmode": "cube",
        },
    )
    return figure


class GameView:
    def __init__(self):
        self.document = pn.state.curdoc
        self.player = Player(str(uuid4()), self.schedule_refresh)
        self.status = pn.pane.Markdown("Create or join a game.")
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
        self.create_button = pn.widgets.Button(name="Create Game", button_type="primary")
        self.join_id = pn.widgets.TextInput(name="Game ID")
        self.join_button = pn.widgets.Button(name="Join Game", button_type="primary")
        self.reset_button = pn.widgets.Button(name="Play Again", button_type="primary", visible=False)
        self.create_button.on_click(lambda event: self.perform(service.create, self.player))
        self.join_button.on_click(lambda event: self.perform(service.join, self.player, self.join_id.value))
        self.reset_button.on_click(lambda event: self.perform(service.reset, self.player))
        self.stick_buttons = []
        for index in range(16):
            button = pn.widgets.Button(name=str(index + 1), disabled=True, width=55)
            button.on_click(lambda event, index=index: self.perform(service.move, self.player, index))
            self.stick_buttons.append(button)
        grid = pn.Column(*[
            pn.Row(*self.stick_buttons[row * 4:(row + 1) * 4])
            for row in range(4)
        ])
        controls = pn.Column(
            "## Game Status", self.status, self.game_id, self.players, self.tokens,
            self.create_button, self.join_id, self.join_button, self.reset_button,
            "### Select a stick", grid,
            "Drag the board to rotate. Scroll to zoom. Click a stick or use its number.",
            width=300, styles={"flex": "0 1 300px"},
        )
        self.layout = pn.Column(
            "# 4enraya3D",
            pn.FlexBox(self.board, controls, flex_wrap="wrap", sizing_mode="stretch_width"),
            sizing_mode="stretch_width",
        )
        pn.state.on_session_destroyed(lambda session: service.leave(self.player))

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
                self.perform(service.move, self.player, index)
        self.board.click_data = None

    def refresh(self):
        room = service.rooms.get(self.player.game_id)
        if room is None:
            self.status.object = self.player.message
            self.game_id.object = ""
            self.players.object = "Red: Waiting | Black: Waiting"
            self.tokens.object = "Red tokens: 32 | Black tokens: 32"
            self.board.object = board_figure([[] for _ in range(16)])
            self.reset_button.visible = False
            for button in self.stick_buttons:
                button.disabled = True
            return

        game = room.game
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
        elif game.state == GameState.FINISHED:
            self.status.object = (
                "It's a draw!" if room.winner == "draw"
                else "You won!" if room.winner == self.player.color
                else "You lost!"
            )
        else:
            self.status.object = "Your turn!" if game.get_current_player() == self.player.color else "Opponent's turn."
        self.board.object = board_figure(game.board)
        self.reset_button.visible = game.state == GameState.FINISHED
        for index, button in enumerate(self.stick_buttons):
            button.disabled = not game.is_valid_move(index, self.player.color)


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
