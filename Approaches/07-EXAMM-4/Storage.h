// 16-byte rows. The last component in each contact header holds the
// octahedral normal. Each spring row carries the page link in lane zero.
#define EX4_SPIN(n,bank) (1u+SIFT_PARTITIONS+(n)+16u*SIFT_PARTITIONS*SIFT_BLOCKS_PER_PARTITION+(n)*(bank))
#define EX4_ROWS(n) EX4_SPIN(n,2u)
