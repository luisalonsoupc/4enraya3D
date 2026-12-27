const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");

const code = JSON.parse(readFileSync(0, "utf8"));

function createBoard() {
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
    const graph = {
        data: structuredClone(traces), isConnected: true,
        addEventListener: register(graphEvents),
        on: register(plotlyEvents),
    };
    const state = {value: ""};
    const selectable = {value: Array.from({length: 16}, (_, i) => i).join(",")};
    const model = {id: "board", data: traces};
    const layout = {id: "layout"};
    const view = {model, shadow_el: {querySelector: () => graph}};
    let now = 0;
    const plotly = {
        restyle: async (target, updates, indices) => {
            indices.forEach((index, i) => {
                if (updates.color) target.data[index].color = updates.color[i];
                if (updates.lighting) target.data[index].lighting = updates.lighting[i];
                if (updates.vertexcolor) target.data[index].vertexcolor = updates.vertexcolor[i];
            });
        },
    };
    const args = {
        layout, model, state, selectable, boardInfo: {}, ringTemplate: {},
        ringColors: {}, stickSpacing: 1.5, highlightColor: "#39ff88",
        highlightLighting: {ambient: 1}, glowMin: 0.3, glowMax: 0.88,
        Bokeh: {index: {layout: view}}, Plotly: plotly,
        window: {addEventListener: register(windowEvents)},
        requestAnimationFrame: () => {},
        performance: {now: () => now},
    };
    new Function(...Object.keys(args), code)(...Object.values(args));
    const previews = [];
    state._startPreview = (index, gesture) => previews.push({index, gesture});
    const event = (id = 1, type = "touch", x = 100, y = 100) => ({
        pointerId: id, pointerType: type, button: 0, clientX: x, clientY: y, timeStamp: now,
    });
    const flush = async () => {
        for (let i = 0; i < 5; i++) await Promise.resolve();
    };
    return {
        graph, state, selectable, previews, event, flush,
        down: (e) => emit(graphEvents, "pointerdown", e),
        move: (e) => emit(windowEvents, "pointermove", e),
        up: (e) => emit(windowEvents, "pointerup", e),
        cancel: (e) => emit(windowEvents, "pointercancel", e),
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
    board.click(index);
    await board.flush();
}

async function main() {
    {
        const board = createBoard();
        board.down(board.event());
        board.advance(300);
        board.move(board.event(1, "touch", 111, 100));
        board.up(board.event(1, "touch", 111, 100));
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
        assert.match(board.state.value, /^clicked-5-/);
    }
    {
        const board = createBoard();
        await tap(board, 4);
        const event = board.event();
        board.down(event);
        board.move(board.event(1, "touch", 130, 100));
        board.up(event);
        board.click(4);
        await board.flush();
        assert.deepEqual(board.green(), [4]);
        assert.equal(board.previews.length, 0);

        board.down(event);
        board.advance(601);
        board.up(board.event());
        board.click(4);
        assert.equal(board.previews.length, 0);

        board.down(event);
        board.cancel(event);
        board.click(4);
        assert.equal(board.previews.length, 0);

        board.down(event);
        board.down(board.event(2));
        board.up(board.event(2));
        board.up(event);
        board.click(4);
        assert.equal(board.previews.length, 0);
    }
    {
        const board = createBoard();
        await tap(board, 4);
        board.selectable.value = "5";
        board.state._refreshHover();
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
