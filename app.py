import json
import os
from math import cos, pi, sin
from time import monotonic
from urllib.parse import quote
from uuid import uuid4

import panel as pn
import plotly.graph_objects as go
from bokeh.models import CustomJS

from game_logic import GameState
from game_service import GameService, Player


pn.extension("plotly")
pn.config.raw_css.append(
    ".js-plotly-plot .plotly, .js-plotly-plot .plotly * "
    "{ cursor: var(--drop-ring-cursor, crosshair) !important; }"
)
service = GameService()
STICK_SPACING = 1.5
RING_COLORS = {"red": "#ff4444", "black": "#2787ff"}
STICK_HIGHLIGHT_COLOR = "#39ff88"
BUTTON_STYLE = "button.bk-btn {font-size: 17px; font-weight: 700; border-radius: 10px;}"
TOKEN_STYLE = """
.token-grid {
    display: grid;
    grid-template-columns: repeat(var(--token-columns, 4), minmax(0, 1fr));
    gap: 4px;
}
"""
CONTROLS_STYLE = """
:host {
    --controls-basis: 164px;
    --token-columns: 4;
    --card-padding: 12px 8px;
    --card-font-size: 13px;
    --card-letter-spacing: .02em;
}
@container (max-width: 743px) {
    :host { --token-columns: 6; }
}
@container (max-width: 646px) {
    :host { --token-columns: 8; }
}
@container (max-width: 564px) {
    :host { --controls-basis: 100%; --token-columns: 16; }
}
@media (orientation: portrait) {
    :host {
        --controls-basis: 100%;
        --token-columns: 16;
        --card-padding: 14px 18px;
        --card-font-size: 16px;
        --card-letter-spacing: .04em;
    }
}
"""
WINNING_RING_LIGHTING = {
    "ambient": 0.65,
    "diffuse": 0.8,
    "specular": 0.9,
    "roughness": 0.25,
    "fresnel": 0.5,
}
WINNING_GLOW_MIN = 0.3
WINNING_GLOW_MAX = 0.88
ANIMATION_TIMEOUT_MS = 8000
STICK_LIGHTING = {
    "ambient": 0.48,
    "diffuse": 0.68,
    "specular": 0.06,
    "roughness": 0.94,
    "fresnel": 0,
}
STICK_HIGHLIGHT_LIGHTING = {
    **STICK_LIGHTING,
    "ambient": 1,
    "specular": 0.8,
    "roughness": 0.35,
    "fresnel": 1,
}


def ring_cursor(color):
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32">'
        f'<circle cx="16" cy="16" r="9" fill="none" stroke="{color}" stroke-width="5"/>'
        f'<circle cx="16" cy="16" r="2" fill="{color}"/></svg>'
    )
    return f'url("data:image/svg+xml,{quote(svg, safe="")}") 16 16, crosshair'


def color_card(text, color):
    return (
        f'<div aria-label="{text}" style="background:{RING_COLORS[color]};'
        'color:#10111d;border-radius:12px;padding:var(--card-padding, 14px 18px);'
        'font-size:var(--card-font-size, 16px);font-weight:800;'
        'letter-spacing:var(--card-letter-spacing, .04em)">'
        f'{text}</div>'
    )


def remaining_tokens(game):
    groups = []
    for color, name in (("red", "RED"), ("black", "BLUE")):
        count = game.get_tokens_remaining(color)
        tokens = "".join(
            f'<span aria-hidden="true" style="height:20px;border-radius:4px;'
            f'background:{RING_COLORS[color]};box-shadow:inset 0 2px 0 #fff4,inset 0 -3px 0 #0003"></span>'
            for _ in range(count)
        )
        groups.append(
            f'<div aria-label="{name}: {count} tokens remaining" style="margin-bottom:16px">'
            f'<div style="font-size:12px;letter-spacing:.1em;font-weight:800;'
            f'color:#625747;margin-bottom:8px">{name}</div>'
            f'<div class="token-grid">{tokens}</div></div>'
        )
    return "".join(groups)


def shade_color(rgb, shade):
    return "#{:02x}{:02x}{:02x}".format(
        *(min(255, max(0, round(channel * shade))) for channel in rgb)
    )


def stick_position(index):
    return (index % 4 * STICK_SPACING, index // 4 * STICK_SPACING)


def torus_mesh(center_x, center_y, center_z, tube_radius=0.10):
    x_points, y_points, z_points = [], [], []
    i_faces, j_faces, k_faces = [], [], []
    around_steps, tube_steps = 24, 10
    for around in range(around_steps):
        angle = 2 * pi * around / around_steps
        for tube in range(tube_steps):
            tube_angle = 2 * pi * tube / tube_steps
            radius = 0.31 + tube_radius * cos(tube_angle)
            x_points.append(center_x + radius * cos(angle))
            y_points.append(center_y + radius * sin(angle))
            z_points.append(center_z + tube_radius * sin(tube_angle))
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


RING_TEMPLATE = dict(zip(("x", "y", "z", "i", "j", "k"), torus_mesh(0, 0, 0)))


def dimmed_board_style():
    """Colors the browser applies to dim the board as soon as a ring is placed."""
    figure = board_figure([[] for _ in range(16)], is_my_turn=False)
    traces = [
        {
            key: value
            for key, value in trace.to_plotly_json().items()
            if key in ("color", "vertexcolor", "opacity")
        }
        for trace in figure.data
    ]
    return traces, figure.layout.paper_bgcolor


def board_figure(board, is_my_turn=True, hover_index=None, dropping=None, winning_positions=None):
    figure = go.Figure()
    dimmed = not is_my_turn
    stick_color = "#705c47" if dimmed else "#a97648"
    lighting = STICK_LIGHTING
    lightposition = {"x": -100, "y": -180, "z": 500}

    def stick_mesh(center_x, center_y, index, highlighted, sides=24):
        x_points, y_points, z_points = [], [], []
        i_faces, j_faces, k_faces = [], [], []
        vertex_colors = []
        radius = 0.19 if highlighted else 0.16
        cap_radius = 0.235 if highlighted else 0.21
        profile = [(4 * step / 12, radius, False) for step in range(13)]
        profile += [(4.02, cap_radius, True), (4.13, cap_radius, True), (4.17, cap_radius * 0.9, True)]
        base_rgb = tuple(int(stick_color[offset:offset + 2], 16) for offset in (1, 3, 5))

        def wood_color(angle, z, cap=False):
            if highlighted:
                return STICK_HIGHLIGHT_COLOR
            grain = 0.94 + 0.1 * sin(5 * angle + 0.55 * sin(1.6 * z + index))
            grain += 0.04 * sin(11 * angle + 0.8 * z + index)
            if cap:
                grain *= 1.06
            return shade_color(base_rgb, grain)

        for z, ring_radius, cap in profile:
            for step in range(sides):
                angle = 2 * pi * step / sides
                x_points.append(center_x + ring_radius * cos(angle))
                y_points.append(center_y + ring_radius * sin(angle))
                z_points.append(z)
                vertex_colors.append(wood_color(angle, z, cap))
        for ring in range(len(profile) - 1):
            for step in range(sides):
                current = ring * sides + step
                following = ring * sides + (step + 1) % sides
                upper_current, upper_following = current + sides, following + sides
                i_faces.extend((current, following))
                j_faces.extend((following, upper_following))
                k_faces.extend((upper_current, upper_current))
        bottom_center, top_center = len(x_points), len(x_points) + 1
        x_points.extend((center_x, center_x))
        y_points.extend((center_y, center_y))
        z_points.extend((0, profile[-1][0]))
        vertex_colors.extend((wood_color(0, 0), wood_color(0, profile[-1][0], True)))
        for step in range(sides):
            current, following = step, (step + 1) % sides
            upper_current = (len(profile) - 1) * sides + current
            upper_following = (len(profile) - 1) * sides + following
            i_faces.extend((bottom_center, top_center))
            j_faces.extend((following, upper_current))
            k_faces.extend((current, upper_following))
        return x_points, y_points, z_points, i_faces, j_faces, k_faces, vertex_colors

    for index in range(16):
        x, y = stick_position(index)
        highlighted = index == hover_index
        mesh = stick_mesh(x, y, index, highlighted)
        figure.add_trace(go.Mesh3d(
            x=mesh[0], y=mesh[1], z=mesh[2], i=mesh[3], j=mesh[4], k=mesh[5],
            customdata=[index] * len(mesh[0]),
            color=STICK_HIGHLIGHT_COLOR if highlighted else stick_color,
            vertexcolor=mesh[6],
            lighting=STICK_HIGHLIGHT_LIGHTING if highlighted else lighting,
            lightposition=lightposition, flatshading=False,
            name=f"Stick {index + 1}", hoverinfo="none",
            showlegend=False,
        ))

    board_top = -0.04
    board_bottom = -0.22
    board_min, board_max = -0.65, 3 * STICK_SPACING + 0.65
    board_color = "#b69a76" if dimmed else "#d9b78c"
    board_rgb = tuple(int(board_color[offset:offset + 2], 16) for offset in (1, 3, 5))
    board_x, board_y, board_z, board_colors = [], [], [], []
    board_i, board_j, board_k = [], [], []
    x_steps, y_steps = 16, 64
    for row in range(y_steps + 1):
        y = board_min + (board_max - board_min) * row / y_steps
        for column in range(x_steps + 1):
            x = board_min + (board_max - board_min) * column / x_steps
            grain = 0.95 + 0.065 * sin(6.7 * y + 0.42 * sin(1.1 * x))
            grain += 0.035 * sin(14 * y + 0.65 * sin(1.9 * x))
            board_x.append(x)
            board_y.append(y)
            board_z.append(board_top)
            board_colors.append(shade_color(board_rgb, grain))
            if row < y_steps and column < x_steps:
                first = row * (x_steps + 1) + column
                board_i.extend((first, first))
                board_j.extend((first + 1, first + x_steps + 2))
                board_k.extend((first + x_steps + 2, first + x_steps + 1))
    figure.add_trace(go.Mesh3d(
        x=board_x, y=board_y, z=board_z, i=board_i, j=board_j, k=board_k,
        color=board_color, vertexcolor=board_colors,
        lighting=lighting, lightposition=lightposition,
        name="Board", hoverinfo="skip", showlegend=False,
    ))
    figure.add_trace(go.Mesh3d(
        x=[board_min, board_max, board_max, board_min] * 2,
        y=[board_min, board_min, board_max, board_max] * 2,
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
        x, y = stick_position(index)
        center_x, center_y = x + 0.07, y + 0.1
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

    winning_positions = winning_positions or set()
    for color, marker_color in RING_COLORS.items():
        x_points, y_points, z_points, customdata = [], [], [], []
        i_faces, j_faces, k_faces = [], [], []

        for index, stick in enumerate(board):
            for level, token in enumerate(stick):
                if token != color or (index % 4, index // 4, level) in winning_positions:
                    continue
                mesh = torus_mesh(*stick_position(index), level + 0.45)
                offset = len(x_points)
                x_points.extend(mesh[0])
                y_points.extend(mesh[1])
                z_points.extend(mesh[2])
                customdata.extend([index] * len(mesh[0]))
                i_faces.extend(offset + face for face in mesh[3])
                j_faces.extend(offset + face for face in mesh[4])
                k_faces.extend(offset + face for face in mesh[5])
        if x_points:
            figure.add_trace(go.Mesh3d(
                x=x_points, y=y_points, z=z_points,
                i=i_faces, j=j_faces, k=k_faces,
                customdata=customdata,
                color=marker_color,
                opacity=1,
                lighting=lighting, lightposition=lightposition, flatshading=False,
                hoverinfo="none", showlegend=False,
            ))

    winning_rings = [
        (index, level, token)
        for index, stick in enumerate(board)
        for level, token in enumerate(stick)
        if (index % 4, index // 4, level) in winning_positions
    ]
    for index, level, color in winning_rings:
        mesh = torus_mesh(*stick_position(index), level + 0.45)
        figure.add_trace(go.Mesh3d(
            x=mesh[0], y=mesh[1], z=mesh[2],
            i=mesh[3], j=mesh[4], k=mesh[5],
            color=RING_COLORS[color], opacity=1,
            lighting=WINNING_RING_LIGHTING, lightposition=lightposition,
            flatshading=False, name="Winning ring", meta=color,
            hoverinfo="skip", showlegend=False,
        ))

    if dropping:
        mesh = torus_mesh(*stick_position(dropping["index"]), dropping["z"])
        figure.add_trace(go.Mesh3d(
            x=mesh[0], y=mesh[1], z=mesh[2],
            i=mesh[3], j=mesh[4], k=mesh[5],
            customdata=[dropping["index"]] * len(mesh[0]),
            color=RING_COLORS[dropping["color"]],
            opacity=1,
            lighting=lighting, lightposition=lightposition, flatshading=False,
            name="Dropping ring", meta=dropping.get("id"), hoverinfo="none", showlegend=False,
        ))

    background = "#0b0c14" if dimmed else "#10111d"
    figure.update_layout(
        paper_bgcolor=background,
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        hovermode="closest",
        uirevision="board-camera",
        scene={
            "bgcolor": background,
            "xaxis": {"range": [board_min - 0.8, board_max + 0.8], "visible": False},
            "yaxis": {"range": [board_min - 0.8, board_max + 0.8], "visible": False},
            "zaxis": {"range": [-0.25, 5.2], "visible": False},
            "aspectmode": "manual",
            "aspectratio": {"x": 1.3, "y": 1.3, "z": 1},
            "dragmode": "orbit",
            "uirevision": "board-camera",
            "camera": {
                "eye": {"x": 1.55, "y": 1.55, "z": 1.45},
                "up": {"x": 0, "y": 0, "z": 1},
                "center": {"x": 0, "y": 0, "z": -0.23},
            },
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
        self.identity = pn.pane.HTML("", sizing_mode="stretch_width")
        self.turn = pn.pane.HTML("", sizing_mode="stretch_width")
        self.game_id = pn.pane.Markdown("", styles={"order": "1"})
        self.tokens = pn.pane.HTML("", sizing_mode="stretch_width", stylesheets=[TOKEN_STYLE])
        self.lobby_notice = pn.pane.Markdown("", visible=False)
        self.board = pn.pane.Plotly(
            board_figure([[] for _ in range(16)]),
            config={"displayModeBar": False, "scrollZoom": True},
            # Browser restyles must not be echoed back as new animation frames.
            link_figure=False,
            max_width=600, aspect_ratio=1, sizing_mode="scale_width", margin=0,
            styles={
                "aspect-ratio": "1 / 1", "height": "auto",
                "min-height": "0", "overflow": "hidden",
                "--drop-ring-cursor": ring_cursor(RING_COLORS["red"]),
            },
        )
        self._gesture_state = pn.widgets.TextInput(value="", visible=False)
        # Panel only keeps the latest value of a widget, so messages that must not
        # be overwritten by gesture updates use their own channels.
        self._move_request = pn.widgets.TextInput(value="", visible=False)
        self._drop_result = pn.widgets.TextInput(value="", visible=False)
        self._selectable_sticks = pn.widgets.TextInput(value="", visible=False)
        self._board_info = pn.widgets.TextInput(value="", visible=False)
        self._camera = None
        self._board_pressed = False
        self._board_render_pending = False
        for channel in (self._gesture_state, self._move_request, self._drop_result):
            channel.param.watch(self.on_board_gesture_state, "value")
        self.board.param.watch(self.on_board_relayout, "relayout_data")
        self.create_button = pn.widgets.Button(
            name="Create Game", button_type="primary", height=64, sizing_mode="stretch_width",
            stylesheets=[BUTTON_STYLE],
        )
        self.reset_button = pn.widgets.Button(
            name="Revancha", button_type="primary", visible=False, sizing_mode="stretch_width",
            stylesheets=[BUTTON_STYLE],
        )
        self.leave_button = pn.widgets.Button(
            name="Salir", button_type="light", sizing_mode="stretch_width",
            stylesheets=[BUTTON_STYLE],
        )
        self.lobby_games = pn.Column(sizing_mode="stretch_width")
        self._lobby_game_ids = None
        self.animation = None
        self._animation_pending = False
        self._animation_id = 0
        self._displayed_board = None
        self._preview_move = None
        self.create_button.on_click(lambda event: self.perform(service.create, self.player))
        self.reset_button.on_click(lambda event: self.perform(service.reset, self.player))
        self.leave_button.on_click(lambda event: self.leave_game())
        self.instructions = pn.pane.HTML(
            '<div style="color:#5d554b;font-size:13px;line-height:1.5;padding:12px 2px">'
            '<strong>Rotate</strong> · Drag the board<br>'
            '<strong>Play</strong> · Click a stick, or tap twice on a touchscreen</div>',
            sizing_mode="stretch_width",
        )
        self.board_area = pn.Column(
            self.board, self.instructions, max_width=600, sizing_mode="stretch_width",
            margin=0, styles={"flex": "1 1 400px", "min-width": "0"}, visible=False,
        )
        self.controls = pn.Column(
            self.identity, self.turn, self.status, self.game_id, self.tokens, self.reset_button,
            self.leave_button,
            sizing_mode="stretch_width", stylesheets=[CONTROLS_STYLE],
            styles={
                "flex": "0 1 var(--controls-basis)", "padding": "8px",
                "min-width": "0", "max-width": "600px",
            },
        )
        lobby_card = pn.Column(
            self.create_button,
            pn.pane.HTML(
                '<div style="text-align:center;color:#766a5a;font-size:.78em;'
                'font-weight:800;letter-spacing:.12em;padding:12px 0 4px">JOIN A GAME</div>'
            ),
            self.lobby_games, self.lobby_notice,
            max_width=460, sizing_mode="stretch_width",
            styles={
                "padding": "28px", "background": "#f8f3e9", "border-radius": "18px",
                "border": "1px solid #e8ddcb", "flex": "0 1 460px", "min-width": "0",
            },
        )
        self.lobby_screen = pn.FlexBox(
            lobby_card, justify_content="center", sizing_mode="stretch_width",
        )
        self.game_screen = pn.FlexBox(
            self.board_area, self.controls, flex_wrap="wrap", sizing_mode="stretch_width", visible=False,
            styles={"container-type": "inline-size"},
        )
        self.layout = pn.Column(
            "# 4enraya3D",
            self.lobby_screen,
            self.game_screen,
            self._gesture_state,
            self._move_request,
            self._drop_result,
            self._selectable_sticks,
            self._board_info,
            sizing_mode="stretch_width",
        )
        def install_gesture_tracking():
            dim_traces, dim_background = dimmed_board_style()
            for root_id, (layout_model, _) in self.layout._models.items():
                board_model = self.board._models[root_id][0]
                gesture_model = self._gesture_state._models[root_id][0]
                selectable_model = self._selectable_sticks._models[root_id][0]
                board_info_model = self._board_info._models[root_id][0]
                move_model = self._move_request._models[root_id][0]
                result_model = self._drop_result._models[root_id][0]
                selectable_model.js_on_change(
                    "value",
                    CustomJS(
                        args={"state": gesture_model},
                        code="if (state._refreshHover) state._refreshHover();",
                    ),
                )
                board_model.js_on_change(
                    "layout",
                    CustomJS(
                        args={"state": gesture_model},
                        code="if (state._preserveCamera) state._preserveCamera();",
                    ),
                )
                gesture_model.js_on_change(
                    "value",
                    CustomJS(
                        args={
                            "layout": layout_model,
                            "model": board_model,
                            "state": gesture_model,
                            "selectable": selectable_model,
                            "boardInfo": board_info_model,
                            "moveRequest": move_model,
                            "dropResult": result_model,
                            "dimTraces": dim_traces,
                            "dimBackground": dim_background,
                            "ringTemplate": RING_TEMPLATE,
                            "ringColors": RING_COLORS,
                            "stickSpacing": STICK_SPACING,
                            "highlightColor": STICK_HIGHLIGHT_COLOR,
                            "highlightLighting": STICK_HIGHLIGHT_LIGHTING,
                            "glowMin": WINNING_GLOW_MIN,
                            "glowMax": WINNING_GLOW_MAX,
                        },
                        code="""
                            function findView(view) {
                                if (!view) return null;
                                if (view.model.id === model.id) return view;
                                for (const child of Object.values(view.child_views || {})) {
                                    const found = findView(child);
                                    if (found) return found;
                                }
                                return null;
                            }
                            if (state._gestureListenersInstalled) {
                                const parts = state.value.split("-");
                                if (parts[0] === "animate") {
                                    state._animateDrop(Number(parts[1]), Number(parts[2]), Number(parts[3]), parts[4], parts[5] === "local");
                                } else if (parts[0] === "stop") {
                                    state._stopDrop(Number(parts[1]));
                                } else if (parts[0] === "rejected") {
                                    state._rejectDrop(Number(parts[1]));
                                } else if (parts[0] === "cancel") {
                                    state._cancelInteraction();
                                }
                                return;
                            }
                            if (state.value.startsWith("animate-")) {
                                state._pendingAnimation = state.value;
                            } else if (state.value.startsWith("stop-") || state.value === "cancel") {
                                state._pendingAnimation = null;
                            }
                            const view = findView(Bokeh.index[layout.id]);
                            const graph = view?.shadow_el.querySelector(".js-plotly-plot");
                            if (!graph || typeof graph.on !== "function") {
                                const attempts = (state._installAttempts || 0) + 1;
                                state._installAttempts = attempts;
                                if (attempts <= 100) {
                                    setTimeout(() => {
                                        if (!state._gestureListenersInstalled) state.value = `install-${attempts}`;
                                    }, 50);
                                } else {
                                    console.error("Could not initialize board interaction");
                                    state.value = "interactionerror";
                                }
                                return;
                            }
                            state._gestureListenersInstalled = true;
                            let start = null;
                            let touchActive = false;
                            let cancelledTouchGesture = null;
                            let gesture = 0;
                            let pointerVersion = 0;
                            let hoverVersion = -1;
                            let hovered = null;
                            let shown = null;
                            let updatingHover = false;
                            let clearTimer = null;
                            let movePending = false;
                            let pendingGesture = null;
                            let pendingTouch = null;
                            let pointerMode = "mouse";
                            let glowRunning = false;
                            let lastGlowFrame = 0;
                            async function pulseWinningRings(now) {
                                const indices = (graph.data || []).flatMap((trace, index) =>
                                    trace.name === "Winning ring" ? [index] : []);
                                if (!graph.isConnected || !indices.length) {
                                    glowRunning = false;
                                    return;
                                }
                                if (!start && !touchActive && now - lastGlowFrame >= 100) {
                                    lastGlowFrame = now;
                                    const pulse = (1 - Math.cos(now * 2 * Math.PI / 1600)) / 2;
                                    const whiteMix = glowMin + (glowMax - glowMin) * pulse;
                                    const colors = indices.map((index) => {
                                        const base = ringColors[graph.data[index].meta];
                                        const channels = [1, 3, 5].map((offset) => {
                                            const value = parseInt(base.slice(offset, offset + 2), 16);
                                            return Math.round(value + (255 - value) * whiteMix);
                                        });
                                        return `rgb(${channels.join(",")})`;
                                    });
                                    try {
                                        await Plotly.restyle(graph, {
                                            color: colors,
                                            "lighting.ambient": 0.65 + 0.3 * pulse,
                                            "lighting.specular": 0.7 + 0.3 * pulse,
                                        }, indices);
                                    } catch (error) {
                                        console.error("Could not animate winning rings", error);
                                        glowRunning = false;
                                        state.value = "glowerror";
                                        return;
                                    }
                                }
                                requestAnimationFrame(pulseWinningRings);
                            }
                            function startWinningGlow() {
                                if (!glowRunning && graph.data?.some((trace) => trace.name === "Winning ring")) {
                                    glowRunning = true;
                                    requestAnimationFrame(pulseWinningRings);
                                }
                            }
                            function stickIndex(point) {
                                if (!point) return null;
                                let index = point.curveNumber;
                                if (!(Number.isInteger(index) && index >= 0 && index < 16)) {
                                    index = point.customdata;
                                    if (!Number.isInteger(index)) {
                                        index = graph.data[point.curveNumber]?.customdata?.[point.pointNumber];
                                    }
                                }
                                return Number.isInteger(index) && index >= 0 && index < 16 ? index : null;
                            }
                            function isSelectable(index) {
                                return !movePending && index !== null && selectable.value.split(",").includes(String(index));
                            }
                            let boardDimmed = false;
                            const baseTrace = (index) => boardDimmed ? dimTraces[index] : model.data[index];
                            function shadeBoard(dimmed) {
                                boardDimmed = dimmed;
                                hovered = null;
                                shown = null;
                                const source = dimTraces.map((_, index) => ({
                                    ...model.data[index], ...(dimmed ? dimTraces[index] : {}),
                                }));
                                // Plotly events are synced back to Bokeh, which rejects undefined values.
                                const updates = ["color", "vertexcolor", "opacity", "lighting"].map((key) => {
                                    const indices = source.flatMap((trace, index) =>
                                        trace[key] === undefined ? [] : [index]);
                                    return indices.length && Plotly.restyle(
                                        graph, {[key]: indices.map((index) => source[index][key])}, indices);
                                });
                                const background = dimmed ? dimBackground : model.layout.paper_bgcolor;
                                updates.push(Plotly.relayout(graph, {
                                    paper_bgcolor: background, "scene.bgcolor": background,
                                }));
                                Promise.all(updates)
                                    .catch((error) => console.error("Could not shade the board", error));
                            }
                            async function drawHover() {
                                if (updatingHover) return;
                                updatingHover = true;
                                try {
                                    while (shown !== hovered) {
                                        const next = hovered;
                                        const indices = [shown, next].filter((index) => index !== null);
                                        const colors = indices.map((index) =>
                                            index === next ? highlightColor : baseTrace(index).color);
                                        const lighting = indices.map((index) =>
                                            index === next ? highlightLighting : model.data[index].lighting);
                                        const vertexcolor = indices.map((index) =>
                                            index === next
                                                ? model.data[index].vertexcolor.map(() => highlightColor)
                                                : baseTrace(index).vertexcolor);
                                        await Plotly.restyle(graph, {color: colors, lighting, vertexcolor}, indices);
                                        shown = next;
                                    }
                                } catch (error) {
                                    console.error("Could not highlight stick", error);
                                    state.value = "interactionerror";
                                } finally {
                                    updatingHover = false;
                                }
                            }
                            function setHover(index) {
                                hovered = isSelectable(index) ? index : null;
                                drawHover();
                            }
                            state._refreshHover = () => {
                                if (!selectable.value) {
                                    movePending = false;
                                } else if (!movePending) {
                                    boardDimmed = false;
                                }
                                if (!isSelectable(hovered)) setHover(null);
                            };
                            graph.addEventListener("pointermove", (event) => {
                                if (event.pointerType === "mouse") {
                                    pointerMode = "mouse";
                                    ++pointerVersion;
                                }
                            }, true);
                            graph.on("plotly_hover", (data) => {
                                // Restyling can emit another hover without any pointer movement.
                                if (pointerMode !== "mouse" || start || hoverVersion === pointerVersion) return;
                                clearTimeout(clearTimer);
                                hoverVersion = pointerVersion;
                                setHover(stickIndex(data.points?.[0]));
                            });
                            graph.on("plotly_unhover", () => {
                                if (pointerMode !== "mouse" || start) return;
                                const version = pointerVersion;
                                clearTimeout(clearTimer);
                                clearTimer = setTimeout(() => {
                                    if (pointerVersion !== version) return;
                                    hoverVersion = version;
                                    setHover(stickIndex(graph._hoverdata?.[0]));
                                }, 60);
                            });
                            graph.on("plotly_afterplot", () => {
                                startWinningGlow();
                                requestAnimationFrame(() => {
                                    if (!updatingHover && hovered !== null &&
                                        graph.data[hovered]?.color !== highlightColor) {
                                        shown = null;
                                        drawHover();
                                    }
                                });
                            });
                            startWinningGlow();
                            state._preserveCamera = (report = false) => {
                                const camera = graph._fullLayout?.scene?._scene?.getCamera();
                                if (camera && model.layout.scene) {
                                    graph.layout.scene.camera = structuredClone(camera);
                                    model.layout.scene.camera = structuredClone(camera);
                                    if (report) model.relayout_data = {"scene.camera": structuredClone(camera)};
                                }
                            };
                            function rememberCamera(data) {
                                const camera = data && data["scene.camera"];
                                if (camera) {
                                    graph.layout.scene.camera = structuredClone(camera);
                                    if (model.layout.scene) {
                                        model.layout.scene.camera = structuredClone(camera);
                                    }
                                }
                            }
                            graph.on("plotly_relayouting", rememberCamera);
                            graph.on("plotly_relayout", rememberCamera);
                            async function removePreview(drop) {
                                if (!drop?.preview) return;
                                const index = graph.data?.findIndex((trace) =>
                                    trace.name === "Preview ring" && trace.meta === drop.gesture);
                                if (index >= 0) await Plotly.deleteTraces(graph, [index]);
                            }
                            state._stopDrop = (id) => {
                                const drop = state._drop;
                                if (!drop || (id !== undefined && drop.id !== id)) return;
                                drop.cancelled = true;
                                state._drop = null;
                                removePreview(drop).catch((error) => console.error("Could not remove preview", error));
                            };
                            state._cancelInteraction = () => {
                                state._stopDrop();
                                movePending = false;
                                pendingGesture = null;
                                pendingTouch = null;
                                boardDimmed = false;
                                setHover(null);
                            };
                            state._rejectDrop = (gesture) => {
                                if (pendingGesture !== gesture) return;
                                if (state._drop?.gesture === gesture) state._stopDrop();
                                movePending = false;
                                pendingGesture = null;
                                shadeBoard(false);
                            };
                            async function runDrop(drop) {
                                let elapsed = 0;
                                let previous = performance.now();
                                let lastProgress = 0;
                                const deadline = previous + 10000;
                                try {
                                    while (!drop.cancelled && state._drop === drop) {
                                        const now = performance.now();
                                        let traceIndex = graph.data?.findIndex((trace) =>
                                            trace.name === "Dropping ring" && trace.meta === drop.id);
                                        const official = traceIndex >= 0;
                                        if (official && drop.preview && !drop.previewRemoved) {
                                            const z = drop.currentZ ?? 4.8;
                                            await Plotly.restyle(graph, {
                                                z: [ringTemplate.z.map((offset) => z + offset)],
                                            }, [traceIndex]);
                                            await removePreview(drop);
                                            drop.previewRemoved = true;
                                            continue;
                                        }
                                        if (!official && drop.preview) {
                                            traceIndex = graph.data?.findIndex((trace) =>
                                                trace.name === "Preview ring" && trace.meta === drop.gesture);
                                        }
                                        if (!(traceIndex >= 0) || start || touchActive) {
                                            previous = now;
                                            if (now > deadline && !start && !touchActive) {
                                                throw new Error("Ring animation did not become available");
                                            }
                                            await new Promise(requestAnimationFrame);
                                            continue;
                                        }
                                        elapsed += Math.min(now - previous, 60);
                                        previous = now;
                                        if (drop.id && now - lastProgress >= 1000) {
                                            lastProgress = now;
                                            state.value = `progress-${drop.id}-${Math.floor(now)}`;
                                        }
                                        const progress = Math.min(elapsed / 700, 1);
                                        if (progress === 1 && !official && drop.finishedPreview) {
                                            if (drop.local && drop.id) {
                                                state._drop = null;
                                                dropResult.value = `finished-${drop.id}`;
                                                return;
                                            }
                                            if (now > deadline) throw new Error("Move was not confirmed");
                                            await new Promise(requestAnimationFrame);
                                            continue;
                                        }
                                        const eased = progress * progress * (3 - 2 * progress);
                                        const z = 4.8 + (drop.level + 0.45 - 4.8) * eased;
                                        await Plotly.restyle(graph, {z: [ringTemplate.z.map((offset) => z + offset)]}, [traceIndex]);
                                        drop.currentZ = z;
                                        if (progress === 1) {
                                            if (official || (drop.local && drop.id)) {
                                                if (official) await removePreview(drop);
                                                if (!drop.cancelled && state._drop === drop) {
                                                    state._drop = null;
                                                    dropResult.value = `finished-${drop.id}`;
                                                }
                                                return;
                                            }
                                            drop.finishedPreview = true;
                                        }
                                        await new Promise(requestAnimationFrame);
                                    }
                                } catch (error) {
                                    console.error("Could not animate ring drop", error);
                                    if (!drop.cancelled && state._drop === drop) {
                                        state._stopDrop();
                                        movePending = false;
                                        if (drop.id) {
                                            dropResult.value = `animationerror-${drop.id}`;
                                        } else {
                                            shadeBoard(false);
                                            state.value = "moveerror";
                                        }
                                    }
                                }
                            }
                            state._animateDrop = (id, level, index, color, local) => {
                                if (id <= (state._lastAnimationId || 0)) return;
                                const drop = state._drop;
                                if (drop?.preview && drop.index === index &&
                                    drop.color === color && drop.level === level) {
                                    state._lastAnimationId = id;
                                    drop.id = id;
                                    drop.local = local;
                                    pendingGesture = null;
                                    return;
                                }
                                if (local) {
                                    dropResult.value = `needtrace-${id}`;
                                    return;
                                }
                                state._lastAnimationId = id;
                                state._stopDrop();
                                const next = {id, level, index, color, cancelled: false};
                                state._drop = next;
                                runDrop(next);
                            };
                            state._startPreview = (index, gesture) => {
                                const info = JSON.parse(boardInfo.value);
                                const level = info.levels[index];
                                const color = info.color;
                                if (!Number.isInteger(level) || !ringColors[color]) {
                                    throw new Error("Missing current board information");
                                }
                                state._stopDrop();
                                const drop = {preview: true, gesture, index, level, color, cancelled: false};
                                state._drop = drop;
                                movePending = true;
                                pendingGesture = gesture;
                                shadeBoard(true);
                                const x = (index % 4) * stickSpacing;
                                const y = Math.floor(index / 4) * stickSpacing;
                                const trace = {
                                    type: "mesh3d", name: "Preview ring", meta: gesture,
                                    x: ringTemplate.x.map((value) => value + x),
                                    y: ringTemplate.y.map((value) => value + y),
                                    z: ringTemplate.z.map((value) => value + 4.8),
                                    i: ringTemplate.i, j: ringTemplate.j, k: ringTemplate.k,
                                    customdata: ringTemplate.x.map(() => index),
                                    color: ringColors[color], hoverinfo: "none", showlegend: false,
                                    lighting: model.data[0].lighting, lightposition: model.data[0].lightposition,
                                };
                                Plotly.addTraces(graph, [trace]).then(() => {
                                    if (drop.cancelled || state._drop !== drop) {
                                        return removePreview(drop);
                                    }
                                    return runDrop(drop);
                                }).catch((error) => {
                                    console.error("Could not start ring drop", error);
                                    if (!drop.cancelled && state._drop === drop) {
                                        const fallbackId = drop.local && drop.id;
                                        if (fallbackId) state._lastAnimationId = fallbackId - 1;
                                        state._stopDrop();
                                        movePending = false;
                                        if (fallbackId) {
                                            dropResult.value = `needtrace-${fallbackId}`;
                                        } else {
                                            shadeBoard(false);
                                            state.value = "moveerror";
                                        }
                                    }
                                });
                            };
                            graph.addEventListener("pointerdown", (event) => {
                                if (event.button !== 0) return;
                                if (!start && touchActive) return;
                                if (start) {
                                    if (event.pointerId !== start.pointerId) start.dragged = true;
                                    pendingTouch = null;
                                    return;
                                }
                                pendingTouch = null;
                                if (event.pointerType === "touch" && pointerMode !== "touch") setHover(null);
                                pointerMode = event.pointerType === "touch" ? "touch" : "mouse";
                                if (pointerMode === "touch") {
                                    touchActive = true;
                                    clearTimeout(clearTimer);
                                }
                                const target = pointerMode === "mouse" ? stickIndex(graph._hoverdata?.[0]) : null;
                                const index = isSelectable(target) ? target : null;
                                start = {
                                    x: event.clientX, y: event.clientY, index, dragged: false,
                                    pointerId: event.pointerId, touch: pointerMode === "touch",
                                    time: event.timeStamp,
                                };
                                ++gesture;
                                state.value = `pressed-${gesture}`;
                            }, true);
                            window.addEventListener("pointermove", (event) => {
                                if (!start || start.dragged || event.pointerId !== start.pointerId) return;
                                if (Math.hypot(event.clientX - start.x, event.clientY - start.y) > (start.touch ? 12 : 4)) {
                                    start.dragged = true;
                                }
                            }, true);
                            window.addEventListener("pointerup", (event) => {
                                if (start && event.pointerId === start.pointerId) {
                                    if (start.touch) {
                                        if (!start.dragged && event.timeStamp - start.time <= 600) {
                                            pendingTouch = {gesture};
                                        }
                                        state._preserveCamera(true);
                                        state.value = `released-${gesture}`;
                                        start = null;
                                        return;
                                    }
                                    if (!start.dragged && event.button === 0 &&
                                        Number.isInteger(start.index) && start.index >= 0 && start.index < 16) {
                                        try {
                                            state._startPreview(start.index, gesture);
                                        } catch (error) {
                                            console.error("Could not start ring drop", error);
                                            state.value = "moveerror";
                                        }
                                        moveRequest.value = `clicked-${start.index}-${gesture}`;
                                    } else {
                                        state.value = `released-${gesture}`;
                                    }
                                    start = null;
                                }
                            }, true);
                            window.addEventListener("pointercancel", (event) => {
                                if (start && event.pointerId === start.pointerId) {
                                    if (start.touch) cancelledTouchGesture = gesture;
                                    else state.value = `released-${gesture}`;
                                    start = null;
                                }
                                pendingTouch = null;
                            }, true);
                            function endTouch(event) {
                                if (!touchActive || event.touches?.length) return;
                                state._preserveCamera(true);
                                touchActive = false;
                                if (cancelledTouchGesture !== null) {
                                    state.value = `released-${cancelledTouchGesture}`;
                                    cancelledTouchGesture = null;
                                }
                            }
                            window.addEventListener("touchend", endTouch, true);
                            window.addEventListener("touchcancel", endTouch, true);
                            graph.on("plotly_click", (data) => {
                                const touch = pendingTouch;
                                pendingTouch = null;
                                if (!touch || pointerMode !== "touch") return;
                                const index = stickIndex(data.points?.[0]);
                                if (!isSelectable(index)) {
                                    setHover(null);
                                } else if (hovered !== index) {
                                    setHover(index);
                                } else {
                                    setHover(null);
                                    try {
                                        state._startPreview(index, touch.gesture);
                                        moveRequest.value = `clicked-${index}-${touch.gesture}`;
                                    } catch (error) {
                                        console.error("Could not start ring drop", error);
                                        state.value = "moveerror";
                                    }
                                }
                            });
                            if (state._pendingAnimation) {
                                const parts = state._pendingAnimation.split("-");
                                state._pendingAnimation = null;
                                state._animateDrop(Number(parts[1]), Number(parts[2]), Number(parts[3]), parts[4], parts[5] === "local");
                            }
                        """,
                    ),
                )
            if self.board_area.visible:
                self._gesture_state.value = "install-0"

        pn.state.onload(install_gesture_tracking)
        pn.state.on_session_destroyed(lambda session: service.leave(self.player))
        self.refresh()
        pn.state.add_periodic_callback(self.refresh_lobby, period=1500)

    def schedule_refresh(self):
        self.document.add_next_tick_callback(self.refresh)

    def leave_game(self):
        service.leave(self.player)
        self._board_pressed = False
        self._board_render_pending = False
        self.refresh()

    def show_error(self, message):
        target = self.lobby_notice if self.lobby_screen.visible else self.status
        if target is self.status:
            target.styles = {**target.styles, "order": "1"}
        target.object = message
        target.visible = True

    def perform(self, action, *args):
        try:
            action(*args)
        except ValueError as error:
            self.show_error(str(error))

    def on_board_gesture_state(self, event):
        parts = event.new.split("-")
        if parts[0] == "interactionerror":
            self.show_error("Could not initialize board interaction. Reload the page.")
        elif parts[0] == "moveerror":
            self.show_error("Could not start or confirm the ring drop.")
        elif parts[0] == "glowerror":
            self.show_error("Could not animate the winning rings.")
        elif (
            len(parts) == 3 and parts[0] == "progress" and parts[1].isdigit()
            and self.animation and int(parts[1]) == self.animation["id"]
        ):
            self.animation["progress_at"] = monotonic()
        elif (
            len(parts) == 2 and parts[0] == "needtrace" and parts[1].isdigit()
            and self.animation and int(parts[1]) == self.animation["id"]
            and self.animation["local"]
        ):
            self.animation["local"] = False
            self._animation_pending = True
            self.refresh()
        elif len(parts) == 2 and parts[0] == "pressed":
            self._board_pressed = True
        elif len(parts) == 2 and parts[0] == "released":
            self._board_pressed = False
            if self._board_render_pending:
                self.refresh()
        elif len(parts) == 3 and parts[0] == "clicked" and parts[1].isdigit():
            self._board_pressed = False
            index = int(parts[1])
            if 0 <= index < 16:
                if self.play_move(index) is False:
                    self._gesture_state.value = f"rejected-{parts[2]}"
            if self._board_render_pending:
                self.refresh()
        elif (
            len(parts) == 2 and parts[0] in ("finished", "animationerror")
            and parts[1].isdigit() and self.animation
            and int(parts[1]) == self.animation["id"]
        ):
            self.finish_animation(int(parts[1]))
            if parts[0] == "animationerror":
                self.show_error("Could not animate the ring drop.")

    def on_board_relayout(self, event):
        camera = (event.new or {}).get("scene.camera")
        if camera:
            self._camera = camera

    def finish_animation(self, animation_id):
        if not self.animation or self.animation["id"] != animation_id:
            return
        if self._board_pressed and self.document is not None:
            self.document.add_timeout_callback(lambda: self.finish_animation(animation_id), 250)
            return
        self.animation = None
        self._animation_pending = False
        self._gesture_state.value = f"stop-{animation_id}"
        self.refresh()

    def check_animation_timeout(self, animation_id):
        if not self.animation or self.animation["id"] != animation_id:
            return
        elapsed = monotonic() - self.animation["progress_at"]
        if self._board_pressed or elapsed < ANIMATION_TIMEOUT_MS / 1000:
            if self.document is not None:
                delay = max(250, int(ANIMATION_TIMEOUT_MS - elapsed * 1000))
                self.document.add_timeout_callback(lambda: self.check_animation_timeout(animation_id), delay)
            return
        self.finish_animation(animation_id)

    def start_animation(self):
        animation = self.animation
        self._animation_pending = False
        animation_id = animation["id"]
        mode = "local" if animation["local"] else "remote"
        self._gesture_state.value = (
            f"animate-{animation_id}-{animation['level']}-"
            f"{animation['index']}-{animation['color']}-{mode}"
        )
        if self.document is not None and not animation.get("timeout_scheduled"):
            animation["timeout_scheduled"] = True
            self.document.add_timeout_callback(
                lambda: self.check_animation_timeout(animation_id), ANIMATION_TIMEOUT_MS
            )

    def play_move(self, index):
        room = service.rooms.get(self.player.game_id)
        if room is None or self.player.color is None:
            self.perform(service.move, self.player, index)
            return False
        try:
            if 0 <= index < len(room.game.board):
                self._preview_move = (index, self.player.color, len(room.game.board[index]))
            service.move(self.player, index)
            self.refresh()
        except ValueError as error:
            self.show_error(str(error))
            return False
        finally:
            self._preview_move = None
        return True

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
                pn.widgets.Button(
                    name=game_id, button_type="light", height=56, sizing_mode="stretch_width",
                    stylesheets=[BUTTON_STYLE],
                )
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
        started = room is not None and room.game.state != GameState.WAITING
        showing_board = started and not self.board_area.visible
        self.lobby_screen.visible = room is None
        self.game_screen.visible = room is not None
        self.board_area.visible = started
        self.tokens.visible = started
        self.controls.styles = {
            **self.controls.styles,
            "flex": "0 1 var(--controls-basis)" if started else "0 1 460px",
        }
        if room is None:
            if self._displayed_board is not None:
                self._gesture_state.value = "cancel"
            self.animation = None
            self._animation_pending = False
            self._displayed_board = None
            self._selectable_sticks.value = ""
            self._board_info.value = ""
            self.board.styles = {
                **self.board.styles,
                "--drop-ring-cursor": ring_cursor(RING_COLORS["red"]),
            }
            message = self.player.message
            self.lobby_notice.object = message if message != "Create or join a game." else ""
            self.lobby_notice.visible = bool(self.lobby_notice.object)
            self.status.visible = False
            self.identity.object = ""
            self.turn.object = ""
            self.game_id.object = ""
            self.tokens.object = ""
            self.board.object = board_figure([[] for _ in range(16)])
            self.reset_button.visible = False
            return

        game = room.game
        current_board = [stick[:] for stick in game.board]
        if self._displayed_board is not None and self._displayed_board != current_board:
            previous_animation = self.animation is not None
            if self.animation:
                self._gesture_state.value = f"stop-{self.animation['id']}"
            self.animation = None
            self._animation_pending = False
            if room.last_move and all(
                stick[:len(previous)] == previous
                for stick, previous in zip(current_board, self._displayed_board)
            ):
                index, color, level = room.last_move
                if len(current_board[index]) == level + 1 and current_board[index][-1] == color:
                    before_drop = [stick[:] for stick in current_board]
                    before_drop[index].pop()
                    self._animation_id += 1
                    self.animation = {
                        "id": self._animation_id, "board": before_drop,
                        "index": index, "color": color, "level": level,
                        "local": (
                            room.last_move == self._preview_move and not previous_animation
                            and not self._board_render_pending and before_drop == self._displayed_board
                        ),
                        "progress_at": monotonic(),
                    }
                    self._animation_pending = True
        self._displayed_board = current_board
        is_my_turn = game.state == GameState.PLAYING and game.get_current_player() == self.player.color
        self._board_info.value = json.dumps({
            "levels": [len(stick) for stick in current_board],
            "color": self.player.color,
        })
        self._selectable_sticks.value = ",".join(
            str(index) for index in range(16)
            if is_my_turn and game.is_valid_move(index, self.player.color)
        )
        self.lobby_notice.visible = False
        self.game_id.object = f"**Game ID:** `{game.game_id}`"
        self.game_id.visible = game.state == GameState.WAITING
        player_name = "RED" if self.player.color == "red" else "BLUE"
        current_color = game.get_current_player()
        current_name = "RED" if current_color == "red" else "BLUE"
        self.identity.object = color_card(f"YOU PLAY {player_name}", self.player.color)
        self.turn.object = color_card(f"{current_name}'s TURN", current_color)
        self.turn.visible = game.state == GameState.PLAYING
        self.tokens.object = remaining_tokens(game)
        self.status.visible = game.state != GameState.PLAYING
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
            self.status.object = ""
            status_color = "#202237"
        self.status.styles = {
            **self.status.styles,
            "background": status_color,
            "color": "#ffffff",
            "order": "1" if game.state == GameState.WAITING else "0",
        }
        self.reset_button.visible = game.state == GameState.FINISHED
        if self._board_pressed:
            self._board_render_pending = True
            return
        self._board_render_pending = False
        cursor_color = RING_COLORS[game.get_current_player()]
        self.board.styles = {
            **self.board.styles,
            "--drop-ring-cursor": ring_cursor(cursor_color),
        }
        if self.animation and not self._animation_pending:
            return
        if self.animation and self.animation["local"]:
            self.start_animation()
            return
        board_state = game.board
        dropping = None
        if self.animation:
            board_state = self.animation["board"]
            dropping = {
                "id": self.animation["id"],
                "index": self.animation["index"],
                "color": self.animation["color"],
                "z": 4.8,
            }
        camera = self._camera or self.board.object.layout.scene.camera.to_plotly_json()
        figure = board_figure(
            board_state, is_my_turn=is_my_turn,
            dropping=dropping,
            winning_positions=(
                game.winning_positions(room.winner)
                if room.winner in RING_COLORS and not self.animation else None
            ),
        )
        figure.update_layout(scene_camera=camera)
        self.board.object = figure
        if self.animation and dropping:
            self.start_animation()
        elif showing_board:
            self._gesture_state.value = "install"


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
