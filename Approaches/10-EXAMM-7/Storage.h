#ifndef SIFT_EX7_STORAGE
#define SIFT_EX7_STORAGE
#include "../09-EXAMM-6/Storage.h"
// Dense nodes may carry more than four simultaneous contacts. Reserve
// 896 overflow pages per stripe in the full bed, retaining 8 in small tests.
#undef EX5_BLOCKS
#define EX5_BLOCKS(n) ((n)<4096u ? 8u:896u)
// Two independent stationary feature histories. The normalised pool
// response lives in the unused fourth lane of the per-owner header.
#define EX7_WALL(n,i) (EX6_ROWS(n)+(i))
#define EX7_ROWS(n) (EX6_ROWS(n)+(n))
#endif
