// Run against the staged runtime, with no CUDA context.
#include "basalt/core/single_miss_cpu.hpp"
#include "program/serve/console_stats.hpp"

#include <cassert>
#include <cstdio>

int main() {
    using namespace basalt::core::policy;
    bool enabled = false;
    assert(single_miss_setting(nullptr, enabled) && enabled);
    assert(single_miss_setting("off", enabled) && !enabled);
    assert(!single_miss_setting("auto", enabled));
    assert(!single_miss_setting("", enabled));
    assert(single_miss_setting("on", enabled) && enabled);
    uint32_t seq = 0;
    for (int n : {0, 2, 3})
        assert(!single_miss_cpu(true, n, 1, 3, seq));
    for (int rows : {-1, 0, 3, 5})
        assert(!single_miss_cpu(true, 1, rows, 0, seq));
    for (int i = 0; i < 80; ++i) {
        assert(!single_miss_cpu(false, 1, 1, 2, seq));
        assert(!single_miss_cpu(false, 1, 2, 0, seq));
        assert(!single_miss_cpu(true, 1, 2, 5, seq));
        assert(!single_miss_cpu(true, 1, 1, -1, seq));
        assert(single_miss_cpu(true, 1, 1, 0, seq));
        assert(single_miss_cpu(true, 1, 2, 0, seq));
    }
    assert(seq == 0);
    for (int i = 0; i < 64; ++i) {
        bool moved = i % 2 ? single_miss_cpu(true, 1, 2, 4, seq) : single_miss_cpu(true, 1, 1, 6, seq);
        assert(moved == (i % 16 != 0));
    }
    assert(seq == 64);

    basalt::program::serve::ConsoleStats stats;
    stats.lookups_begin({10, 20, 2, 0, 4});
    for (int i = 0; i < 4; ++i) stats.window(i, 2, 1, 2);
    stats.lookups_end({90, 110, 12, 0, 7});
    stats.due({}, true);
    for (int i = 0; i < 4; ++i)
        assert(stats.slot(i)->look.hits == 80 && stats.slot(i)->look.offloaded == 10);
    std::puts("Single-miss planner and shared round passed");
}
