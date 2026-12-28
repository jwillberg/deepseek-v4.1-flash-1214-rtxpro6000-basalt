#include "models/deepseek41/short_jobs.hpp"
#include <cassert>
#include <algorithm>

using namespace basalt::kernels::cpu;
using basalt::models::deepseek41::append_short_jobs;

int main() {
    static_assert(MAXT == 8);
    constexpr int width = 8, routes = 6, capacity = 24;
    std::vector<uint8_t> act(capacity * kNativeActBytes);
    std::vector<float> rows(width * capacity);
    const uint8_t blob[] = {7};
    for (int n = 0; n <= 25; ++n) {
        std::vector<ExpertJobMulti> jobs;
        std::vector<int32_t> pairs(n), inputs, outputs, lookup(capacity, -1);
        for (int i = 0; i < n; ++i) pairs[i] = routes * (i % 7) + i / 7;
        auto add = [&](int cap) {
            return append_short_jobs(jobs, outputs, inputs, lookup, pairs, blob,
                                     act.data(), rows.data(), routes, width, cap);
        };
        assert(!add(n - 1));
        assert(outputs.empty() && inputs.empty() && jobs.empty());
        if (!n || n > capacity) {
            assert(!add(32));
            continue;
        }
        const int last = pairs.back();
        for (int invalid : {-1, capacity * routes}) {
            pairs.back() = invalid;
            assert(!add(capacity));
            assert(outputs.empty() && inputs.empty() && jobs.empty());
        }
        pairs.back() = last;
        assert(add(capacity));
        assert(jobs.size() == (pairs.size() + 7) / 8 && outputs == pairs);
        assert(inputs.size() == static_cast<size_t>(std::min(n, 7)));
        int i = 0;
        for (const auto& job : jobs) {
            assert(job.blob == blob && job.nt == std::min(n - i, 8));
            for (int r = 0; r < job.nt; ++r, ++i) {
                assert(job.nact[r] == act.data() + (i % 7) * kNativeActBytes);
                assert(job.out[r] == rows.data() + i * width);
            }
        }
        assert(i == n);
        if (n == 12) {
            assert(add(capacity));
            assert(inputs.size() == 7 && outputs.size() == 24);
            assert(jobs.at(2).out[0] == rows.data() + 12 * width);
            assert(!add(capacity));
        }
    }
}
