#include "basalt/read_policy.hpp"
#include "basalt/php_lookup.hpp"
#include "basalt/short_share.hpp"
#include <cassert>
#include <thread>
#include <string_view>

using namespace basalt::read_policy;
using namespace basalt::php_lookup;

int main(int argc, char** argv) {
    assert(argc == 2);
    assert(basalt::short_share::extended() == (std::string_view(argv[1]) == "enabled"));
    using basalt::short_share::next_cost;
    assert(next_cost(0, 0, 24) == 35 + 165 * 3);
    assert(next_cost(0, 95, 9) == 165 + 35 + 75);
    for (int end = 0; end <= 100001; ++end) {
        for (int at : {0, 1, 8192, 90000, 94208}) {
            for (int tail : {0, 1, 90000}) {
                for (bool single : {false, true}) {
                    auto expected = Read::ordinary;
                    if (single && tail == 0 && end > at) {
                        if (at == 0 && end >= 16385 && end <= 28672) expected = Read::defer;
                        if (at > 0 && end - at <= 8192) expected = Read::cpu;
                    }
                    assert(choose(at, end, end + tail, single) == expected);
                }
            }
        }
    }
    assert(choose(-1, 1, 1, true) == Read::ordinary);
    {
        Scope outer(Read::cpu);
        assert(allow_cpu(8192) && !allow_cpu(8193));
        {
            Scope inner(Read::defer);
            assert(!allow_cpu(1) && !defer(16384) && defer(16385) && defer(28672) && !defer(28673));
        }
        std::thread([] { assert(!allow_cpu(1)); }).join();
        assert(allow_cpu(1));
    }
    assert(!allow_cpu(1));
    assert(!trust(63, 1.0) && !trust(64, .89) && trust(64, .90));
    Visible v;
    auto ready = [&] { return v.ready(true, false, 8, 3); };
    v.put("<?php");
    assert(!ready());
    v.put("</think>");
    v.put("{\"source\":\"<?php\"}");
    assert(!ready());
    v.put("<think>");
    v.put("</think>");
    v.put(" \n\t");
    v.put("```ph");
    v.put("p\n<?");
    v.put("ph");
    assert(!ready());
    v.put("p");
    assert(ready() && !v.ready(false, false, 8, 3) && !v.ready(true, true, 8, 3));
    assert(!v.ready(true, false, 6, 3) && !v.ready(true, false, 8, 2));
    v.put("<think>");
    assert(!ready());
    v.put("</think>");
    v.put(std::string(256, ' '));
    v.put("<?php");
    assert(!ready());
}
