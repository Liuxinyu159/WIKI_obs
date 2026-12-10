---
title: "Java 单源BFS与多源BFS 解题思路模板与高频陷阱"
type: raw
source_type: antigravity-capture
source_machine: "DESKTOP-4VF7GT4"
source_project: "algorithm-notes"
source_files: []
captured: 2026-12-10
tags:
  - antigravity
  - java
  - algorithm
  - bfs
  - 刷题
---

# Java 单源 BFS 与多源 BFS 解题思路、模板与高频陷阱

## 一、核心区分：单源 BFS vs 多源 BFS vs 多次单源 BFS

| 类型 | 典型题目 | 初始队列状态 | 语义本质 |
| :--- | :--- | :--- | :--- |
| **单源 BFS（网格 / 状态图）** | 迷宫最短路、打开转盘锁、单词接龙 | 将**单个起点**入队并立即标记 `visited` | 求无权图中从单个起点到目标状态的最短路径 / 最少步数 |
| **多源 BFS（求最近源点距离）** | 腐烂的橘子、01 矩阵、地图分析 | 在 BFS 开始前，将**所有源点一次性全部**入队并标记 `visited` | 等价于引入一个虚拟「超级源点」连向所有源点，一次 BFS 即可求得每个点到**最近源点**的最短距离 $\min_i \text{dist}(p, s_i)$ |
| **多次单源 BFS（求距离总和）** | 最小距离和（如离建筑物最近的距离） | 对**每个源点分别跑 1 次单源 BFS** | 求每个点到**所有源点**的最短距离总和 $\sum_i \text{dist}(p, s_i)$，不能混在一次多源 BFS 里算 |

---

## 二、Java 常用数据结构选型

| 数据结构 | 网格类题目 | 状态图类题目（转盘锁 / 单词接龙） | 关键说明 |
| :--- | :--- | :--- | :--- |
| **队列 `Queue`** | `Queue<int[]> q = new ArrayDeque<>();` | `Queue<String> q = new ArrayDeque<>();` | Java 刷题首选 **`ArrayDeque`**（连续数组实现，比 `LinkedList` 更快且无节点对象开销；注意不支持存放 `null`） |
| **访问去重 `visited`** | `boolean[][] visited = new boolean[m][n];`<br>或用 `dist[][]`（初始化 `-1`）/ 原地改值代替 | `Set<String> visited = new HashSet<>();` | 防止走回头路死循环及同一节点重复入队；转盘锁可直接把 `deadends` 预先放入 `visited` |
| **方向数组 `dirs`** | `int[][] dirs = {{-1,0},{1,0},{0,-1},{0,1}};` | 自定义状态转移（如各位 `±1`、替换 `'a'..'z'`） | 四方向依次为上、下、左、右；八方向再补 4 个对角偏移量 |
| **距离表 `dist`** | `int[][] dist = new int[m][n];` | 通常仅用局部变量 `step` | 需输出整张距离图（01 矩阵）或累加距离和时，`dist[r][c] == -1` 可兼作 `!visited[r][c]` |

---

## 三、Java 标准代码模板

### 模板 1：单源 BFS（网格按层遍历）
适用于：迷宫最短路等求单一目标最短步数问题。

```java
int bfsGrid(int[][] grid, int sr, int sc, int tr, int tc) {
    int m = grid.length, n = grid[0].length;
    if (sr == tr && sc == tc) return 0; // 开局特判：起点即终点

    int[][] dirs = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};
    Queue<int[]> q = new ArrayDeque<>();
    boolean[][] visited = new boolean[m][n];

    q.offer(new int[]{sr, sc});
    visited[sr][sc] = true; // 源点入队前/时立刻标记

    int step = 0;
    while (!q.isEmpty()) {
        int size = q.size(); // 必须提前锁定当前层节点数
        for (int i = 0; i < size; i++) {
            int[] cur = q.poll();
            int r = cur[0], c = cur[1];
            if (r == tr && c == tc) return step;

            for (int[] d : dirs) {
                int nr = r + d[0], nc = c + d[1];
                if (nr < 0 || nr >= m || nc < 0 || nc >= n) continue; // 先判越界
                if (visited[nr][nc] || grid[nr][nc] == 1) continue;   // 再判访问与障碍

                visited[nr][nc] = true; // 关键：入队前立即标记！
                q.offer(new int[]{nr, nc});
            }
        }
        step++; // 整层扩展完再递增
    }
    return -1;
}
```

### 模板 2：单源 BFS（状态图按层遍历，如打开转盘锁 / 单词接龙）
```java
int bfsState(String start, String target, Set<String> deadOrDict) {
    if (start.equals(target)) return 0;
    if (deadOrDict.contains(start)) return -1; // 如转盘锁：起点本身是死亡数字

    Queue<String> q = new ArrayDeque<>();
    Set<String> visited = new HashSet<>(deadOrDict); // 合并障碍与已访问集合
    q.offer(start);
    visited.add(start);

    int step = 0; // 注意：单词接龙求序列长度（点数）时从 1 开始
    while (!q.isEmpty()) {
        int size = q.size();
        for (int i = 0; i < size; i++) {
            String cur = q.poll();
            if (cur.equals(target)) return step;

            for (String next : getNeighbors(cur)) {
                if (visited.contains(next)) continue;
                visited.add(next); // 入队前立即标记
                q.offer(next);
            }
        }
        step++;
    }
    return -1;
}
```

### 模板 3：多源 BFS（一次性入队所有源点）
适用于：01 矩阵、地图分析、腐烂的橘子。

```java
// 写法 A：用 dist[][] 记录精确距离（推荐用于 01 矩阵 / 地图分析，天然避免最后一层多加 1）
int[][] multiSourceBfsDist(int[][] grid) {
    int m = grid.length, n = grid[0].length;
    int[][] dist = new int[m][n];
    Queue<int[]> q = new ArrayDeque<>();

    for (int r = 0; r < m; r++) {
        Arrays.fill(dist[r], -1); // -1 表示未访问
        for (int c = 0; c < n; c++) {
            if (grid[r][c] == 0) { // 所有源点一次性入队
                dist[r][c] = 0;
                q.offer(new int[]{r, c});
            }
        }
    }

    int[][] dirs = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};
    while (!q.isEmpty()) {
        int[] cur = q.poll();
        int r = cur[0], c = cur[1];
        for (int[] d : dirs) {
            int nr = r + d[0], nc = c + d[1];
            if (nr < 0 || nr >= m || nc < 0 || nc >= n) continue;
            if (dist[nr][nc] != -1) continue; // 已访问过直接跳过
            dist[nr][nc] = dist[r][c] + 1;    // 入队即写距离（兼标记 visited）
            q.offer(new int[]{nr, nc});
        }
    }
    return dist;
}

// 写法 B：按层遍历 + fresh 守卫（腐烂的橘子最直观）
int orangesRotting(int[][] grid) {
    int m = grid.length, n = grid[0].length;
    Queue<int[]> q = new ArrayDeque<>();
    int fresh = 0;
    for (int r = 0; r < m; r++) {
        for (int c = 0; c < n; c++) {
            if (grid[r][c] == 2) q.offer(new int[]{r, c});
            else if (grid[r][c] == 1) fresh++;
        }
    }
    if (fresh == 0) return 0; // 开局特判：无新鲜橘子

    int[][] dirs = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};
    int minutes = 0;
    while (!q.isEmpty() && fresh > 0) { // 加 fresh > 0 防止最后一层多加 1 分钟
        int size = q.size();
        for (int i = 0; i < size; i++) {
            int[] cur = q.poll();
            for (int[] d : dirs) {
                int nr = cur[0] + d[0], nc = cur[1] + d[1];
                if (nr < 0 || nr >= m || nc < 0 || nc >= n || grid[nr][nc] != 1) continue;
                grid[nr][nc] = 2; // 入队前原地标记腐烂
                fresh--;
                q.offer(new int[]{nr, nc});
            }
        }
        minutes++;
    }
    return fresh == 0 ? minutes : -1;
}
```

### 模板 4：多次单源 BFS（最小距离和 / 离建筑物最近的距离）
```java
// 核心思路：对每个源点（如建筑 grid[r][c] == 1）单独跑一次单源 BFS
// 累加 distSum[nr][nc] += step，同时记录 reachCount[nr][nc]++
// 最终遍历所有空地，仅在 reachCount[r][c] == totalBuildings 时取 min(distSum[r][c])
```

---

## 四、边界条件设定清单

1. **开局特判**：
   - 起点即终点（如转盘锁 `target.equals("0000")` 返回 `0`）；
   - 起点本身不可达（如转盘锁 `"0000"` 在 `deadends` 中返回 `-1`）；
   - 终点不存在于词典（如单词接龙 `endWord` 不在 `wordList` 中直接返回 `0`）；
   - 多源退化极端图：腐烂橘子 `fresh == 0` 返回 `0`；地图分析全海洋（`q.isEmpty()`）或全陆地（`q.size() == m * n`）直接返回 `-1`。
2. **边数 vs 点数**：
   - 求步数 / 耗时（迷宫、转盘锁、腐烂橘子）→ `step` 初始为 `0`；
   - 求路径节点数 / 转换序列长度（单词接龙）→ `step` 初始为 `1`。
3. **判断顺序**：
   - 必须先判越界 `nr < 0 || nr >= m || nc < 0 || nc >= n`，再访问 `visited[nr][nc]` 或 `grid[nr][nc]`，避免 `ArrayIndexOutOfBoundsException`。

---

## 五、高频陷阱与避坑清单

1. **陷阱 1：出队时才标记 `visited`（最常见 TLE / MLE）**
   - ❌ 在 `q.poll()` 之后标记 `visited[r][c] = true`，会导致同层多个节点重复把同一邻居入队，队列指数级膨胀。
   - ✅ **必须在 `q.offer(...)` 入队前立刻标记**，源点初始化入队时也同步标记。
2. **陷阱 2：`for (int i = 0; i < q.size(); i++)` 动态读取队列大小**
   - 循环体中持续 `offer` 会改变 `q.size()`，按层边界彻底错乱。必须先用 `int size = q.size();` 锁定。
3. **陷阱 3：按层遍历最后一层 `step` 多加了 1**
   - 最后一层节点出队后无新节点扩散，但循环末尾仍执行 `step++`。
   - ✅ 规避三选一：① `step` 初始 `-1`、每层开头 `step++`（地图分析）；② `while (!q.isEmpty() && fresh > 0)`（腐烂橘子）；③ 直接用 `dist[nr][nc] = dist[r][c] + 1`。
4. **陷阱 4：混淆「最近距离（`min`）」与「距离总和（`sum`）」**
   - 1 次多源 BFS 只能算到**最近**源点的距离；求到**所有**源点距离和必须跑多次单源 BFS，并用 `reachCount == totalSources` 过滤无法连通全部源点的空地。
5. **陷阱 5：单词接龙暴力两两比对超时**
   - ❌ 每次扫整个 `wordList` 找相差 1 字母的词（$O(N^2 L)$）。
   - ✅ 转为 `char[]`，逐位替换 `'a' ~ 'z'` 并在 `HashSet` 中 $O(1)$ 查询，命中后 `dict.remove(next)` 顺手去重（$O(26 \cdot N \cdot L^2)$）。
6. **陷阱 6：多轮 BFS 误改原图或未重置 `visited`**
   - 单次 BFS 可原地修改 `grid` 省空间，但多轮 BFS（如最小距离和）绝不能破坏原图，且每轮必须新建 `visited`（或用时间戳数组 `visited[r][c] == roundId`）。
