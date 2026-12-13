#ifndef SIFT_SURFACE_STORAGE
#define SIFT_SURFACE_STORAGE
#include "../08-EXAMM-5/Storage.h"
// The solver keeps per-grain memory across surface contacts separate
// from the directed grain-pair spring records and from active indices.
#define EX6_SURFACE(n,i) (EX5_ROWS(n)+(i))
#define EX6_ROWS(n) (EX5_ROWS(n)+(n))
#endif
