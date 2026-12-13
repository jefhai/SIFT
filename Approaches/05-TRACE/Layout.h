// uint4 row layout shared by the native allocator and graph kernels.
#define GRAPH_POOLS 2048u
#define GRAPH_BLOCKS 1280u
#define GRAPH_PAGE 10u
#define GRAPH_START(n) (1u+GRAPH_POOLS+3u*(n))
#define GRAPH_SIZE(n) (GRAPH_START(n)+2u*GRAPH_PAGE*GRAPH_POOLS*GRAPH_BLOCKS)
