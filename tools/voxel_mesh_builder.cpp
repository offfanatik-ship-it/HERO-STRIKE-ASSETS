#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <fstream>
#include <iostream>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>
using namespace std;
struct Shape { int sx,sy,sz; array<double,9> R; array<double,3> T; vector<array<uint8_t,4>> vox; vector<array<uint8_t,4>> palette; };
static uint32_t read_u32(ifstream& f){ uint32_t x; f.read((char*)&x,4); if(!f) throw runtime_error("truncated input"); return x; }
static float read_f32(ifstream& f){ float x; f.read((char*)&x,4); if(!f) throw runtime_error("truncated input"); return x; }
static void write_f32(ofstream& f,float x){ f.write((char*)&x,4); }
static array<double,3> transform_point(const Shape&s, array<double,3> p){
  array<double,3> q{}; for(int r=0;r<3;r++) q[r]=s.R[r*3]*p[0]+s.R[r*3+1]*p[1]+s.R[r*3+2]*p[2]+s.T[r];
  return {q[0]*0.1,q[2]*0.1,-q[1]*0.1};
}
static array<double,3> transform_normal(const Shape&s, array<double,3> n){
  array<double,3> q{}; for(int r=0;r<3;r++) q[r]=s.R[r*3]*n[0]+s.R[r*3+1]*n[1]+s.R[r*3+2]*n[2];
  array<double,3> out={q[0],q[2],-q[1]}; double len=sqrt(out[0]*out[0]+out[1]*out[1]+out[2]*out[2]); if(len>0) for(auto&v:out)v/=len; return out;
}
static void add_face(const Shape&s,int axis,int plane,int sign,int u0,int v0,int w,int h,int color,
 vector<array<float,3>>& P,vector<array<float,3>>& N,vector<array<float,4>>& C,vector<uint32_t>& I){
 int u=(axis+1)%3, v=(axis+2)%3; array<array<int,3>,4> c{};
 c[0][axis]=plane;c[0][u]=u0;c[0][v]=v0;
 c[1]=c[0];c[1][u]+=w;c[2]=c[1];c[2][v]+=h;c[3]=c[0];c[3][v]+=h;
 if(sign<0) swap(c[1],c[3]);
 int pivot[3]={s.sx/2,s.sy/2,0};
 array<double,3> normal={0,0,0};normal[axis]=sign;auto nn=transform_normal(s,normal);
 auto rgba=s.palette.at(color-1);
 array<float,4> col={(float)rgba[0]/255.f,(float)rgba[1]/255.f,(float)rgba[2]/255.f,(float)rgba[3]/255.f};
 uint32_t base=(uint32_t)P.size();
 for(auto& corner:c){array<double,3> p={(double)(corner[0]-pivot[0]),(double)(corner[1]-pivot[1]),(double)(corner[2]-pivot[2])};auto q=transform_point(s,p);P.push_back({(float)q[0],(float)q[1],(float)q[2]});N.push_back({(float)nn[0],(float)nn[1],(float)nn[2]});C.push_back(col);}
 I.insert(I.end(),{base,base+1,base+2,base,base+2,base+3});
}
static void mesh_shape(const Shape&s,vector<array<float,3>>&P,vector<array<float,3>>&N,vector<array<float,4>>&C,vector<uint32_t>&I){
 const int dims[3]={s.sx,s.sy,s.sz}; vector<uint8_t> grid((size_t)s.sx*s.sy*s.sz,0);
 auto idx=[&](int x,int y,int z){return ((size_t)z*s.sy+y)*s.sx+x;};
 for(auto a:s.vox){if(a[0]>=s.sx||a[1]>=s.sy||a[2]>=s.sz)throw runtime_error("voxel coordinate outside SIZE");grid[idx(a[0],a[1],a[2])]=a[3];}
 for(int axis=0;axis<3;axis++){
  int u=(axis+1)%3,v=(axis+2)%3;int nu=dims[u],nv=dims[v];
  for(int q=0;q<=dims[axis];q++){
   vector<int16_t> mask((size_t)nu*nv,0);
   for(int vv=0;vv<nv;vv++)for(int uu=0;uu<nu;uu++){
    int p[3]={0,0,0};p[axis]=q-1;p[u]=uu;p[v]=vv;
    int left=(q>0)?grid[idx(p[0],p[1],p[2])]:0;
    p[axis]=q;int right=(q<dims[axis])?grid[idx(p[0],p[1],p[2])]:0;
    if(left&&!right)mask[(size_t)vv*nu+uu]=(int16_t)left;
    else if(right&&!left)mask[(size_t)vv*nu+uu]=(int16_t)-right;
   }
   for(int vv=0;vv<nv;vv++)for(int uu=0;uu<nu;){
    int value=mask[(size_t)vv*nu+uu];if(!value){uu++;continue;}
    int color=abs(value),sign=value>0?1:-1,w=1;
    while(uu+w<nu&&mask[(size_t)vv*nu+uu+w]==value)w++;
    int h=1;bool ok=true;
    while(vv+h<nv&&ok){for(int k=0;k<w;k++)if(mask[(size_t)(vv+h)*nu+uu+k]!=value){ok=false;break;}if(ok)h++;}
    add_face(s,axis,q,sign,uu,vv,w,h,color,P,N,C,I);
    for(int yy=0;yy<h;yy++)for(int xx=0;xx<w;xx++)mask[(size_t)(vv+yy)*nu+uu+xx]=0;
    uu+=w;
   }
  }
 }
}
int main(int argc,char**argv){try{
 if(argc!=3){cerr<<"usage: voxel_mesh_builder input.vxin output.hsm\n";return 2;}
 ifstream in(argv[1],ios::binary);if(!in)throw runtime_error("cannot open input");
 uint32_t shapes=read_u32(in);vector<array<float,3>> P,N;vector<array<float,4>> C;vector<uint32_t>I;
 for(uint32_t si=0;si<shapes;si++){
  Shape s{};s.sx=(int)read_u32(in);s.sy=(int)read_u32(in);s.sz=(int)read_u32(in);
  for(auto&x:s.R)x=read_f32(in);for(auto&x:s.T)x=read_f32(in);
  uint32_t pc=read_u32(in);if(pc==0||pc>256)throw runtime_error("invalid palette count");s.palette.resize(pc);for(auto&x:s.palette)in.read((char*)x.data(),4);
  uint32_t vc=read_u32(in);s.vox.resize(vc);for(auto&x:s.vox)in.read((char*)x.data(),4);if(!in)throw runtime_error("truncated voxels");
  mesh_shape(s,P,N,C,I);
 }
 if(P.empty())throw runtime_error("empty mesh output");
 ofstream out(argv[2],ios::binary);if(!out)throw runtime_error("cannot open output");
 out.write("HSM1",4);uint32_t pc=P.size(),ic=I.size();out.write((char*)&pc,4);out.write((char*)&ic,4);
 array<float,3> bmin={numeric_limits<float>::max(),numeric_limits<float>::max(),numeric_limits<float>::max()};
 array<float,3> bmax={numeric_limits<float>::lowest(),numeric_limits<float>::lowest(),numeric_limits<float>::lowest()};
 for(auto p:P)for(int k=0;k<3;k++){bmin[k]=min(bmin[k],p[k]);bmax[k]=max(bmax[k],p[k]);}
 for(float v:bmin)write_f32(out,v);for(float v:bmax)write_f32(out,v);
 for(auto x:P)for(float v:x)write_f32(out,v);for(auto x:N)for(float v:x)write_f32(out,v);for(auto x:C)for(float v:x)write_f32(out,v);out.write((char*)I.data(),I.size()*4);
 cerr<<"vertices="<<P.size()<<" triangles="<<I.size()/3<<" bytes="<<(36+P.size()*40+I.size()*4)<<"\n";
 return 0;
 }catch(const exception&e){cerr<<"ERROR: "<<e.what()<<"\n";return 1;}}
