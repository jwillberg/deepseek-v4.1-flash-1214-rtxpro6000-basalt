#include "basalt/core/conversation_cache.hpp"
#include "models/deepseek41/prefill_plan.hpp"
#include "program/serve/prompt_parts.hpp"
#include <cstdio>
#include <limits>
using namespace basalt::core;
using namespace basalt::program::serve;
using namespace basalt::models::deepseek41::prefillp;
int run_prompt_parts_test();
int run_conv_cache_test();
int run_conversation_cache_test();
struct TestSlot {
    bool active=false,cached=true,cvec=false;
    std::vector<int32_t> ids;
    std::vector<ConversationImageKey> imgs;
    std::vector<ConversationCheckpoint> checks;
};
struct Layout {int n_layers=40;std::vector<int> compress_ratio=std::vector<int>(40,1);};
#define EXPECT(x) do{if (!(x)){fprintf(stderr,"FAIL %d %s\n",__LINE__,#x);return 1;} ++count;}while(0)
int main(){
    int count=0;
    EXPECT(!run_prompt_parts_test());
    EXPECT(!run_conv_cache_test());
    EXPECT(!run_conversation_cache_test());
    Layout g;
    std::fill_n(g.compress_ratio.begin(),20,4);
    std::vector<int> ple{1,4,19};
    EXPECT(skip_layer(true,g,ple)==20);
    EXPECT(skip_layer(false,g,ple)<0);
    ple.push_back(20);EXPECT(skip_layer(true,g,ple)<0);ple.pop_back();
    g.compress_ratio[27]=4;EXPECT(skip_layer(true,g,ple)<0);
    auto warm=-far_below(0,40,20,128);
    EXPECT(warm==2668);
    ConversationCheckpoint root,part;
    root.ids.resize(4096,111); part.ids.resize(32768,111);part.prefix_rows=warm;
    std::vector<TestSlot> entries(2);entries[1].checks={root,part};
    SavedConversation parked;parked.cvec=false;parked.live.ids={9,8,7};parked.checkpoints={root,part};
    ConversationCache cache(2<<20,3);
    EXPECT(cache.put(std::move(parked)));
    std::vector<int32_t> ids(42100,111);
    for(int64_t length:{-1LL,0LL,32768LL,35435LL,35436LL,35437LL,37000LL,9223372036854775807LL}){
        auto use=[&](auto& c){return c.usable_at(length);};
        auto match=[](int,auto&,auto&){return true;};
        auto size=(length>=35436?32768:4096);
        EXPECT(root.usable_at(length));
        EXPECT(part.usable_at(length)==(length>=35436));
        EXPECT(slot_start(entries,0,false,0,true,match,use).tokens==size);
        EXPECT(chain_or_slot(SlotStart<ConversationCheckpoint>{},1,entries[1].checks,0,match,use).tokens==size);
        EXPECT(cache.best(ids,{},false,length).tokens==size);
    }
    EXPECT(cache.best(ids,{},false).tokens==4096);
    EXPECT(cache.best(ids,{},true,37000).tokens==0);
    ids[27500]=112;EXPECT(cache.best(ids,{},false,37000).tokens==4096);
    ids[2500]=112;EXPECT(cache.best(ids,{},false,37000).tokens==0);
    part.prefix_rows=-1;
    EXPECT(!part.usable_at(37000));
    printf("host checks %d OK\n",count);
}
