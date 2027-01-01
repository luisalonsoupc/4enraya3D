const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");

const code = JSON.parse(readFileSync(0, "utf8"));

const everyStick = Array.from({length: 16}, (_, i) => i);
const emptyBoard = () => Array.from({length: 16}, () => []);
const gameState = (overrides = {}) => ({
    game: "game", board: emptyBoard(), last: null, color: "red",
    active: true, selectable: everyStick, winning: [], ...overrides,
});

function createBoard(initial = gameState()) {
    const graphEvents = {};
    const windowEvents = {};
    const plotlyEvents = {};
    const register = (events) => (name, callback) => {
        (events[name] ||= []).push(callback);
    };
    const emit = (events, name, event) => {
        for (const callback of events[name] || []) callback(event);
    };
    const traces = Array.from({length: 16}, () => ({
        color: "#a97648", lighting: {ambient: 0.48}, lightposition: {},
        vertexcolor: ["#a97648", "#bd8250"],
    }));
    let camera = {eye: {x: 1, y: 1, z: 1}};
    const graph = {
        data: structuredClone(traces), isConnected: true,
        layout: {scene: {camera: structuredClone(camera)}},
        _fullLayout: {scene: {_scene: {getCamera: () => structuredClone(camera)}}},
        addEventListener: register(graphEvents),
        on: register(plotlyEvents),
    };
    const state = {value: ""};
    const moveRequest = {value: ""};
    const boardState = {value: JSON.stringify(initial)};
    const model = {id: "board", data: traces, layout: {scene: {}}};
    const layout = {id: "layout"};
    const view = {model, shadow_el: {querySelector: () => graph}};
    let now = 0;
    const frames = [];
    const restyles = [];
    const plotly = {
        relayout: async () => {},
        addTraces: async (target, added) => {
            target.data.push(...added);
            emit(plotlyEvents, "plotly_afterplot");
        },
        deleteTraces: async (target, indices) => {
            target.data = target.data.filter((_, index) => !indices.includes(index));
            emit(plotlyEvents, "plotly_afterplot");
        },
        restyle: async (target, updates, indices) => {
            restyles.push({updates, indices});
            indices.forEach((index, i) => {
                if (!target.data[index]) return;
                if (updates.color) target.data[index].color = updates.color[i];
                if (updates.lighting) target.data[index].lighting = updates.lighting[i];
                if (updates.vertexcolor) target.data[index].vertexcolor = updates.vertexcolor[i];
                if (updates.z) target.data[index].z = updates.z[i];
            });
        },
    };
    const args = {
        layout, model, state, boardState, moveRequest,
        ringTemplate: {x: [0, 1], y: [0, 1], z: [0, 0], i: [0], j: [1], k: [0]},
        dimBackground: "#000000",
        dimTraces: Array.from({length: 16}, () => ({color: "#705c47", vertexcolor: ["#705c47", "#705c47"]})),
        ringColors: {red: "#ff4444", black: "#2787ff"}, stickSpacing: 1.5, highlightColor: "#39ff88",
        highlightLighting: {ambient: 1}, winningLighting: {ambient: 0.65}, glowMin: 0.3, glowMax: 0.88,
        Bokeh: {index: {layout: view}}, Plotly: plotly,
        window: {addEventListener: register(windowEvents)},
        requestAnimationFrame: (callback) => frames.push(callback),
        performance: {now: () => now},
    };
    new Function(...Object.keys(args), code)(...Object.values(args));
    const startPreview = state._startPreview;
    const previews = [];
    state._startPreview = (index, gesture) => previews.push({index, gesture});
    const event = (id = 1, type = "touch", x = 100, y = 100) => ({
        pointerId: id, pointerType: type, button: 0, clientX: x, clientY: y, timeStamp: now,
    });
    const flush = async () => {
        for (let i = 0; i < 5; i++) await Promise.resolve();
    };
    // Every ring on screen as [stick, height], read from the drawn meshes.
    const rings = (name) => graph.data
        .filter((trace) => trace.name && (!name || trace.name === name))
        .flatMap((trace) => trace.customdata.flatMap((stick, point) =>
            point % 2 ? [] : [[stick, Math.round(trace.z[point] * 100) / 100]]))
        .sort((a, b) => a[0] - b[0] || a[1] - b[1]);
    return {
        graph, model, state, moveRequest, previews, restyles, event, flush, rings, startPreview,
        setState: (next) => {
            boardState.value = next ? JSON.stringify(next) : "";
            state._applyState();
        },
        run: (milliseconds) => {
            for (let elapsed = 0; elapsed < milliseconds; elapsed += 50) {
                now += 50;
                for (const callback of frames.splice(0)) callback(now);
            }
        },
        replot: () => {
            graph.data = structuredClone(traces);
            emit(plotlyEvents, "plotly_afterplot");
        },
        down: (e) => emit(graphEvents, "pointerdown", e),
        move: (e) => emit(windowEvents, "pointermove", e),
        up: (e) => emit(windowEvents, "pointerup", e),
        cancel: (e) => emit(windowEvents, "pointercancel", e),
        touchEnd: (remaining = 0) => emit(windowEvents, "touchend", {touches: Array(remaining)}),
        camera: (value) => { camera = value; },
        frame: () => frames.shift()(now),
        hover: (index) => emit(plotlyEvents, "plotly_hover", {points: [{curveNumber: index}]}),
        mouseMove: (e) => emit(graphEvents, "pointermove", e),
        click: (index) => emit(plotlyEvents, "plotly_click", {points: [{curveNumber: index}]}),
        clickPoint: (point) => emit(plotlyEvents, "plotly_click", {points: [point]}),
        advance: (milliseconds) => { now += milliseconds; },
        green: () => graph.data.flatMap((trace, index) => trace.color === "#39ff88" ? [index] : []),
    };
}

async function tap(board, index) {
    const event = board.event();
    board.down(event);
    board.up(event);
    board.touchEnd();
    board.click(index);
    await board.flush();
}

async function ringScenarios() {
    const withRings = (sticks, overrides) => {
        const board = emptyBoard();
        for (const [index, colors] of Object.entries(sticks)) board[index] = colors;
        return gameState({board, ...overrides});
    };
    const theirTurn = {active: false, selectable: []};
    {
        // The opponent's ring falls at once while the earlier rings stay visible.
        const board = createBoard(withRings({3: ["black"]}, theirTurn));
        assert.deepEqual(board.rings(), [[3, 0.45]]);
        board.setState(withRings({3: ["black"], 5: ["black"]}, {last: [5, "black", 0]}));
        assert.deepEqual(board.rings(), [[3, 0.45], [5, 4.8]]);
        board.run(350);
        const [, [, height]] = board.rings();
        assert.ok(height < 4.8 && height > 0.45);
        board.run(600);
        assert.deepEqual(board.rings(), [[3, 0.45], [5, 0.45]]);
        assert.deepEqual(board.rings("Falling ring"), []);
    }
    {
        // My own ring lands and stays put however late the server answers.
        const board = createBoard();
        board.startPreview(4, 1);
        assert.deepEqual(board.rings(), [[4, 4.8]]);
        assert.equal(board.graph.data[0].color, "#705c47");
        board.run(2000);
        assert.deepEqual(board.rings(), [[4, 0.45]]);
        board.setState(withRings({4: ["red"]}, {last: [4, "red", 0], ...theirTurn}));
        board.run(100);
        assert.deepEqual(board.rings(), [[4, 0.45]]);
        assert.deepEqual(board.rings("Falling ring"), []);
    }
    {
        // A confirmation during the fall does not restart the animation.
        const board = createBoard();
        board.startPreview(4, 1);
        board.run(350);
        const height = board.rings()[0][1];
        board.setState(withRings({4: ["red"]}, {last: [4, "red", 0], ...theirTurn}));
        assert.equal(board.rings()[0][1], height);
        // The opponent's answer arrives before my ring has landed.
        board.setState(withRings({4: ["red", "black"]}, {last: [4, "black", 1]}));
        assert.deepEqual(board.rings(), [[4, 0.45], [4, 4.8]]);
        board.run(1000);
        assert.deepEqual(board.rings(), [[4, 0.45], [4, 1.45]]);
    }
    {
        const board = createBoard(withRings({2: ["black"]}));
        board.startPreview(2, 7);
        board.state.value = "rejected-7";
        board.state._rejectDrop(7);
        assert.deepEqual(board.rings(), [[2, 0.45]]);
        assert.equal(board.graph.data[0].color, "#a97648");
    }
    {
        // A redraw of the whole figure must not lose any ring.
        const board = createBoard(withRings({1: ["red", "black"]}));
        board.replot();
        assert.deepEqual(board.rings(), [[1, 0.45], [1, 1.45]]);
    }
    {
        // Rings that arrive during a rotation are drawn once the finger is lifted.
        const board = createBoard(withRings({}, theirTurn));
        board.down(board.event());
        board.setState(withRings({6: ["black"]}, {last: [6, "black", 0]}));
        board.run(300);
        assert.deepEqual(board.rings(), []);
        board.up(board.event());
        board.touchEnd();
        board.run(1000);
        assert.deepEqual(board.rings(), [[6, 0.45]]);
    }
    {
        const full = Object.fromEntries(everyStick.map((index) =>
            [index, [0, 1, 2, 3].map((level) => (index + level) % 2 ? "black" : "red")]));
        const board = createBoard(withRings(full, theirTurn));
        assert.equal(board.rings().length, 64);
        assert.equal(board.graph.data.length, 18);
        board.setState(withRings(full, {...theirTurn, winning: [[0, 0], [1, 0], [2, 0], [3, 0]]}));
        assert.equal(board.rings().length, 64);
        assert.equal(board.rings("Winning ring").length, 4);
        // A rematch starts from an empty board and leaving clears it too.
        board.setState(gameState());
        assert.deepEqual(board.rings(), []);
        board.setState(withRings({0: ["red"]}, theirTurn));
        board.setState(null);
        assert.deepEqual(board.rings(), []);
    }
}

async function main() {
    await ringScenarios();
    {
        const winning = emptyBoard();
        winning[0] = ["red"];
        const board = createBoard(gameState({board: winning, winning: [[0, 0]]}));
        const event = board.event();
        board.down(event);
        board.cancel(event);
        board.down(board.event(2));
        board.touchEnd(1);
        const camera = {eye: {x: -2, y: 1, z: 0.5}};
        board.camera(camera);
        const before = board.restyles.length;
        board.run(200);
        await board.flush();
        assert.equal(board.restyles.length, before);
        board.touchEnd();
        assert.deepEqual(board.graph.layout.scene.camera, camera);
        board.run(200);
        await board.flush();
        assert.ok(board.restyles.length > before);
    }
    {
        const board = createBoard();
        board.down(board.event());
        board.advance(300);
        board.move(board.event(1, "touch", 111, 100));
        board.up(board.event(1, "touch", 111, 100));
        board.touchEnd();
        board.click(4);
        await board.flush();
        assert.deepEqual(board.green(), [4]);
        assert.equal(board.previews.length, 0);
    }
    {
        const board = createBoard();
        await tap(board, 4);
        assert.deepEqual(board.green(), [4]);
        assert.deepEqual(board.graph.data[4].vertexcolor, ["#39ff88", "#39ff88"]);
        assert.equal(board.previews.length, 0);
        await tap(board, 5);
        assert.deepEqual(board.green(), [5]);
        assert.deepEqual(board.graph.data[4].vertexcolor, ["#a97648", "#bd8250"]);
        assert.equal(board.previews.length, 0);
        await tap(board, 5);
        assert.deepEqual(board.green(), []);
        assert.equal(board.previews.length, 1);
        assert.equal(board.previews[0].index, 5);
        assert.match(board.moveRequest.value, /^clicked-5-/);
        // Later gestures must not overwrite the pending move.
        board.down(board.event());
        assert.match(board.moveRequest.value, /^clicked-5-/);
    }
    {
        const board = createBoard();
        await tap(board, 4);
        const event = board.event();
        board.down(event);
        board.move(board.event(1, "touch", 130, 100));
        board.up(event);
        board.touchEnd();
        board.click(4);
        await board.flush();
        assert.deepEqual(board.green(), [4]);
        assert.equal(board.previews.length, 0);

        board.down(event);
        board.advance(601);
        board.up(board.event());
        board.touchEnd();
        board.click(4);
        assert.equal(board.previews.length, 0);

        board.down(event);
        board.cancel(event);
        board.touchEnd();
        board.click(4);
        assert.equal(board.previews.length, 0);

        board.down(event);
        board.down(board.event(2));
        board.up(board.event(2));
        board.up(event);
        board.touchEnd();
        board.click(4);
        assert.equal(board.previews.length, 0);
    }
    {
        const board = createBoard();
        await tap(board, 4);
        board.setState(gameState({selectable: [5]}));
        await board.flush();
        assert.deepEqual(board.green(), []);
        await tap(board, 4);
        assert.deepEqual(board.green(), []);
        assert.equal(board.previews.length, 0);
    }
    {
        const board = createBoard();
        board.graph.data.push({customdata: [6]});
        const event = board.event();
        board.down(event);
        board.up(event);
        board.touchEnd();
        board.clickPoint({curveNumber: 16, pointNumber: 0});
        await board.flush();
        assert.deepEqual(board.green(), [6]);
        assert.equal(board.previews.length, 0);
    }
    {
        const board = createBoard();
        const mouse = board.event(1, "mouse");
        board.mouseMove(mouse);
        board.hover(4);
        await board.flush();
        assert.deepEqual(board.green(), [4]);
        await tap(board, 4);
        assert.deepEqual(board.green(), [4]);
        assert.equal(board.previews.length, 0);
    }
    {
        const board = createBoard();
        const mouse = board.event(1, "mouse");
        board.graph._hoverdata = [{curveNumber: 4}];
        board.down(mouse);
        board.up(mouse);
        assert.equal(board.previews.length, 1);
        assert.equal(board.previews[0].index, 4);
    }
}

main().catch((error) => {
    console.error(error);
    process.exitCode = 1;
});
