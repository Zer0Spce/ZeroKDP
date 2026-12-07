"""Deterministic, independently checked puzzle engines."""
from random import Random
from string import ascii_uppercase

DIRECTIONS = [(r,c) for r in (-1,0,1) for c in (-1,0,1) if r or c]

def occurrences(grid, word):
    n = len(grid)
    found = set()
    for r in range(n):
        for c in range(n):
            if grid[r][c]!=word[0]:continue
            for dr,dc in DIRECTIONS:
                if not (0<=r+(len(word)-1)*dr<n and 0<=c+(len(word)-1)*dc<n):continue
                cells = tuple((r+i*dr,c+i*dc) for i in range(len(word)))
                if all(grid[a][b]==letter for (a,b),letter in zip(cells,word)):
                    found.add(min(cells, cells[::-1]))
    return found

def word_search(words, rng, size=15):
    words = sorted(set(words), key=lambda w:(-len(w),w))
    if not words or any(not w.isascii() or not w.isalpha() or not 3<=len(w)<=size or w!=w.upper() for w in words):
        raise ValueError("Words must contain 3–15 uppercase A–Z letters.")
    for _ in range(40):
        grid = [['']*size for _ in range(size)]
        paths = {}
        for word in words:
            choices = [(r,c,dr,dc) for r in range(size) for c in range(size) for dr,dc in DIRECTIONS
                       if 0<=r+(len(word)-1)*dr<size and 0<=c+(len(word)-1)*dc<size]
            rng.shuffle(choices)
            for r,c,dr,dc in choices:
                cells = tuple((r+i*dr,c+i*dc) for i in range(len(word)))
                if all(grid[a][b] in ('',letter) for (a,b),letter in zip(cells,word)):
                    for (a,b),letter in zip(cells,word): grid[a][b] = letter
                    paths[word] = cells
                    break
            else: break
        if len(paths)!=len(words): continue
        for _ in range(12):
            filled = [[letter or rng.choice(ascii_uppercase) for letter in row] for row in grid]
            if all(occurrences(filled,w)=={min(path,path[::-1])} for w,path in paths.items()):
                return filled,paths
    raise ValueError("Could not place words uniquely; try a different word bank.")

def sample_word_bank(bank,rng,count=10):
    """Select words without containment/reverse containment or reverse duplicates."""
    candidates=list(dict.fromkeys(w.strip().upper() for w in bank))
    for _ in range(60):
        rng.shuffle(candidates);selected=[]
        for w in candidates:
            if any(w in v or w in v[::-1] or v in w or v in w[::-1] for v in selected):continue
            selected.append(w)
            if len(selected)==count:return selected
    raise ValueError("Word bank needs more distinct words without overlapping spellings.")

def word_search_from_bank(bank,rng,count=10):
    for _ in range(12):
        words=sample_word_bank(bank,rng,count)
        try:return word_search(words,rng)
        except ValueError:continue
    raise ValueError("Could not create a uniquely solvable word search from this word bank.")

def sudoku_solutions(grid, limit=2):
    board = [row[:] for row in grid]
    if len(board)!=9 or any(len(row)!=9 for row in board):
        return 0
    rows = [set() for _ in range(9)]
    cols = [set() for _ in range(9)]
    boxes = [set() for _ in range(9)]
    digits = set(range(1,10))
    for r in range(9):
        for c in range(9):
            v = board[r][c]
            b = r//3*3+c//3
            if v:
                if v not in digits or v in rows[r] or v in cols[c] or v in boxes[b]: return 0
                rows[r].add(v); cols[c].add(v); boxes[b].add(v)
    def solve():
        best = None
        for r in range(9):
            for c in range(9):
                if board[r][c]: continue
                b = r//3*3+c//3
                opts = digits-rows[r]-cols[c]-boxes[b]
                if not opts: return 0
                if best is None or len(opts)<len(best[3]): best=(r,c,b,opts)
        if best is None: return 1
        r,c,b,opts = best
        total=0
        for v in sorted(opts):
            board[r][c]=v; rows[r].add(v); cols[c].add(v); boxes[b].add(v)
            total+=solve()
            board[r][c]=0; rows[r].remove(v); cols[c].remove(v); boxes[b].remove(v)
            if total>=limit: break
        return total
    return solve()

def sudoku(rng, clues=40):
    if not 30<=clues<=55: raise ValueError("Choose 30–55 clues.")
    for _ in range(15):
        # Randomized solved grid with independent row/column permutations.
        digits = rng.sample(range(1,10),9)
        rows = [3*b+r for b in rng.sample(range(3),3) for r in rng.sample(range(3),3)]
        cols = [3*b+c for b in rng.sample(range(3),3) for c in rng.sample(range(3),3)]
        solution = [[digits[(3*r+r//3+c)%9] for c in cols] for r in rows]
        board = [row[:] for row in solution]
        cells = rng.sample(range(81),81)
        remaining=81
        for cell in cells:
            if remaining==clues: return board,solution
            r,c=divmod(cell,9); v=board[r][c]; board[r][c]=0
            if sudoku_solutions(board)==1: remaining-=1
            else: board[r][c]=v
        if remaining==clues: return board,solution
    raise ValueError("Could not create Sudoku with requested clue count.")

def maze(rng, n=14):
    if not 4<=n<=25: raise ValueError("Maze size outside supported range.")
    start=(0,0); end=(n-1,n-1)
    visited={start}; stack=[start]; parent={}; passages=set()
    while stack:
        r,c=stack[-1]
        options=[(r+dr,c+dc) for dr,dc in ((-1,0),(1,0),(0,-1),(0,1))
                 if 0<=r+dr<n and 0<=c+dc<n and (r+dr,c+dc) not in visited]
        if not options: stack.pop(); continue
        nxt=rng.choice(options); parent[nxt]=(r,c)
        passages.add(frozenset(((r,c),nxt))); visited.add(nxt); stack.append(nxt)
    path=[end]
    while path[-1]!=start: path.append(parent[path[-1]])
    return passages,path[::-1]
