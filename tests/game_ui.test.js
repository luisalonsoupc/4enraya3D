const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

test('one game handles creation and does not queue requests while disconnected', () => {
    const root = path.join(__dirname, '..');
    const elements = new Map();
    const readyListeners = [];
    const sockets = [];
    const document = {
        getElementById(id) {
            if (!elements.has(id)) {
                elements.set(id, {
                    listeners: {},
                    classList: {
                        values: new Set(),
                        add(value) { this.values.add(value); },
                        remove(value) { this.values.delete(value); }
                    },
                    addEventListener(event, callback) {
                        this.listeners[event] = callback;
                    }
                });
            }
            return elements.get(id);
        },
        addEventListener(event, callback) {
            if (event === 'DOMContentLoaded') readyListeners.push(callback);
        }
    };
    const window = {
        location: { protocol: 'http:' },
        addEventListener: document.addEventListener
    };
    const context = vm.createContext({
        document, window, console,
        io() {
            const socket = {
                connected: true,
                events: [],
                listeners: {},
                on(event, callback) { this.listeners[event] = callback; },
                emit(event) { this.events.push(event); }
            };
            sockets.push(socket);
            return socket;
        }
    });
    const script = fs.readFileSync(path.join(root, 'static', 'game.js'), 'utf8');
    vm.runInContext(script + '\nGame3D.prototype.init = function () {}; Game3D.prototype.updateBoard = function () {};', context);
    const html = fs.readFileSync(path.join(root, 'templates', 'index.html'), 'utf8');
    const inlineScripts = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
    for (const match of inlineScripts) vm.runInContext(match[1], context);
    readyListeners.forEach(callback => callback());

    assert.equal(sockets.length, 1);
    const button = document.getElementById('create-game-btn');
    button.listeners.click();
    assert.deepEqual(sockets[0].events, ['create_game']);

    sockets[0].connected = false;
    button.listeners.click();
    assert.deepEqual(sockets[0].events, ['create_game']);
    assert.match(document.getElementById('status').textContent, /Not connected/);

    document.getElementById('game-over-modal').classList.add('active');
    sockets[0].listeners.game_started({
        board: [], current_player: 'red', red_tokens: 32, black_tokens: 32
    });
    assert.equal(window.game.gameActive, true);
    assert.equal(document.getElementById('game-over-modal').classList.values.has('active'), false);
});
