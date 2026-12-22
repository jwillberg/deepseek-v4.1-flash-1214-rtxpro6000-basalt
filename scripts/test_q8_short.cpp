#include "basalt/kernels/q8_dispatch.hpp"
#include "basalt/short_share.hpp"
#include <algorithm>
#include <cassert>
#include <cstdio>

int main(int argc, char**) {
    using namespace basalt;
    assert(short_share::enabled() == (argc == 1));
    constexpr int us[] = {0,75,84,96,108,121,137,151,165};
    for (int c = 1; c <= 8; ++c) {
        for (int jobs = 0; jobs < 384; ++jobs) {
            const int cost = 101 * jobs;
            const int next = cost + us[c] + (jobs % 96 ? 0 : 35);
            assert(short_share::next_cost(cost, jobs, c) == next);
            for (int n : {0, 1, 150, 384, 385, jobs+c}) {
                for (int free : {0, n, n-1, n+1, next/330, next/330+1}) {
                    assert(short_share::take(true,next,n,free,384) == (n <= 384 && next < 330*free));
                    assert(short_share::take(false,next,n,free,384) == (n <= 384 && n <= free));
                }
            }
        }
    }
    assert(!short_share::take(true,330,1,1,384));
    for (int width = 1; width <= 24; ++width) {
        for (int out : {512, 1024, 1536, 2304, 3008, 4096, 65536}) {
            bool mma = width >= (out >= 65536 ? 4 : 7) && !q8_dispatch::narrow(out, 188);
            assert(mma == (out > 187*16 && width >= (out >= 65536 ? 4 : 7)));
        }
        assert(q8_dispatch::group(46,width,8,width) == width);
        assert(q8_dispatch::group(9,width,8,width) == 8);
        for (int left = width; left;) {
            int n = std::min(left, q8_dispatch::group(8,left,8,width));
            assert(n >= 1 && n <= 5 && (width <= 7 || n >= 2));
            const int expected = (width > 7 && (left == 6 || left == 7)) ? 4 : std::min(left, 5);
            assert(n == expected);
            left -= n;
        }
    }
    std::puts("Short CPU share and Q8 dispatch checks passed");
}
