#!/usr/bin/env python3
"""Prints a prefab's hierarchy and its colliders straight out of Besiege's own asset files.

    BESIEGE_DATA=<.../Besiege_Data> python3 tools/prefabs.py level0 Wheel LargeWheel

The game's own files (level0, resources.assets, sharedassets*.assets) are SerializedFile
version 15 with NO type trees, so unbundle.py's generic reader cannot read them. This
hand-codes the Unity 5.4 layouts it needs instead: GameObject (components, name),
Transform (rotation, position, scale, children) and the four colliders (Box, Sphere,
Capsule, Mesh: centre, size or radius, trigger and enabled flags). The block prefabs are
in level0. Every root GameObject with one of the given names is printed, with each child's
local position, rotation (quaternion x, y, z, w) and scale, and each collider marked
trigger or DISABLED where it is.
"""
import struct,sys
EN=[1]
import os
D=os.environ.get('BESIEGE_DATA', os.path.expanduser('~/.steam/steam/steamapps/common/Besiege/Besiege_Data'))+'/'
def load(f):
    d=open(D+f,'rb').read()
    ms,fs,ver,off=struct.unpack_from('>IIII',d,0)
    o=20; o=d.index(b'\0',o)+1; o+=4; o+=1
    n=struct.unpack_from('<i',d,o)[0]; o+=4
    for _ in range(n):
        cid=struct.unpack_from('<i',d,o)[0]; o+=4
        if cid<0: o+=16
        o+=16
    n=struct.unpack_from('<i',d,o)[0]; o+=4
    objs={}
    for _ in range(n):
        o=(o+3)//4*4
        pid,st,sz,tid,cid=struct.unpack_from('<qIIih',d,o); o+=8+4+4+4+2+2+3
        objs[pid]=(off+st,sz,cid)
    return d,objs
class R:
    def __init__(s,d,o): s.d=d; s.o=o
    def i(s): v=struct.unpack_from('<i',s.d,s.o)[0]; s.o+=4; return v
    def f(s): v=struct.unpack_from('<f',s.d,s.o)[0]; s.o+=4; return v
    def q(s): v=struct.unpack_from('<q',s.d,s.o)[0]; s.o+=8; return v
    def b(s): v=s.d[s.o]; s.o+=1; return v
    def al(s): s.o=(s.o+3)//4*4
    def pp(s): fid=s.i(); pid=s.q(); return (fid,pid)
    def v3(s): return (s.f(),s.f(),s.f())
    def st(s): n=s.i(); v=s.d[s.o:s.o+n].decode('utf8','replace'); s.o+=n; s.al(); return v
def go(d,objs,pid):
    st,sz,cid=objs[pid]; r=R(d,st)
    n=r.i(); comps=[]
    for _ in range(n): c=r.i(); p=r.pp(); comps.append((c,p[1]))
    r.i(); name=r.st()
    return name,comps
def coll(d,objs,pid,cid):
    st,sz,_=objs[pid]; r=R(d,st); r.pp(); r.pp(); trig=r.b(); en=r.b(); r.al(); EN[0]=en
    if cid==135: return 'sphere r=%.3f c=%s'%(r.f(),fmt(r.v3()))+(' trigger' if trig else '')
    if cid==136:
        rad=r.f(); h=r.f(); dr=r.i(); c=r.v3(); return 'capsule r=%.3f h=%.3f dir=%d c=%s'%(rad,h,dr,fmt(c))+(' trigger' if trig else '')
    if cid==65: s=r.v3(); c=r.v3(); return 'box size=%s c=%s'%(fmt(s),fmt(c))+(' trigger' if trig else '')
    if cid==64: conv=r.b(); return 'mesh convex=%d'%conv+(' trigger' if trig else '')
def fmt(v): return '(%s)'%','.join('%.3f'%x for x in v)
def tr(d,objs,pid):
    st,sz,_=objs[pid]; r=R(d,st); r.pp(); rot=(r.f(),r.f(),r.f(),r.f()); pos=r.v3(); sc=r.v3()
    n=r.i(); kids=[r.pp()[1] for _ in range(n)]
    return pos,sc,rot,kids
def dump(d,objs,gpid,depth=0):
    name,comps=go(d,objs,gpid)
    tpid=[p for c,p in comps if c==4]
    line='  '*depth+name
    if tpid:
        pos,sc,rot,kids=tr(d,objs,tpid[0]); line+='  pos=%s rot=%s scale=%s'%(fmt(pos),fmt(rot),fmt(sc))
    print(line)
    for c,p in comps:
        if c in (135,136,65,64): s_=coll(d,objs,p,c); print('  '*depth+'   * '+s_+(' DISABLED' if not EN[0] else ''))
        if c==54: print('  '*depth+'   * Rigidbody')
    if tpid:
        for k in kids:
            if k in objs:
                st,sz,_=objs[k]; r=R(d,st); g=r.pp()[1]
                dump(d,objs,g,depth+1)
want=sys.argv[2:]
d,objs=load(sys.argv[1])
roots=[]
for pid,(st,sz,cid) in objs.items():
    if cid!=1: continue
    try: name,comps=go(d,objs,pid)
    except Exception: continue
    if name in want:
        tp=[p for c,p in comps if c==4]
        if tp:
            r=R(d,objs[tp[0]][0]); r.pp(); r.o+=40; n=r.i(); r.o+=n*12; fa=r.pp()[1]
            pass
        print('=== '+sys.argv[1]); dump(d,objs,pid); print()
