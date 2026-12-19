#include "tight85.hpp"
#include <cassert>
#include <cstdio>
#include <vector>
#include <random>
#include <algorithm>
#include <fstream>
using namespace tight85;
int main(){
    std::vector<uint8_t> x(raw),p(compact),y(raw);
    std::mt19937 rng(481);
    int total=1;
    {
        for(auto& c:x)c=uint8_t(rng());
        for(uint64_t j=0;j<blocks;j++){
            x[36*j]=x[36*j+1]=8*(j%16);
            x[36*j+2]=x[36*j+3]=8*((j/16)%16);
            x[36*j+4]=0x80;
        }
    }
    for(int e=0;e<total;e++){
        assert(pack(x.data(),p.data()));
        uint64_t k=0;
        for(int r=0;r<9728;r++){
            int nb=r<4608?80:36;
            const auto* row=p.data()+33*k;
            for(int j=0;j<nb;j++){
                auto* z=y.data()+36*(k+j);
                unsigned s=row[nb*32+j];
                z[0]=z[1]=(s%16)*8;
                z[2]=z[3]=(s/16)*8;
                std::memcpy(z+4,row+j*32,32);
            }
            k+=nb;
        }
        assert(k==blocks);std::memcpy(y.data()+36*k,p.data()+33*k,16);
        assert(x==y);
        if((e+1)%1536==0)printf("verified %d\n",e+1);
    }
    for(int which:{0,1,2,3}){
        x[which]^=8;
        assert(!pack(x.data(),p.data()));
        x[which]^=8;
    }
    for(int mask:{1,2,4,128}){
        x[0]^=mask;x[1]^=mask;
        assert(!pack(x.data(),p.data()));
        x[0]^=mask;x[1]^=mask;
    }
    printf("PASS,experts=%d,blocks=%llu,raw=%llu,compact=%llu,invalid=8\n",total,
           (unsigned long long)blocks*total,(unsigned long long)raw*total,(unsigned long long)compact*total);
}
