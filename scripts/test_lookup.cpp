#include "basalt/spec/draft_policy.hpp"
#include <cassert>
#include <cmath>
#include <cstdio>
#include "lookup_window.hpp"
using namespace basalt::program::serve;
struct G {
    bool enabled, th;
    bool on() const { return enabled; }
    bool thinking() const { return th; }
    struct R { bool added, pruned; int n,kept; };
    R refine_drafts(int32_t* p, int n, int, bool, bool, bool) {return {false,p[0]<0,n,n};}
};
int main(){
    using basalt::spec::DraftPolicy;
    DraftPolicy p(8);
    for(int a:{4,0,0}) p.observe(true,5,a,32,28);
    double rate=p.lookup_rate(32);
    printf("A1 %.12f\n",rate);
    assert(std::abs(rate-.781170378893729)<1e-10);
    for(int j=0;j<3;j++){
        float q[6]={.9,.9,.9,.9,.9,.9};
        p.observe_window(q,6,5,32);
        int32_t x[]={3,4,5,6,7},out[]={3,4,5,6,7};
        lookup::Proposal a;
        a.save(8,32,5,x);
        x[0]=-9;
        auto before=p.cost_ms(6);
        a.learn(p,false,out,5);
        assert(p.cost_ms(6)==before);
        printf("after %d %.12f\n",j+1,p.lookup_rate(32));
    }
    assert(std::abs(p.lookup_rate(32)-.917689)<.00001);
    int32_t z[]={2,3,4,5,6,7,8};
    lookup::Proposal a;
    DraftPolicy shortp(8),control(8);
    a.save(8,32,7,z); a.learn(shortp,false,z,2); control.observe(true,3,2,32,20);
    assert(shortp.lookup_rate(32)==control.lookup_rate(32));
    a.save(8,32,7,z); a.learn(shortp,true,z,5);
    a.save(8,32,7,z); a.learn(shortp,false,z,0);
    a.save(6,32,5,z); a.learn(shortp,false,z,4);
    assert(shortp.lookup_rate(32)==control.lookup_rate(32));
    a.save(8,32,7,z); z[3]=-1; a.learn(shortp,false,z,6);
    control.observe(true,8,3,32,31);
    assert(shortp.lookup_rate(32)==control.lookup_rate(32));
    G g{true,false};
    assert(lookup::skip(8,64,7,.90,true,&g,z));
    assert(!lookup::skip(8,63,7,.90,true,&g,z));
    assert(!lookup::skip(8,64,7,.89,true,&g,z));
    assert(lookup::skip(8,16,7,.90,false,(G*)nullptr,z));
    assert(!lookup::skip(8,16,7,.98,true,&g,z));
    assert(!lookup::skip(8,63,7,.98,true,&g,z));
    for(int m=0;m<=64;m++){
        assert(lookup::skip(8,m,7,.96,true,&g,z)==(m>=64));
        assert(lookup::skip(8,m,7,.96,false,(G*)nullptr,z)==(m>=16));
    }
    z[0]=-1;
    assert(!lookup::skip(8,64,7,.95,true,&g,z));
    int tests=0;
    for(int s=1;s<=8;s++)for(int l=0;l<=1;l++)for(int st=0;st<5;st++){
        G t{st>=3,st==2||st==4};
        assert(lookup::may_copy(s,l,st?&t:nullptr)==bool(s==8&&l&&st==3));
        ++tests;
    }
    assert(tests == 80);
}
