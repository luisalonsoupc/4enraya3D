import json
import os
from functools import cache
from math import cos, pi, sin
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
pn.config.raw_css.append("html, body { margin: 0; overscroll-behavior: none; }")
PAGE_TEMPLATE = """
{% extends base %}
{% block preamble %}
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
{{ super() }}
{% endblock %}
{% block contents %}{{ embed(roots.app) }}{% endblock %}
"""
service = GameService()
STICK_SPACING = 1.5
RING_COLORS = {"red": "#ff4444", "black": "#2787ff"}
STICK_HIGHLIGHT_COLOR = "#39ff88"
BUTTON_STYLE = "button.bk-btn {font-size: 17px; font-weight: 700; border-radius: 10px;}"
TOKEN_STYLE = """
.token-grid {
    display: grid;
    grid-template-columns: repeat(8, minmax(0, 1fr));
    gap: 4px;
}
.token-gauge {
    display: none;
    height: 12px;
    border-radius: 6px;
    background: #ded3c0;
    overflow: hidden;
}
/* Short screens cannot fit every ring, so a percentage bar replaces them. */
@media (max-height: 640px), (orientation: portrait) {
    .token-grid { display: none; }
    .token-gauge { display: block; }
}
"""
GAME_STYLE = """
@media (orientation: portrait) {
    [id^="flexbox"] { flex-direction: column !important; }
}
"""
BOARD_STYLE = """
@media (orientation: portrait) {
    :host { width: 100% !important; }
}
"""
CONTROLS_STYLE = """
:host {
    flex: var(--controls-flex, 0 0 clamp(170px, 24vw, 300px)) !important;
    height: 100% !important;
    --card-padding: 12px 10px;
    --card-font-size: 17px;
}
@media (max-height: 480px) {
    :host { --card-padding: 7px 8px; --card-font-size: 14px; }
}
@media (orientation: portrait) {
    :host {
        flex: 0 0 auto !important;
        height: auto !important; max-height: 55% !important; width: 100% !important;
    }
}
"""
INSTRUCTIONS_STYLE = """
.rotate-hint { display: none; }
@media (max-height: 640px) {
    .how-to { display: none; }
}
@media (orientation: portrait) {
    .how-to { display: none; }
    .rotate-hint { display: block; }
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
        'text-align:center;letter-spacing:.02em">'
        f'{text}</div>'
    )


def remaining_tokens(game):
    groups = []
    for color, name in (("red", "RED"), ("black", "BLUE")):
        count = game.get_tokens_remaining(color)
        tokens = "".join(
            f'<span aria-hidden="true" style="height:14px;border-radius:4px;'
            f'background:{RING_COLORS[color]};box-shadow:inset 0 2px 0 #fff4,inset 0 -3px 0 #0003"></span>'
            for _ in range(count)
        )
        groups.append(
            f'<div aria-label="{name}: {count} tokens remaining" style="margin-bottom:8px">'
            f'<div style="display:flex;justify-content:space-between;font-size:13px;'
            f'letter-spacing:.08em;font-weight:800;color:#625747;margin-bottom:4px">'
            f'<span>{name}</span><span>{count}/32</span></div>'
            f'<div class="token-grid">{tokens}</div>'
            f'<div class="token-gauge"><div style="height:100%;width:{count / 32:.1%};'
            f'background:{RING_COLORS[color]}"></div></div></div>'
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


@cache
def dimmed_board_style():
    """Colors the browser applies to dim the board as soon as a ring is placed."""
    figure = board_figure(is_my_turn=False)
    traces = [
        {
            key: value
            for key, value in trace.to_plotly_json().items()
            if key in ("color", "vertexcolor", "opacity")
        }
        for trace in figure.data
    ]
    return traces, figure.layout.paper_bgcolor


def board_figure(is_my_turn=True, hover_index=None):
    """The static board. Rings are drawn by the browser so moves stay small."""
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
                "eye": {"x": 1.22, "y": 1.22, "z": 1.14},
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
            sizing_mode="stretch_width", margin=(4, 8),
            styles={
                "padding": "0 8px",
                "border-radius": "8px",
                "background": "#202237",
                "font-weight": "bold",
            },
        )
        self.identity = pn.pane.HTML("", sizing_mode="stretch_width", margin=(6, 8, 2, 8))
        self.turn = pn.pane.HTML("", sizing_mode="stretch_width", margin=(2, 8))
        self.game_id = pn.pane.Markdown("", sizing_mode="stretch_width", margin=(2, 8))
        self.tokens = pn.pane.HTML(
            "", sizing_mode="stretch_width", margin=(4, 8, 0, 8), stylesheets=[TOKEN_STYLE],
        )
        self.lobby_notice = pn.pane.Markdown("", visible=False)
        self.board = pn.pane.Plotly(
            board_figure(),
            config={"displayModeBar": False, "scrollZoom": True},
            # The figure is only sent once; the browser owns it afterwards.
            link_figure=False,
            sizing_mode="stretch_both", margin=0,
            styles={
                "min-height": "0", "overflow": "hidden", "touch-action": "none",
                "--drop-ring-cursor": ring_cursor(RING_COLORS["red"]),
            },
        )
        self._gesture_state = pn.widgets.TextInput(value="", visible=False)
        # Panel only keeps the latest value of a widget, so each kind of message
        # has its own channel.
        self._move_request = pn.widgets.TextInput(value="", visible=False)
        self._board_state = pn.widgets.TextInput(value="", visible=False)
        for channel in (self._gesture_state, self._move_request):
            channel.param.watch(self.on_board_gesture_state, "value")
        self.create_button = pn.widgets.Button(
            name="Create Game", button_type="primary", height=64, sizing_mode="stretch_width",
            stylesheets=[BUTTON_STYLE],
        )
        self.reset_button = pn.widgets.Button(
            name="Revancha", button_type="primary", visible=False, sizing_mode="stretch_width",
            margin=(3, 8), stylesheets=[BUTTON_STYLE],
        )
        self.leave_button = pn.widgets.Button(
            name="Salir", button_type="light", sizing_mode="stretch_width",
            margin=(3, 8), stylesheets=[BUTTON_STYLE],
        )
        self.lobby_games = pn.Column(sizing_mode="stretch_width")
        self._lobby_game_ids = None
        self.create_button.on_click(lambda event: self.perform(service.create, self.player))
        self.reset_button.on_click(lambda event: self.perform(service.reset, self.player))
        self.leave_button.on_click(lambda event: self.leave_game())
        self.instructions = pn.pane.HTML(
            '<div class="how-to" style="color:#5d554b;font-size:13px;line-height:1.5">'
            '<strong>Rotate</strong> · Drag the board<br>'
            '<strong>Play</strong> · Click a stick, or tap twice on a touchscreen</div>'
            '<div class="rotate-hint" style="color:#5d554b;font-size:13px;text-align:center">'
            '↻ Turn your phone sideways for a bigger board</div>',
            sizing_mode="stretch_width", margin=(4, 8), stylesheets=[INSTRUCTIONS_STYLE],
        )
        self.board_area = pn.Column(
            self.board, sizing_mode="stretch_both", margin=0, stylesheets=[BOARD_STYLE],
            styles={"flex": "1 1 0", "min-width": "0", "min-height": "0"}, visible=False,
        )
        self.controls = pn.Column(
            self.identity, self.turn, self.status, self.game_id, self.tokens, self.reset_button,
            self.leave_button, self.instructions,
            margin=0, stylesheets=[CONTROLS_STYLE],
            styles={
                "min-width": "0", "min-height": "0", "overflow-y": "auto",
                "background": "#f8f3e9",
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
        self.lobby_screen = pn.Column(
            "# 4enraya3D",
            pn.FlexBox(lobby_card, justify_content="center", sizing_mode="stretch_width"),
            sizing_mode="stretch_width",
        )
        self.game_screen = pn.FlexBox(
            self.board_area, self.controls, visible=False, margin=0,
            align_items="stretch", flex_wrap="nowrap", stylesheets=[GAME_STYLE],
            styles={
                "position": "fixed", "top": "0", "left": "0", "z-index": "10",
                "width": "100vw", "height": "100dvh", "background": "#10111d",
            },
        )
        self.layout = pn.Column(
            self.lobby_screen,
            self.game_screen,
            self._gesture_state,
            self._move_request,
            self._board_state,
            sizing_mode="stretch_width",
        )
        def install_gesture_tracking():
            dim_traces, dim_background = dimmed_board_style()
            for root_id, (layout_model, _) in self.layout._models.items():
                board_model = self.board._models[root_id][0]
                gesture_model = self._gesture_state._models[root_id][0]
                state_model = self._board_state._models[root_id][0]
                move_model = self._move_request._models[root_id][0]
                state_model.js_on_change(
                    "value",
                    CustomJS(
                        args={"state": gesture_model},
                        code="if (state._applyState) state._applyState();",
                    ),
                )
                gesture_model.js_on_change(
                    "value",
                    CustomJS(
                        args={
                            "layout": layout_model,
                            "model": board_model,
                            "state": gesture_model,
                            "boardState": state_model,
                            "moveRequest": move_model,
                            "dimTraces": dim_traces,
                            "dimBackground": dim_background,
                            "ringTemplate": RING_TEMPLATE,
                            "ringColors": RING_COLORS,
                            "stickSpacing": STICK_SPACING,
                            "highlightColor": STICK_HIGHLIGHT_COLOR,
                            "highlightLighting": STICK_HIGHLIGHT_LIGHTING,
                            "winningLighting": WINNING_RING_LIGHTING,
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
                                if (parts[0] === "rejected") state._rejectDrop(Number(parts[1]));
                                return;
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
                            let info = null;
                            const emptyBoard = () => Array.from({length: 16}, () => []);
                            const copyBoard = (board) => board.map((stick) => [...stick]);
                            const ringCount = (board) => board.reduce((total, stick) => total + stick.length, 0);
                            let settled = emptyBoard();
                            let falling = null;
                            let gameId = null;
                            let rendered = null;
                            let rendering = false;
                            let animating = false;
                            let previousFrame = 0;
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
                                return !movePending && index !== null && Boolean(info?.selectable.includes(index));
                            }
                            let boardDimmed = false;
                            const baseTrace = (index) => boardDimmed ? dimTraces[index] : model.data[index];
                            function shadeBoard(dimmed) {
                                if (dimmed === boardDimmed) return;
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
                                // Restores the rings if the whole figure is ever drawn again.
                                render();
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
                            state._preserveCamera = () => {
                                const camera = graph._fullLayout?.scene?._scene?.getCamera();
                                if (camera && model.layout.scene) {
                                    graph.layout.scene.camera = structuredClone(camera);
                                    model.layout.scene.camera = structuredClone(camera);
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
                            let cameraFit = 1;
                            // Moves the camera back on narrow screens so the board is not cut off.
                            function fitCamera() {
                                const fit = Math.max(1, 0.9 * graph.clientHeight / graph.clientWidth);
                                const camera = graph._fullLayout?.scene?._scene?.getCamera();
                                if (!Number.isFinite(fit) || !camera || Math.abs(fit - cameraFit) < 0.01) return;
                                const eye = Object.fromEntries(Object.entries(camera.eye)
                                    .map(([axis, value]) => [axis, value * fit / cameraFit]));
                                cameraFit = fit;
                                Plotly.relayout(graph, {"scene.camera": {...camera, eye}})
                                    .catch((error) => console.error("Could not fit the board", error));
                            }
                            window.addEventListener("resize", () => setTimeout(fitCamera, 300));
                            fitCamera();
                            const ringNames = ["Rings", "Winning ring", "Falling ring"];
                            const ringHeight = (level) => level + 0.45;
                            function ringMesh(rings, style) {
                                const size = ringTemplate.x.length;
                                const mesh = {
                                    type: "mesh3d", x: [], y: [], z: [], i: [], j: [], k: [], customdata: [],
                                    hoverinfo: "none", showlegend: false, flatshading: false,
                                    lighting: model.data[0].lighting, lightposition: model.data[0].lightposition,
                                    ...style,
                                };
                                rings.forEach(([index, height], number) => {
                                    const x = (index % 4) * stickSpacing;
                                    const y = Math.floor(index / 4) * stickSpacing;
                                    for (const value of ringTemplate.x) mesh.x.push(value + x);
                                    for (const value of ringTemplate.y) mesh.y.push(value + y);
                                    for (const value of ringTemplate.z) mesh.z.push(value + height);
                                    for (const key of ["i", "j", "k"]) {
                                        for (const face of ringTemplate[key]) mesh[key].push(face + number * size);
                                    }
                                    for (let point = 0; point < size; point++) mesh.customdata.push(index);
                                });
                                return mesh;
                            }
                            function ringTraces(winning) {
                                const isWinning = (index, level) =>
                                    winning.some(([stick, height]) => stick === index && height === level);
                                const placed = settled.flatMap((stick, index) =>
                                    stick.map((color, level) => ({color, index, level})));
                                const traces = [];
                                for (const [color, markerColor] of Object.entries(ringColors)) {
                                    const rings = placed.filter((ring) =>
                                        ring.color === color && !isWinning(ring.index, ring.level));
                                    if (rings.length) {
                                        traces.push(ringMesh(
                                            rings.map((ring) => [ring.index, ringHeight(ring.level)]),
                                            {name: "Rings", color: markerColor},
                                        ));
                                    }
                                }
                                for (const ring of placed.filter((ring) => isWinning(ring.index, ring.level))) {
                                    traces.push(ringMesh([[ring.index, ringHeight(ring.level)]], {
                                        name: "Winning ring", meta: ring.color, color: ringColors[ring.color],
                                        lighting: winningLighting, hoverinfo: "skip",
                                    }));
                                }
                                if (falling) {
                                    traces.push(ringMesh([[falling.index, falling.z]], {
                                        name: "Falling ring", color: ringColors[falling.color],
                                    }));
                                }
                                return traces;
                            }
                            function reportError(message, error) {
                                console.error(message, error);
                                state.value = "moveerror";
                            }
                            function render() {
                                if (rendering || start || touchActive) return;
                                const winning = falling ? [] : info?.winning || [];
                                const signature = JSON.stringify([
                                    settled, falling && [falling.index, falling.level, falling.color], winning,
                                ]);
                                const old = graph.data.flatMap((trace, index) =>
                                    ringNames.includes(trace.name) ? [index] : []);
                                if (rendered?.signature === signature && rendered.count === old.length) return;
                                rendering = true;
                                try {
                                    state._preserveCamera();
                                    const traces = ringTraces(winning);
                                    rendered = {signature, count: traces.length};
                                    const updates = [];
                                    // Adding before deleting never paints a frame without the rings.
                                    if (traces.length) updates.push(Plotly.addTraces(graph, traces));
                                    if (old.length) updates.push(Plotly.deleteTraces(graph, old));
                                    Promise.all(updates).catch((error) => reportError("Could not draw rings", error));
                                } catch (error) {
                                    reportError("Could not draw rings", error);
                                } finally {
                                    rendering = false;
                                }
                            }
                            function newDrop(index, color, level, confirmed) {
                                return {index, color, level, confirmed, elapsed: 0, z: 4.8};
                            }
                            function settle() {
                                settled[falling.index].push(falling.color);
                                falling = null;
                            }
                            function animate(now) {
                                const interacting = start || touchActive;
                                if (!interacting) {
                                    if (falling) {
                                        falling.elapsed += Math.min(Math.max(now - previousFrame, 0), 200);
                                        const progress = Math.min(falling.elapsed / 700, 1);
                                        const eased = progress * progress * (3 - 2 * progress);
                                        falling.z = 4.8 + (ringHeight(falling.level) - 4.8) * eased;
                                        // An unconfirmed ring stays on top of the stick until the server answers.
                                        if (progress === 1 && falling.confirmed) settle();
                                    }
                                    render();
                                    const index = graph.data.findIndex((trace) => trace.name === "Falling ring");
                                    if (falling && index >= 0) {
                                        Plotly.restyle(graph, {z: [ringTemplate.z.map((offset) => falling.z + offset)]}, [index])
                                            .catch((error) => reportError("Could not animate ring drop", error));
                                    }
                                }
                                previousFrame = now;
                                animating = Boolean(interacting || falling && (falling.elapsed < 700 || falling.confirmed));
                                if (animating) requestAnimationFrame(animate);
                            }
                            function update() {
                                render();
                                if (!animating && (falling || start || touchActive)) {
                                    animating = true;
                                    previousFrame = performance.now();
                                    requestAnimationFrame(animate);
                                }
                            }
                            state._applyState = () => {
                                info = boardState.value ? JSON.parse(boardState.value) : null;
                                const board = info ? info.board : emptyBoard();
                                const shown = copyBoard(settled);
                                if (falling) shown[falling.index].push(falling.color);
                                const continues = info?.game === gameId && shown.every((stick, index) =>
                                    stick.every((color, level) => board[index][level] === color));
                                if (continues) {
                                    if (falling) falling.confirmed = true;
                                    if (ringCount(board) > ringCount(shown)) {
                                        const [index, color, level] = info.last || [];
                                        settled = copyBoard(board);
                                        falling = null;
                                        if (info.last && level >= shown[index].length &&
                                            level === settled[index].length - 1 && settled[index][level] === color) {
                                            settled[index].pop();
                                            falling = newDrop(index, color, level, true);
                                        }
                                    }
                                } else if (!(falling && !falling.confirmed && info?.active &&
                                    JSON.stringify(board) === JSON.stringify(settled))) {
                                    settled = copyBoard(board);
                                    falling = null;
                                }
                                gameId = info ? info.game : null;
                                movePending = Boolean(falling && !falling.confirmed);
                                if (!movePending) pendingGesture = null;
                                if (!info) pendingTouch = null;
                                state._preserveCamera();
                                shadeBoard(movePending || Boolean(info && !info.active));
                                if (!isSelectable(hovered)) setHover(null);
                                update();
                            };
                            state._rejectDrop = (gesture) => {
                                if (pendingGesture !== gesture) return;
                                falling = null;
                                movePending = false;
                                pendingGesture = null;
                                shadeBoard(Boolean(info && !info.active));
                                update();
                            };
                            state._startPreview = (index, gesture) => {
                                if (!info || !ringColors[info.color]) {
                                    throw new Error("Missing current board information");
                                }
                                if (falling) settle();
                                falling = newDrop(index, info.color, settled[index].length, false);
                                movePending = true;
                                pendingGesture = gesture;
                                shadeBoard(true);
                                update();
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
                                        state._preserveCamera();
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
                                    }
                                    start = null;
                                }
                            }, true);
                            window.addEventListener("pointercancel", (event) => {
                                if (start && event.pointerId === start.pointerId) start = null;
                                pendingTouch = null;
                            }, true);
                            function endTouch(event) {
                                if (!touchActive || event.touches?.length) return;
                                state._preserveCamera();
                                touchActive = false;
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
                            state._applyState();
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
        self.refresh()

    def show_error(self, message):
        target = self.lobby_notice if self.lobby_screen.visible else self.status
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
            self.show_error("Could not draw the ring drop. Reload the page.")
        elif parts[0] == "glowerror":
            self.show_error("Could not animate the winning rings.")
        elif len(parts) == 3 and parts[0] == "clicked" and parts[1].isdigit():
            index = int(parts[1])
            if 0 <= index < 16 and self.play_move(index) is False:
                self._gesture_state.value = f"rejected-{parts[2]}"

    def play_move(self, index):
        try:
            service.move(self.player, index)
        except ValueError as error:
            self.show_error(str(error))
            return False
        self.refresh()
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
        self.instructions.visible = started
        # Without a board the side panel takes the whole screen.
        self.controls.styles = {
            **self.controls.styles,
            "--controls-flex": "0 0 clamp(170px, 24vw, 300px)" if started else "1 1 auto",
        }
        if room is None:
            self._board_state.value = ""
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
            self.reset_button.visible = False
            return

        game = room.game
        is_my_turn = game.state == GameState.PLAYING and game.get_current_player() == self.player.color
        winning = (
            game.winning_positions(room.winner) if room.winner in RING_COLORS else set()
        )
        self._board_state.value = json.dumps({
            "game": game.game_id,
            "board": game.board,
            "last": room.last_move,
            "color": self.player.color,
            "active": is_my_turn,
            "selectable": [
                index for index in range(16)
                if is_my_turn and game.is_valid_move(index, self.player.color)
            ],
            "winning": sorted((y * 4 + x, z) for x, y, z in winning),
        }, separators=(",", ":"))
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
        }
        self.reset_button.visible = game.state == GameState.FINISHED
        self.board.styles = {
            **self.board.styles,
            "--drop-ring-cursor": ring_cursor(RING_COLORS[current_color]),
        }
        if showing_board:
            self._gesture_state.value = "install"


def create_app():
    page = pn.Template(PAGE_TEMPLATE)
    page.add_panel("app", GameView().layout)
    return page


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
