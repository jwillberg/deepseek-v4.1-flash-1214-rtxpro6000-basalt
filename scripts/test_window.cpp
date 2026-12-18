#include "program/serve/prompt_window.hpp"
#include <cassert>
#include <cstdio>
#include <limits>

using namespace basalt::program::serve;

int main() {
    int cases = 0, widened = 0;
    for (int mask = 0; mask < 1024; ++mask) {
        const bool running = mask & 1, part = mask & 2, resumed = mask & 12;
        const bool image = mask & 16, ppl = mask & 32;
        const int alone = mask & 64 ? 16384 : 32768, base = mask & 128 ? 4096 : 8192;
        const int64_t turn = 100084, periodic = 94208;
        const int64_t to = mask & 256 ? periodic : mask & 512 ? 81000 : turn;
        for (int64_t at : {0, 1, 8192, 16384, 32768, 49152, 65536, 81920}) {
            if (at >= to) continue;
            for (int len : {0, 1, 8192, 8333, 8334, 16383, 16384, 16385, 32768, 100084}) {
                const int64_t end = std::min(to, at + len);
                const int width = concurrent_text_window(base, alone, running, !image && !ppl,
                    !part && !resumed, to == turn || to == periodic, at, end - at);
                const bool eligible = (mask & 255) == 1 && ((mask & 256) || !(mask & 512))
                    && at % 16384 == 0 && end - at >= 16384;
                assert(width == (eligible ? 16384 : base));
                const auto grid = [&](int w) {
                    return plan_prompt_grid(at, end, true, running, w, alone, std::numeric_limits<int>::max(), part);
                };
                const auto current = grid(width), old = grid(base);
                assert(at <= current.end && current.end <= end);
                if (eligible) {
                    assert(current.between && current.end == at + 16384 && old.end == at + 8192);
                    ++widened;
                } else {
                    assert(current.end == old.end && current.grid == old.grid && current.between == old.between);
                    assert(current.beside == old.beside && current.next_n == old.next_n);
                }
                ++cases;
            }
        }
    }
    assert(widened > 0);
    printf("Passed %d host scheduling cases (%d widened)\n", cases, widened);
}
