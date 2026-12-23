/*
 * 範例 C 語言 BFS 與 DFS 迷宮搜尋程式
 * （拿到隊友的 C 語言程式後，可直接替換此檔，或請隊友依下列標準格式印出結果）
 *
 * 編譯方式（MinGW / GCC）：
 *   gcc -O2 -Wall demo/demo_bfs_dfs.c -o demo/bfs_dfs.exe
 *
 * 執行方式：
 *   demo/bfs_dfs.exe demo/sample_map.txt > demo/sample_result.txt
 *
 * 資料結構設計（呼應課堂投影片）：
 *   - BFS：使用 佇列 (Queue, FIFO) 分層探索，保證在無權重網格中找到最短路徑。
 *   - DFS：使用 堆疊 (Stack, LIFO) 深入探索再回溯，不保證最短路徑。
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define MAX_R 200
#define MAX_C 200
#define MAX_NODES (MAX_R * MAX_C)

typedef struct {
    int r;
    int c;
} Point;

static int rows = 0, cols = 0;
static int grid[MAX_R][MAX_C]; /* 0: 通路, 1: 牆壁 */
static Point startPt = {-1, -1};
static Point endPt   = {-1, -1};

/* 佇列結構 (BFS) */
static Point queueArr[MAX_NODES];
static int qFront = 0, qRear = 0;

static void initQueue(void) { qFront = 0; qRear = 0; }
static int  isQueueEmpty(void) { return qFront >= qRear; }
static void enqueue(Point p) { queueArr[qRear++] = p; }
static Point dequeue(void) { return queueArr[qFront++]; }

/* 堆疊結構 (DFS) */
static Point stackArr[MAX_NODES];
static int top = -1;

static void initStack(void) { top = -1; }
static int  isStackEmpty(void) { return top == -1; }
static void push(Point p) { stackArr[++top] = p; }
static Point pop(void) { return stackArr[top--]; }

/* 讀取地圖（支援 0/1/S/E、./#/S/E、0/1/2/3） */
static int loadMap(const char *filepath) {
    FILE *fp = fopen(filepath, "r");
    if (!fp) {
        fprintf(stderr, "錯誤：無法開啟地圖檔 %s\n", filepath);
        return 0;
    }

    if (fscanf(fp, "%d %d", &rows, &cols) != 2) {
        fprintf(stderr, "錯誤：地圖第一行必須是 ROWS COLS\n");
        fclose(fp);
        return 0;
    }

    char token[16];
    for (int r = 0; r < rows; r++) {
        for (int c = 0; c < cols; c++) {
            if (fscanf(fp, "%15s", token) != 1) {
                fprintf(stderr, "錯誤：地圖資料不完整（第 %d 列第 %d 欄）\n", r, c);
                fclose(fp);
                return 0;
            }
            char ch = token[0];
            if (ch == '1' || ch == '#') {
                grid[r][c] = 1;
            } else if (ch == 'S' || ch == 's' || ch == '2') {
                grid[r][c] = 0;
                startPt.r = r;
                startPt.c = c;
            } else if (ch == 'E' || ch == 'e' || ch == 'G' || ch == 'g' || ch == '3') {
                grid[r][c] = 0;
                endPt.r = r;
                endPt.c = c;
            } else {
                grid[r][c] = 0;
            }
        }
    }
    fclose(fp);

    if (startPt.r < 0 || endPt.r < 0) {
        fprintf(stderr, "錯誤：地圖中找不到起點 (S/2) 或終點 (E/3)\n");
        return 0;
    }
    return 1;
}

static void printPoints(const char *label, const Point *pts, int count) {
    printf("%s:", label);
    for (int i = 0; i < count; i++) {
        printf(" (%d,%d)", pts[i].r, pts[i].c);
    }
    printf("\n");
}

static int reconstructPath(Point parent[MAX_R][MAX_C], Point *outPath) {
    Point rev[MAX_NODES];
    int len = 0;
    Point cur = endPt;
    while (cur.r != -1 && cur.c != -1) {
        rev[len++] = cur;
        if (cur.r == startPt.r && cur.c == startPt.c) {
            break;
        }
        cur = parent[cur.r][cur.c];
    }
    if (len == 0 || rev[len - 1].r != startPt.r || rev[len - 1].c != startPt.c) {
        return 0;
    }
    for (int i = 0; i < len; i++) {
        outPath[i] = rev[len - 1 - i];
    }
    return len;
}

static void runBFS(void) {
    static int visited[MAX_R][MAX_C];
    static Point parent[MAX_R][MAX_C];
    static Point visitOrder[MAX_NODES];
    static Point path[MAX_NODES];

    memset(visited, 0, sizeof(visited));
    for (int r = 0; r < rows; r++) {
        for (int c = 0; c < cols; c++) {
            parent[r][c].r = -1;
            parent[r][c].c = -1;
        }
    }

    initQueue();
    enqueue(startPt);
    visited[startPt.r][startPt.c] = 1;

    int visitCount = 0;
    int found = 0;
    const int dr[4] = {-1, 1, 0, 0}; /* 上、下、左、右 */
    const int dc[4] = {0, 0, -1, 1};

    while (!isQueueEmpty()) {
        Point cur = dequeue();
        visitOrder[visitCount++] = cur;

        if (cur.r == endPt.r && cur.c == endPt.c) {
            found = 1;
            break;
        }

        for (int d = 0; d < 4; d++) {
            int nr = cur.r + dr[d];
            int nc = cur.c + dc[d];
            if (nr >= 0 && nr < rows && nc >= 0 && nc < cols &&
                grid[nr][nc] == 0 && !visited[nr][nc]) {
                visited[nr][nc] = 1;
                parent[nr][nc] = cur;
                Point nxt = {nr, nc};
                enqueue(nxt);
            }
        }
    }

    int pathNodes = found ? reconstructPath(parent, path) : 0;
    int pathSteps = pathNodes > 0 ? pathNodes - 1 : 0;

    printPoints("BFS_VISITED", visitOrder, visitCount);
    printPoints("BFS_PATH", path, pathNodes);
    printf("BFS_VISITED_COUNT: %d\n", visitCount);
    printf("BFS_PATH_LENGTH: %d\n", pathSteps);
}

static void runDFS(void) {
    static int visited[MAX_R][MAX_C];
    static Point parent[MAX_R][MAX_C];
    static Point visitOrder[MAX_NODES];
    static Point path[MAX_NODES];

    memset(visited, 0, sizeof(visited));
    for (int r = 0; r < rows; r++) {
        for (int c = 0; c < cols; c++) {
            parent[r][c].r = -1;
            parent[r][c].c = -1;
        }
    }

    initStack();
    push(startPt);

    int visitCount = 0;
    int found = 0;
    /* 堆疊後進先出：依序推入 右、下、左、上，因此優先探索順序為 上 -> 左 -> 下 -> 右 */
    const int dr[4] = {0, 1, 0, -1};
    const int dc[4] = {1, 0, -1, 0};

    while (!isStackEmpty()) {
        Point cur = pop();
        if (visited[cur.r][cur.c]) {
            continue;
        }
        visited[cur.r][cur.c] = 1;
        visitOrder[visitCount++] = cur;

        if (cur.r == endPt.r && cur.c == endPt.c) {
            found = 1;
            break;
        }

        for (int d = 0; d < 4; d++) {
            int nr = cur.r + dr[d];
            int nc = cur.c + dc[d];
            if (nr >= 0 && nr < rows && nc >= 0 && nc < cols &&
                grid[nr][nc] == 0 && !visited[nr][nc]) {
                parent[nr][nc] = cur;
                Point nxt = {nr, nc};
                push(nxt);
            }
        }
    }

    int pathNodes = found ? reconstructPath(parent, path) : 0;
    int pathSteps = pathNodes > 0 ? pathNodes - 1 : 0;

    printPoints("DFS_VISITED", visitOrder, visitCount);
    printPoints("DFS_PATH", path, pathNodes);
    printf("DFS_VISITED_COUNT: %d\n", visitCount);
    printf("DFS_PATH_LENGTH: %d\n", pathSteps);
}

int main(int argc, char *argv[]) {
    const char *mapPath = (argc >= 2) ? argv[1] : "demo/sample_map.txt";
    if (!loadMap(mapPath)) {
        return 1;
    }
    runBFS();
    runDFS();
    return 0;
}
