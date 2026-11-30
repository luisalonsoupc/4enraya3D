# 4enraya3D - Game Rules & Strategy Guide

## 🎮 Basic Rules

### Board Setup
- **16 vertical sticks** arranged in a 4×4 matrix
- **Each stick holds up to 4 tokens** (height)
- **Starting position**: Empty board

### Token Mechanics
- **Ring-shaped tokens** that stack vertically
- **Two players**: Red (Player 1) and Black (Player 2)
- **Turn order**: Players alternate turns
- **Action**: Drop one token per turn into any available stick
- **Token count**: Each player has 32 tokens total

### Game Flow
1. **Setup**: Player 1 (Red) goes first
2. **Turns**: Players alternate dropping tokens
3. **Movement**: Can only drop tokens into sticks (downward gravity)
4. **Win Condition**: Get 4 of your tokens in a line OR all tokens used

## 🏆 Winning Conditions

A player wins by aligning **4 tokens in a row** in ANY of these directions:

### 2D Alignments (Same Height Level)

#### Horizontal (X-axis)
```
Stick grid (top view):
[ R ][ R ][ R ][ R ]  ← WIN! (4 in a row horizontally)
[ B ][ B ][ B ][ E ]
[ E ][ E ][ E ][ E ]
[ E ][ E ][ E ][ E ]
```

#### Horizontal (Z-axis)
```
Stick grid (top view):
[ R ][ B ][ E ][ E ]
[ R ][ B ][ E ][ E ]
[ R ][ B ][ E ][ E ]
[ R ][ E ][ E ][ E ]  ← WIN! (4 in a row depth-wise)
```

#### Diagonal (XZ-plane)
```
Stick grid (top view):
[ R ][ B ][ B ][ B ]
[ B ][ R ][ B ][ B ]
[ B ][ B ][ R ][ B ]
[ B ][ B ][ B ][ R ]  ← WIN! (4 diagonal)
```

### 3D Alignments (Different Heights)

#### Vertical (Y-axis / Height)
```
Single stick side view:
[ R ] ← Height 4
[ R ] ← Height 3
[ R ] ← Height 2
[ R ] ← Height 1  ← WIN! (4 same position, different heights)
```

#### 3D Diagonal
```
Multiple directions possible:
- Rising/falling while moving forward
- Rising/falling while moving sideways
- Rising/falling while moving diagonally

All 13 possible 3D diagonal directions:
(±1,±1,0), (±1,-1,0), (±1,0,±1), (±1,0,-1), (0,±1,±1), (0,±1,-1)
(±1,±1,±1), (±1,±1,-1), (±1,-1,±1), (±1,-1,-1)
```

## 🎯 Strategic Tips

### Beginner Tips
1. **Spread tokens** - Don't put all tokens in same stick
2. **Watch opponent** - Block their 3-in-a-row formations
3. **Build height** - Use vertical stacking to create threats
4. **Center control** - Middle sticks offer more alignment options

### Intermediate Tips
1. **Create dual threats** - Set up multiple winning paths
2. **Force decisions** - Create situations where opponent must block
3. **Use heights** - Vertical wins are harder to spot
4. **Plan 3-moves ahead** - Think about your opponent's response

### Advanced Tips
1. **3D diagonals** - Mastering 3D space gives huge advantage
2. **Stack patterns** - Create complex overlapping threats
3. **Resource management** - You have only 32 tokens (16 moves)
4. **Zugzwang** - Force opponent into no-win situations

## 📊 Game Statistics

| Property | Value |
|----------|-------|
| **Board Size** | 4×4×4 (64 positions) |
| **Winning Requirement** | 4 in a line |
| **Possible Alignments** | 76 total lines |
| **Tokens per Player** | 32 |
| **Max Game Length** | 64 turns (32 turns each) |
| **Draw Possibility** | Yes, if no one gets 4-in-a-line |

### Number of Winning Lines by Type

| Type | Count |
|------|-------|
| Horizontal (same level) | 16 |
| Vertical (single stick) | 4 |
| Diagonal 2D (XZ plane) | 8 |
| 3D Diagonals | 48 |
| **Total** | **76** |

## 🎲 Probability & Complexity

- **Opening moves**: 16 possible first moves
- **Game tree complexity**: Estimates ~10^18 unique game states
- **Average game length**: 25-40 turns
- **Draw probability**: ~15-20% with optimal play

## 🧠 Advanced Concepts

### Parity
- With 32 tokens per player (even), Red always makes last move
- Last move advantage can be significant

### Threat Analysis
Count your formation threats:
- 1-threat: Can form line in 3+ moves
- 2-threat: Can form line in 2 moves  
- 3-threat: Can form line in 1 move (must block!)
- 4-threat: Winning position (you won!)

### Dead Spots
Some positions become less valuable as game progresses:
- Corners (fewer alignment options)
- Outer edges (fewer alignment options)
- Center positions (most flexible)

## 🎮 AI Strategy (Future Feature)

Planned AI difficulties:

| Level | Strategy |
|-------|----------|
| **Easy** | Random legal moves |
| **Medium** | Blocks opponent threats, makes random otherwise |
| **Hard** | Minimax algorithm with look-ahead |
| **Expert** | Alpha-beta pruning + heuristics |

## 📋 Game Variants

### Future Variants (not yet implemented)

**Speed Mode**
- 60 seconds per turn limit
- Tokens limited to 16 per player

**Chaos Mode**
- Random token spawns
- Special power-ups

**Survival Mode**
- Play until 10 wins
- Leaderboard tracking

**Tournament Mode**
- Best-of-3 or Best-of-5 series
- Ranking system

## 🔍 Common Mistakes

### Beginner Mistakes
1. ❌ Ignoring opponent's threats
2. ❌ Playing too passive
3. ❌ Wasting tokens in center too early
4. ❌ Not using height advantage

### Intermediate Mistakes
1. ❌ Over-committing to one strategy
2. ❌ Ignoring 3D alignments
3. ❌ Poor token management
4. ❌ Predictable patterns

## 🏅 Achievements (Future)

Planned achievement system:

- **Victory** - Win your first game
- **Strategist** - Win with perfect play analysis
- **High Flyer** - Win with vertical alignment
- **3D Master** - Win with 3D diagonal
- **Defender** - Block 10 opponent threats
- **Quick Thinker** - Win in under 20 moves
- **Marathon** - Play full 64-move game
- **Perfect Defense** - Win with minimal tokens used

## 🎓 Learning Path

### For Beginners
1. Play 5 games to learn controls
2. Focus on simple horizontal/vertical wins
3. Practice blocking opponent moves
4. Understand token stacking

### For Intermediate Players
1. Learn all 76 winning lines
2. Practice 3D diagonal spotting
3. Develop threat recognition
4. Study opening positions

### For Advanced Players
1. Master endgame calculations
2. Learn parity-based strategies
3. Study famous games
4. Compete in tournaments

## 📚 Resources

### Recommended Reading
- "Connect Four" variations studies
- Combinatorial game theory basics
- 3D chess strategy concepts
- Threat-based analysis methods

### Community
- Join 4enraya3D community forums (future)
- Share game replays
- Discuss strategies
- Participate in tournaments

## 🎯 Competitive Play

### Rating System (Future)
- **Casual**: 1000-1500 Elo
- **Intermediate**: 1500-1800 Elo
- **Advanced**: 1800-2000 Elo
- **Expert**: 2000+ Elo

### Ranked Matches
- Win/loss affects rating
- Monthly leaderboards
- Seasonal rankings
- Tournament invitations

---

**Master the game, dominate the board! 🏆**

For questions about rules, check the community forums or create an issue on GitHub.
