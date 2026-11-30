class Game3D {
    constructor() {
        this.socket = io({
            reconnection: true,
            reconnectionDelay: 1000,
            reconnectionDelayMax: 5000,
            reconnectionAttempts: Infinity,
            transports: ['polling', 'websocket'],
            secure: window.location.protocol === 'https:',
            rejectUnauthorized: false,
            forceNew: false,
            multiplex: false
        });
        this.gameId = null;
        this.playerColor = null;
        this.currentPlayer = null;
        this.board = [];
        this.gameActive = false;
        
        this.scene = null;
        this.camera = null;
        this.renderer = null;
        this.controls = null;
        this.sticks = [];
        this.tokens = [];
        
        this.mouseDown = false;
        this.mouseX = 0;
        this.mouseY = 0;
        this.rotationX = 0;
        this.rotationY = 0;
        
        console.log('Game3D constructor: calling init()');
        this.init();
        console.log('Game3D constructor: calling setupSocketListeners()');
        this.setupSocketListeners();
        console.log('Game3D constructor: calling setupUIListeners()');
        this.setupUIListeners();
        console.log('Game3D constructor: initialization complete');
    }
    
    init() {
        console.log('init(): Setting up Three.js and board');
        this.setupThreeJS();
        this.createBoard();
        this.animate();
    }
    
    setupThreeJS() {
        const container = document.getElementById('canvas-container');
        
        this.scene = new THREE.Scene();
        this.scene.background = new THREE.Color(0x0a0a0a);
        
        this.camera = new THREE.PerspectiveCamera(
            75,
            container.clientWidth / container.clientHeight,
            0.1,
            1000
        );
        this.camera.position.set(8, 8, 8);
        this.camera.lookAt(0, 0, 2);
        
        this.renderer = new THREE.WebGLRenderer({ antialias: true });
        this.renderer.setSize(container.clientWidth, container.clientHeight);
        this.renderer.shadowMap.enabled = true;
        container.appendChild(this.renderer.domElement);
        
        const ambientLight = new THREE.AmbientLight(0xffffff, 0.6);
        this.scene.add(ambientLight);
        
        const directionalLight = new THREE.DirectionalLight(0xffffff, 0.8);
        directionalLight.position.set(10, 10, 10);
        directionalLight.castShadow = true;
        directionalLight.shadow.mapSize.width = 2048;
        directionalLight.shadow.mapSize.height = 2048;
        this.scene.add(directionalLight);
        
        const pointLight = new THREE.PointLight(0x667eea, 0.5);
        pointLight.position.set(-10, 10, 5);
        this.scene.add(pointLight);
        
        window.addEventListener('resize', () => this.onWindowResize());
        this.renderer.domElement.addEventListener('mousedown', (e) => this.onMouseDown(e));
        this.renderer.domElement.addEventListener('mousemove', (e) => this.onMouseMove(e));
        this.renderer.domElement.addEventListener('mouseup', (e) => this.onMouseUp(e));
        this.renderer.domElement.addEventListener('wheel', (e) => this.onMouseWheel(e));
        this.renderer.domElement.addEventListener('click', (e) => this.onCanvasClick(e));
    }
    
    createBoard() {
        const boardGroup = new THREE.Group();
        
        const baseGeometry = new THREE.BoxGeometry(16, 1, 16);
        const baseMaterial = new THREE.MeshStandardMaterial({
            color: 0x1a1a2e,
            metalness: 0.3,
            roughness: 0.7
        });
        const base = new THREE.Mesh(baseGeometry, baseMaterial);
        base.position.y = -0.6;
        base.castShadow = true;
        base.receiveShadow = true;
        boardGroup.add(base);
        
        const raycaster = new THREE.Raycaster();
        this.raycaster = raycaster;
        
        for (let i = 0; i < 4; i++) {
            for (let j = 0; j < 4; j++) {
                const x = (i - 1.5) * 3;
                const z = (j - 1.5) * 3;
                
                const stick = this.createStick(x, z, i * 4 + j);
                stick.position.set(x, 0, z);
                boardGroup.add(stick);
                
                this.sticks.push({
                    mesh: stick,
                    index: i * 4 + j,
                    x: i,
                    z: j,
                    raycasterGroup: stick
                });
            }
        }
        
        this.scene.add(boardGroup);
        this.boardGroup = boardGroup;
    }
    
    createStick(x, z, index) {
        const group = new THREE.Group();
        
        const stickGeometry = new THREE.CylinderGeometry(0.4, 0.4, 5.5, 32);
        const stickMaterial = new THREE.MeshStandardMaterial({
            color: 0x8b7355,
            metalness: 0.2,
            roughness: 0.8
        });
        const stick = new THREE.Mesh(stickGeometry, stickMaterial);
        stick.position.y = 2.75;
        stick.castShadow = true;
        stick.receiveShadow = true;
        stick.userData = { type: 'stick', index: index };
        group.add(stick);
        
        const topRingGeometry = new THREE.TorusGeometry(0.42, 0.08, 16, 32);
        const topRingMaterial = new THREE.MeshStandardMaterial({
            color: 0xc0a080,
            metalness: 0.6,
            roughness: 0.4
        });
        const topRing = new THREE.Mesh(topRingGeometry, topRingMaterial);
        topRing.rotation.x = Math.PI / 2;
        topRing.position.y = 5.3;
        topRing.castShadow = true;
        group.add(topRing);
        
        return group;
    }
    
    createToken(color, positionInStick) {
        const torusGeometry = new THREE.TorusGeometry(0.35, 0.15, 16, 32);
        const tokenMaterial = new THREE.MeshStandardMaterial({
            color: color === 'red' ? 0xff4444 : 0x333333,
            metalness: 0.4,
            roughness: 0.3,
            emissive: color === 'red' ? 0x440000 : 0x000000,
            emissiveIntensity: 0.2
        });
        const token = new THREE.Mesh(torusGeometry, tokenMaterial);
        token.rotation.x = Math.PI / 2;
        token.castShadow = true;
        token.receiveShadow = true;
        token.userData = { type: 'token', color: color };
        
        return token;
    }
    
    updateBoard(board) {
        this.board = board;
        
        this.tokens.forEach(token => {
            this.scene.remove(token.mesh);
        });
        this.tokens = [];
        
        for (let stickIndex = 0; stickIndex < 16; stickIndex++) {
            const stick = this.sticks[stickIndex];
            const tokens = board[stickIndex];
            
            tokens.forEach((color, positionInStick) => {
                const token = this.createToken(color, positionInStick);
                
                const x = (stick.x - 1.5) * 3;
                const z = (stick.z - 1.5) * 3;
                const y = 0.5 + positionInStick * 1.0;
                
                token.position.set(x, y, z);
                this.scene.add(token);
                
                this.tokens.push({
                    mesh: token,
                    stickIndex: stickIndex,
                    positionInStick: positionInStick
                });
            });
        }
    }
    
    onCanvasClick(event) {
        if (!this.gameActive || this.playerColor !== this.currentPlayer) {
            return;
        }
        
        const rect = this.renderer.domElement.getBoundingClientRect();
        const mouse = new THREE.Vector2(
            ((event.clientX - rect.left) / rect.width) * 2 - 1,
            -((event.clientY - rect.top) / rect.height) * 2 + 1
        );
        
        this.raycaster.setFromCamera(mouse, this.camera);
        
        const stickMeshes = this.sticks.map(s => s.mesh.children[0]);
        const intersects = this.raycaster.intersectObjects(stickMeshes);
        
        if (intersects.length > 0) {
            const clickedStick = intersects[0].object;
            const stickIndex = clickedStick.userData.index;
            
            this.socket.emit('drop_token', { stick_index: stickIndex });
        }
    }
    
    onMouseDown(event) {
        this.mouseDown = true;
        this.mouseX = event.clientX;
        this.mouseY = event.clientY;
    }
    
    onMouseMove(event) {
        if (!this.mouseDown) return;
        
        const deltaMove = {
            x: event.clientX - this.mouseX,
            y: event.clientY - this.mouseY
        };
        
        this.rotationY += deltaMove.x * 0.01;
        this.rotationX += deltaMove.y * 0.01;
        
        this.rotationX = Math.max(-Math.PI / 2, Math.min(Math.PI / 2, this.rotationX));
        
        const radius = 15;
        this.camera.position.x = Math.sin(this.rotationY) * Math.cos(this.rotationX) * radius;
        this.camera.position.y = Math.sin(this.rotationX) * radius + 2;
        this.camera.position.z = Math.cos(this.rotationY) * Math.cos(this.rotationX) * radius;
        
        this.camera.lookAt(0, 1, 0);
        
        this.mouseX = event.clientX;
        this.mouseY = event.clientY;
    }
    
    onMouseUp(event) {
        this.mouseDown = false;
    }
    
    onMouseWheel(event) {
        event.preventDefault();
        
        const direction = this.camera.position.clone().normalize();
        const currentDist = this.camera.position.length();
        
        const newDist = currentDist + (event.deltaY > 0 ? 1 : -1);
        const clampedDist = Math.max(8, Math.min(25, newDist));
        
        this.camera.position.copy(direction.multiplyScalar(clampedDist));
        this.camera.lookAt(0, 1, 0);
    }
    
    onWindowResize() {
        const container = document.getElementById('canvas-container');
        const width = container.clientWidth;
        const height = container.clientHeight;
        
        this.camera.aspect = width / height;
        this.camera.updateProjectionMatrix();
        this.renderer.setSize(width, height);
    }
    
    animate() {
        requestAnimationFrame(() => this.animate());
        
        this.tokens.forEach(token => {
            token.mesh.rotation.x += 0.001;
            token.mesh.rotation.z += 0.002;
        });
        
        this.renderer.render(this.scene, this.camera);
    }
    
    setupSocketListeners() {
        this.socket.on('connect', () => {
            console.log('✅ Socket.IO connected successfully');
            console.log('Transport:', this.socket.io.engine.transport.name);
            document.getElementById('status').textContent = 'Connected. Create or join a game.';
        });

        this.socket.on('connect_error', (error) => {
            console.error('❌ Socket.IO connection error:', error);
            document.getElementById('status').textContent = 'Connection error. Attempting to reconnect...';
        });

        this.socket.on('disconnect', (reason) => {
            console.log('⚠️ Socket.IO disconnected. Reason:', reason);
            document.getElementById('status').textContent = 'Disconnected. Attempting to reconnect...';
        });

        this.socket.on('error', (error) => {
            console.error('❌ Socket.IO error:', error);
        });
        
        this.socket.on('connected', (data) => {
            console.log('Connected:', data);
            document.getElementById('status').textContent = 'Connected. Create or join a game.';
        });
        
        this.socket.on('game_created', (data) => {
            console.log('🎮 Received game_created event:', data);
            this.gameId = data.game_id;
            this.playerColor = data.color;
            
            const gameIdInput = document.getElementById('game-id-display');
            const createModal = document.getElementById('create-modal');
            
            if (gameIdInput) {
                gameIdInput.value = data.game_id;
                console.log('✅ Set game ID to:', data.game_id);
            } else {
                console.error('❌ game-id-display element not found!');
            }
            
            if (createModal) {
                createModal.classList.add('active');
                console.log('✅ Opened create modal');
            } else {
                console.error('❌ create-modal element not found!');
            }
            
            const statusEl = document.getElementById('status');
            if (statusEl) {
                statusEl.textContent = 'Waiting for opponent...';
            }
            
            this.updatePlayerInfo();
            console.log('Game created event fully processed');
        });
        
        this.socket.on('game_joined', (data) => {
            this.gameId = data.game_id;
            this.playerColor = data.color;
            console.log('Game joined:', data);
            
            document.getElementById('join-modal').classList.remove('active');
            document.getElementById('status').textContent = 'Waiting for opponent...';
            
            this.updatePlayerInfo();
        });
        
        this.socket.on('game_started', (data) => {
            console.log('Game started:', data);
            this.gameActive = true;
            this.currentPlayer = data.current_player;
            
            this.updateBoard(data.board);
            this.updateTokens(data.red_tokens, data.black_tokens);
            document.getElementById('status').textContent = `Your color: ${this.playerColor}`;
            document.getElementById('game-over-modal').classList.remove('active');
            document.getElementById('reset-game-btn').classList.add('hidden');
            
            this.updatePlayerInfo();
        });
        
        this.socket.on('board_updated', (data) => {
            console.log('Board updated:', data);
            this.currentPlayer = data.current_player;
            
            this.updateBoard(data.board);
            this.updateTokens(data.red_tokens, data.black_tokens);
            
            const isMyTurn = this.playerColor === data.current_player;
            document.getElementById('status').textContent = isMyTurn ? 'Your turn!' : 'Opponent turn';
            
            this.updatePlayerInfo();
        });
        
        this.socket.on('game_over', (data) => {
            console.log('Game over:', data);
            this.gameActive = false;
            
            const messageEl = document.getElementById('game-over-message');
            if (data.winner === 'draw') {
                messageEl.textContent = "It's a Draw!";
            } else if (data.winner === this.playerColor) {
                messageEl.textContent = '🎉 You Won!';
            } else {
                messageEl.textContent = '😢 You Lost!';
            }
            
            document.getElementById('game-over-modal').classList.add('active');
            document.getElementById('reset-game-btn').classList.remove('hidden');
        });
        
        this.socket.on('error', (data) => {
            console.error('Error:', data);
            alert('Error: ' + data.message);
        });
        
        this.socket.on('opponent_disconnected', () => {
            console.log('Opponent disconnected');
            this.gameActive = false;
            alert('Opponent disconnected. Game ended.');
        });
    }
    
    setupUIListeners() {
        console.log('Setting up UI listeners...');
        
        const createGameBtn = document.getElementById('create-game-btn');
        console.log('Create Game button found:', !!createGameBtn);
        
        if (createGameBtn) {
            createGameBtn.addEventListener('click', () => {
                console.log('Create Game button clicked!');
                if (!this.socket.connected) {
                    document.getElementById('status').textContent = 'Not connected. Please wait for reconnection.';
                    return;
                }
                this.socket.emit('create_game');
            });
        } else {
            console.error('Create Game button not found!');
        }
        
        const joinGameBtn = document.getElementById('join-game-btn');
        if (joinGameBtn) {
            joinGameBtn.addEventListener('click', () => {
                console.log('Join Game button clicked!');
                document.getElementById('join-modal').classList.add('active');
            });
        }
        
        const submitJoinBtn = document.getElementById('submit-join-btn');
        if (submitJoinBtn) {
            submitJoinBtn.addEventListener('click', () => {
                const gameId = document.getElementById('join-game-id').value;
                console.log('Join submitted with game ID:', gameId);
                if (gameId.trim()) {
                    if (!this.socket.connected) {
                        document.getElementById('status').textContent = 'Not connected. Please wait for reconnection.';
                        return;
                    }
                    this.socket.emit('join_game', { game_id: gameId });
                }
            });
        }
        
        const closeCreateModalBtn = document.getElementById('close-create-modal-btn');
        if (closeCreateModalBtn) {
            closeCreateModalBtn.addEventListener('click', () => {
                document.getElementById('create-modal').classList.remove('active');
            });
        }
        
        const closeJoinModalBtn = document.getElementById('close-join-modal-btn');
        if (closeJoinModalBtn) {
            closeJoinModalBtn.addEventListener('click', () => {
                document.getElementById('join-modal').classList.remove('active');
            });
        }
        
        const copyGameIdBtn = document.getElementById('copy-game-id-btn');
        if (copyGameIdBtn) {
            copyGameIdBtn.addEventListener('click', () => {
                const gameId = document.getElementById('game-id-display').value;
                navigator.clipboard.writeText(gameId).then(() => {
                    alert('Game ID copied to clipboard!');
                });
            });
        }
        
        const playAgainBtn = document.getElementById('play-again-btn');
        if (playAgainBtn) {
            playAgainBtn.addEventListener('click', () => {
                document.getElementById('game-over-modal').classList.remove('active');
                this.socket.emit('reset_game');
            });
        }
        
        const resetGameBtn = document.getElementById('reset-game-btn');
        if (resetGameBtn) {
            resetGameBtn.addEventListener('click', () => {
                this.socket.emit('reset_game');
            });
        }
        
        console.log('UI listeners setup complete');
    }
    
    updatePlayerInfo() {
        const redStatus = this.playerColor === 'red' ? 'You' : 'Opponent';
        const blackStatus = this.playerColor === 'black' ? 'You' : 'Opponent';
        
        document.getElementById('red-player').textContent = `Red: ${redStatus}`;
        document.getElementById('black-player').textContent = `Black: ${blackStatus}`;
    }
    
    updateTokens(redTokens, blackTokens) {
        document.getElementById('red-tokens').textContent = redTokens;
        document.getElementById('black-tokens').textContent = blackTokens;
    }
}
