#pragma once
// Only for the MinGW offline pilot. No change to the upstream working tree.
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <direct.h>
#include <sys/stat.h>
#include <sys/types.h>
#include <random>
#include <iterator>
#include <functional>
#include <sstream>
#include <iomanip>
#include <limits>
#include <numeric>
inline int mkdir(const char* directory, int) { return _mkdir(directory); }
// Compatibility for upstream's dropout branch. The pilot leaves dropout off.
inline double drand48() {
    static thread_local std::minstd_rand prng(404);
    return std::generate_canonical<double,48>(prng);
}
