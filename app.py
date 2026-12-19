import os
import time
from math import cos, pi, sin
from urllib.parse import quote
from uuid import uuid4

import panel as pn
import plotly.graph_objects as go

from game_logic import GameState
from game_service import GameService, Player


pn.extension("plotly")
pn.config.raw_css.append(
    ".js-plotly-plot .plotly, .js-plotly-plot .plotly * "
    "{ cursor: var(--drop-ring-cursor, crosshair) !important; }"
)
service = GameService()


def ring_cursor(color):
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32">'
        f'<circle cx="16" cy="16" r="9" fill="none" stroke="{color}" stroke-width="5"/>'
        f'<circle cx="16" cy="16" r="2" fill="{color}"/></svg>'
    )
    return f'url("data:image/svg+xml,{quote(svg, safe="")}") 16 16, crosshair'


def board_figure(board, is_my_turn=True, hover_index=None, dropping=None):
    figure = go.Figure()
    dimmed = not is_my_turn
    stick_color = "#705c47" if dimmed else "#a97648"
    lighting = {"ambient": 0.48, "diffuse": 0.68, "specular": 0.06, "roughness": 0.94}
    lightposition = {"x": -100, "y": -180, "z": 500}

    def cylinder_mesh(center_x, center_y, radius, bottom, top, sides=24):
        x_points, y_points, z_points = [], [], []
        i_faces, j_faces, k_faces = [], [], []
        for z in (bottom, top):
            for step in range(sides):
                angle = 2 * pi * step / sides
                x_points.append(center_x + radius * cos(angle))
                y_points.append(center_y + radius * sin(angle))
                z_points.append(z)
        bottom_center, top_center = len(x_points), len(x_points) + 1
        x_points.extend((center_x, center_x))
        y_points.extend((center_y, center_y))
        z_points.extend((bottom, top))
        for step in range(sides):
            current, following = step, (step + 1) % sides
            upper_current, upper_following = current + sides, following + sides
            i_faces.extend((current, current, upper_current, bottom_center, top_center))
            j_faces.extend((following, upper_current, upper_following, following, upper_current))
            k_faces.extend((upper_current, upper_following, following, current, upper_following))
        return x_points, y_points, z_points, i_faces, j_faces, k_faces

    def torus_mesh(center_x, center_y, center_z):
        x_points, y_points, z_points = [], [], []
        i_faces, j_faces, k_faces = [], [], []
        around_steps, tube_steps = 24, 10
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
                first = around * tube_steps + tube
                second = ((around + 1) % around_steps) * tube_steps + tube
                third = ((around + 1) % around_steps) * tube_steps + (tube + 1) % tube_steps
                fourth = around * tube_steps + (tube + 1) % tube_steps
                i_faces.extend((first, first))
                j_faces.extend((second, third))
                k_faces.extend((third, fourth))
        return x_points, y_points, z_points, i_faces, j_faces, k_faces

    for index in range(16):
        x, y = index % 4, index // 4
        highlighted = index == hover_index
        mesh = cylinder_mesh(x, y, 0.13 if highlighted else 0.105, 0, 4)
        figure.add_trace(go.Mesh3d(
            x=mesh[0], y=mesh[1], z=mesh[2], i=mesh[3], j=mesh[4], k=mesh[5],
            color="#e8c27d" if highlighted else stick_color,
            lighting=lighting, lightposition=lightposition, flatshading=False,
            name=f"Stick {index + 1}", hovertext=f"Stick {index + 1}", hoverinfo="text",
            showlegend=False,
        ))

    board_top = -0.04
    board_bottom = -0.22
    board_color = "#44392e" if dimmed else "#765438"
    figure.add_trace(go.Mesh3d(
        x=[-0.65, 3.65, 3.65, -0.65],
        y=[-1.75, -1.75, 3.65, 3.65],
        z=[board_top] * 4,
        i=[0, 0], j=[1, 2], k=[2, 3],
        color=board_color,
        lighting=lighting, lightposition=lightposition,
        name="Board", hoverinfo="skip", showlegend=False,
    ))
    figure.add_trace(go.Mesh3d(
        x=[-0.65, 3.65, 3.65, -0.65, -0.65, 3.65, 3.65, -0.65],
        y=[-1.75, -1.75, 3.65, 3.65, -1.75, -1.75, 3.65, 3.65],
        z=[board_bottom] * 4 + [board_top] * 4,
        i=[0, 0, 0, 0, 1, 1, 2, 2, 3, 3],
        j=[2, 3, 1, 5, 2, 6, 3, 7, 0, 4],
        k=[1, 2, 5, 4, 6, 5, 7, 6, 4, 7],
        color="#30251b" if dimmed else "#51361f",
        lighting=lighting, lightposition=lightposition,
        name="Board edge", hoverinfo="skip", showlegend=False,
    ))

    shadow_x, shadow_y, shadow_z = [], [], []
    shadow_i, shadow_j, shadow_k = [], [], []
    for index in range(16):
        center_x, center_y = index % 4 + 0.07, index // 4 + 0.1
        start = len(shadow_x)
        shadow_x.append(center_x)
        shadow_y.append(center_y)
        shadow_z.append(board_top + 0.002)
        for step in range(16):
            angle = 2 * pi * step / 16
            shadow_x.append(center_x + 0.2 * cos(angle))
            shadow_y.append(center_y + 0.14 * sin(angle))
            shadow_z.append(board_top + 0.002)
        for step in range(16):
            shadow_i.append(start)
            shadow_j.append(start + 1 + step)
            shadow_k.append(start + 1 + (step + 1) % 16)
    figure.add_trace(go.Mesh3d(
        x=shadow_x, y=shadow_y, z=shadow_z,
        i=shadow_i, j=shadow_j, k=shadow_k,
        color="#100b08", opacity=0.34 if dimmed else 0.26,
        name="Soft stick shadows", hoverinfo="skip", showlegend=False,
    ))

    ring_colors = {"red": "#ff4444", "black": "#3c424b"}
    for color, marker_color in ring_colors.items():
        x_points, y_points, z_points = [], [], []
        i_faces, j_faces, k_faces = [], [], []

        for index, stick in enumerate(board):
            for level, token in enumerate(stick):
                if token != color:
                    continue
                mesh = torus_mesh(index % 4, index // 4, level + 0.45)
                offset = len(x_points)
                x_points.extend(mesh[0])
                y_points.extend(mesh[1])
                z_points.extend(mesh[2])
                i_faces.extend(offset + face for face in mesh[3])
                j_faces.extend(offset + face for face in mesh[4])
                k_faces.extend(offset + face for face in mesh[5])
        if x_points:
            figure.add_trace(go.Mesh3d(
                x=x_points, y=y_points, z=z_points,
                i=i_faces, j=j_faces, k=k_faces,
                color=marker_color,
                opacity=0.58 if dimmed else 1,
                lighting=lighting, lightposition=lightposition, flatshading=False,
                hoverinfo="skip", showlegend=False,
            ))

    if dropping:
        mesh = torus_mesh(dropping["index"] % 4, dropping["index"] // 4, dropping["z"])
        figure.add_trace(go.Mesh3d(
            x=mesh[0], y=mesh[1], z=mesh[2],
            i=mesh[3], j=mesh[4], k=mesh[5],
            color=ring_colors[dropping["color"]],
            opacity=0.58 if dimmed else 1,
            lighting=lighting, lightposition=lightposition, flatshading=False,
            name="Dropping ring", hoverinfo="skip", showlegend=False,
        ))

    background = "#0b0c14" if dimmed else "#10111d"
    figure.update_layout(
        paper_bgcolor=background,
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        uirevision="board",
        scene={
            "bgcolor": background,
            "xaxis": {"range": [-0.8, 3.8], "visible": False},
            "yaxis": {"range": [-1.9, 3.8], "visible": False},
            "zaxis": {"range": [-0.25, 5.2], "visible": False},
            "aspectmode": "cube",
            "dragmode": "orbit",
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
            sizing_mode="stretch_width", min_width=300, height=600,
            styles={
                "flex": "1 1 500px",
                "--drop-ring-cursor": ring_cursor("#ff4444"),
            },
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
        self._animation_callback = None
        self._displayed_board = None
        self.create_button.on_click(lambda event: self.perform(service.create, self.player))
        self.join_button.on_click(lambda event: self.perform(service.join, self.player, self.join_id.value))
        self.reset_button.on_click(lambda event: self.perform(service.reset, self.player))
        controls = pn.Column(
            "## Game Status", self.status, self.game_id, self.players, self.tokens,
            self.create_button, self.join_id, self.join_button, self.reset_button,
            "### Open games", "Click a game code to join.", self.lobby_games,
            "Drag anywhere on the board view to rotate. Hover a stick to highlight it, then click to drop the ring shown by your cursor.",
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
        if index == self.hovered_stick:
            return
        base_color = self._stick_color(room)
        if self.hovered_stick is not None:
            self.board.object.data[self.hovered_stick].color = base_color
        self.hovered_stick = index
        if index is not None:
            self.board.object.data[index].color = "#e8c27d"

    @staticmethod
    def _stick_color(room):
        if room and room.game.state == GameState.PLAYING:
            return "#a97648"
        return "#705c47"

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
        self.refresh()

    def animate_drop(self):
        self._animation_callback = None
        if self.animation is None:
            return
        progress = min((time.monotonic() - self.animation["started"]) / 0.7, 1)
        eased_progress = progress * progress * (3 - 2 * progress)
        center_z = self.animation["start_z"] + (
            self.animation["target_z"] - self.animation["start_z"]
        ) * eased_progress
        trace = self.board.object.data[self.animation["trace_index"]]
        trace.z = [center_z + offset for offset in self.animation["z_offsets"]]
        if progress >= 1:
            self.animation = None
            self.refresh()
            return
        self._animation_callback = self.document.add_timeout_callback(self.animate_drop, 16)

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
            self.hovered_stick = None
            self.board.styles = {
                **self.board.styles,
                "--drop-ring-cursor": ring_cursor("#ff4444"),
            }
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
        if not is_my_turn:
            self.hovered_stick = None
        cursor_color = "#ff4444" if game.get_current_player() == "red" else "#3c424b"
        self.board.styles = {
            **self.board.styles,
            "--drop-ring-cursor": ring_cursor(cursor_color),
        }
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
            progress = min((time.monotonic() - self.animation["started"]) / 0.7, 1)
            eased_progress = progress * progress * (3 - 2 * progress)
            board_state = self.animation["board"]
            target_z = self.animation["level"] + 0.45
            dropping = {
                "index": self.animation["index"],
                "color": self.animation["color"],
                "z": 4.8 + (target_z - 4.8) * eased_progress,
            }
        self.board.object = board_figure(
            board_state, is_my_turn=is_my_turn,
            hover_index=self.hovered_stick, dropping=dropping,
        )
        if self.animation and dropping:
            drop_trace_index = len(self.board.object.data) - 1
            drop_trace = self.board.object.data[drop_trace_index]
            self.animation["trace_index"] = drop_trace_index
            self.animation["start_z"] = 4.8
            self.animation["target_z"] = target_z
            self.animation["z_offsets"] = tuple(z - dropping["z"] for z in drop_trace.z)
            if self._animation_callback is None:
                self._animation_callback = self.document.add_timeout_callback(self.animate_drop, 16)
        self.reset_button.visible = game.state == GameState.FINISHED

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
