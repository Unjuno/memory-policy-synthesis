#define _POSIX_C_SOURCE 200809L
#include "policy.h"
#include <inttypes.h>
#include <stdio.h>
#include <time.h>
#define N 4096u
#define REPS 512u
static struct mps_features samples[N][MPS_WINDOW];
static uint32_t rng=20261205u;
static uint32_t next(void) {rng=rng*1664525u+1013904223u;return rng;}
static uint64_t ns(void) {
    struct timespec t;
    if(clock_gettime(CLOCK_MONOTONIC,&t)) return 0;
    return (uint64_t)t.tv_sec*1000000000u+(uint64_t)t.tv_nsec;
}
int main(void) {
    for(size_t i=0;i<N;i++) for(size_t j=0;j<MPS_WINDOW;j++){
        samples[i][j]=(struct mps_features){next()%65536u,next()%64u,next()>>31,next()>>31};
    }
    volatile uint64_t sum=0;
    for(size_t r=0;r<8;r++) for(size_t i=0;i<N;i++) sum+=(uint64_t)mps_choose_candidate(samples[i],MPS_WINDOW);
    for(size_t trial=0;trial<7;trial++){
        uint64_t start=ns();
        for(size_t r=0;r<REPS;r++) for(size_t i=0;i<N;i++) sum+=(uint64_t)mps_choose_candidate(samples[i],MPS_WINDOW);
        uint64_t end=ns();
        printf("%.3f\n",(double)(end-start)/(N*REPS));
    }
    fprintf(stderr,"checksum=%" PRIu64 "\n",sum);
}
