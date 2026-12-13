// Row counts in the shared D3D11 uint4 cache. Native and HLSL code use
// the same offsets. The shipping layout ends before the spin banks.
#define DENSE_ROWS(n) (1u+SIFT_PARTITIONS+(n)+16u*SIFT_PARTITIONS*SIFT_BLOCKS_PER_PARTITION)
#define OMEGA_BASE(n,bank) (DENSE_ROWS(n)+(n)*(bank))
#define NORMAL_BASE(n) (DENSE_ROWS(n)+2u*(n))
#define TRACE_BASE(n) (NORMAL_BASE(n)+2u*SIFT_PARTITIONS*SIFT_BLOCKS_PER_PARTITION)
#define TRACE_OWNERS 96u
#define TRACE_NEIGHBOURS 192u
#define TRACE_STRIDE (1u+TRACE_NEIGHBOURS*4u)
#define TRACE_ROWS (8u*TRACE_OWNERS*TRACE_STRIDE)
