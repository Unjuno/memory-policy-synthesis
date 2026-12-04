#include "policy.h"
#include "sim_weights.h"
#include <limits.h>

static int32_t score(struct mps_features p, const uint32_t w[4]) {
    uint32_t age=p.age>65535u?65535u:p.age;
    uint32_t hits=p.hits>63u?63u:p.hits;
    return (int32_t)(w[0]*age) - (int32_t)(w[1]*hits)
          + (int32_t)(w[2]*(p.other!=0)) - (int32_t)(w[3]*(p.dirty!=0));
}
int mps_choose(const struct mps_features *p, size_t n, const uint32_t w[4]) {
    if (!p || n==0 || n>MPS_WINDOW) return -1;
    if (!w) return 0;
    for (size_t j=0;j<4;j++) if (w[j]>64u) return 0;
    size_t best=0;
    int32_t value=score(p[0],w);
    for (size_t i=1;i<n;i++) {
        int32_t s=score(p[i],w);
        if (s>value) {best=i; value=s;}
    }
    return (int)best;
}
int mps_choose_candidate(const struct mps_features *p, size_t n) {
    static const uint32_t weights[4]=MPS_WEIGHTS;
    return mps_choose(p,n,weights);
}
