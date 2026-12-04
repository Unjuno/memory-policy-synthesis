#ifndef MPS_SIM_POLICY_H
#define MPS_SIM_POLICY_H
#include <stddef.h>
#include <stdint.h>
#define MPS_WINDOW 8
/* Private simulator ABI: arrays of four uint32 fields. No kernel integration. */
struct mps_features { uint32_t age, hits, other, dirty; };
int mps_choose(const struct mps_features *p, size_t n, const uint32_t w[4]);
int mps_choose_candidate(const struct mps_features *p, size_t n);
#endif
