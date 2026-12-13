// Each address denotes a 16-byte row. Slots 0 and 1 hold telemetry and
// indirect dispatch arguments. 2..2049 are striped spill-page counters.
// Four inline records per owner are stored in planes, followed by 4-entry
// overflow pages, two nominal banks and a local substep bank.
#ifndef SIFT_EX5_STORAGE
#define SIFT_EX5_STORAGE
#define EX5_POOL 2048u
#define EX5_BLOCKS(n) ((n)<4096u ? 8u:512u)
#define EX5_HEADER(i) (2u+EX5_POOL+(i))
#define EX5_LIST(n) EX5_HEADER(n)
#define EX5_BANK(n) (5u*(n)+5u*EX5_POOL*EX5_BLOCKS(n))
#define EX5_SPIN(n,b) (EX5_LIST(n)+(n)+EX5_BANK(n)*(b))
#define EX5_SLOT(n,b,i,l) (EX5_SPIN(n,b)+(n)*(1u+(l))+(i))
#define EX5_SPILL(n,b) EX5_SLOT(n,b,0u,4u)
#define EX5_ROWS(n) EX5_SPIN(n,3u)
#endif
