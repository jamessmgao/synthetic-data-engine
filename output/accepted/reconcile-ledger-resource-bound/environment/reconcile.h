#ifndef RECONCILE_H
#define RECONCILE_H

#include <stddef.h>
#include <stdint.h>

typedef struct {
    char id[96];
    char owner[96];
    uint64_t capacity;
} Allocation;

typedef struct {
    char allocation_id[96];
    uint64_t event_id;
    uint32_t used;
    size_t ordinal;
} Observation;

typedef struct {
    char allocation_id[96];
    char owner[96];
    uint64_t capacity;
    uint64_t event_id;
    uint32_t used;
    size_t ordinal;
} FinalState;

int load_allocations(const char *path, Allocation **out, size_t *count);
int load_observations(const char *path, Observation **out, size_t *count);
int select_final_states(const Allocation *allocations, size_t allocation_count,
                        const Observation *observations, size_t observation_count,
                        FinalState **out, size_t *count);
int write_report(const char *path, FinalState *states, size_t count);
int reconcile_files(const char *allocation_path, const char *observation_path,
                    const char *output_path);

#endif
