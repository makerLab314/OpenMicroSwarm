from sw_core import Kd,Ke,Kp,kind,tadd,tdiff
from microbit import display,Image
import gc,struct,random,machine,utime
Kq=80
def adler(a,b,data):
	for A in data:a=(a+A)%65521;b=(b+a)%65521
	return a,b
class Download:
	def __init__(self,fi,ver,src,now):self.fi=fi;self.ver=ver;self.src=src;self.n=0;self.total=0;self.csum=0;self.chunks=[];self.a=1;self.b=0;self.last=tadd(now,-Kq);self.tries=0;self.rounds=0
class Updater:
	def __init__(self,node):self.node=node;self.dl=None;self.block=None;self._bi={};self._f=None;self._fi=None;self._u=0
	def check(self,src,fw,app,flags,now):
		if self.dl or self.block is not None:return
		A=self.node.vers
		if fw>A[0]:self.dl=Download(0,fw,src,now)
		elif app>A[1]and not flags&16:self.dl=Download(5,app,src,now)
	def _k(self,e,fi,ver,now):
		A=kind(fi)
		if e[2+A]!=ver or tdiff(now,e[0])>3500:return False
		return A==0 or not e[4]&16
	def _bh(self,fi):
		A=self._bi.get(fi)
		if A is None:
			try:E=open(Ke[fi],'rb')
			except OSError:return 0,0
			F,B,C=0,1,0
			while True:
				D=E.read(100)
				if not D:break
				F+=len(D);B,C=adler(B,C,D)
			E.close();A=self._bi[fi]=F,C<<16|B
		return A
	def _l(self,fi,i):
		if self._f is None or self._fi!=fi or i<self._u:self._m();self._f=open(Ke[fi],'rb');self._fi=fi;self._u=0
		while self._u<i:self._f.read(100);self._u+=1
		self._u+=1;return self._f.read(100)
	def _m(self):
		if self._f:self._f.close()
		self._f=None
	def serve(self,p):
		A,D,B=struct.unpack(Kp,p.payload[:5])
		if A>=len(Ke):return
		E=kind(A)
		if not self.node.serve_ok[E]or D!=self.node.vers[E]:return
		C,G=self._bh(A);F=(C+100-1)//100
		if not C or B>=F:return
		H=struct.pack(Kd,A,D,B,F,C,G);self.node.link.send(6,H+self._l(A,B))
	def step(self,now):
		B=now;A=self.dl
		if self.block is not None and tdiff(B,self.block)>=0:self.block=None
		if not A or tdiff(B,A.last)<Kq:return
		if A.tries>=8:
			A.rounds+=1
			if A.rounds>12:self._t(B);return
			C=[C for(C,D)in self.node.nbrs.items()if self._k(D,A.fi,A.ver,B)]
			if C:A.src=random.choice(C)
			A.tries=0
		self.node.link.send(5,struct.pack(Kp,A.fi,A.ver,len(A.chunks)),dst=A.src);A.last=B;A.tries+=1
	def data(self,p,now):
		B=now;A=self.dl;G,H,C,D,I,E=struct.unpack(Kd,p.payload[:13])
		if G!=A.fi or H!=A.ver or C!=len(A.chunks):return
		if C==0:A.n,A.total,A.csum=D,I,E
		elif D!=A.n or E!=A.csum:return
		F=p.payload[13:]
		try:A.chunks.append(F)
		except MemoryError:self._t(B);return
		A.a,A.b=adler(A.a,A.b,F);A.last=tadd(B,-Kq);A.tries=0;A.rounds=0
		if len(A.chunks)==A.n:self._v(B)
	def _v(self,now):
		A=self.dl;D=sum(len(A)for A in A.chunks)
		if D!=A.total or A.b<<16|A.a!=A.csum:self._t(now);return
		self._m();B=kind(A.fi);self.node.serve_ok[B]=False;self._bi.pop(A.fi,None)
		if A.fi==4 or B==1:self.node._i('stop')
		C=open(Ke[A.fi],'wb')
		for E in A.chunks:C.write(E)
		C.close()
		if B==0 and A.fi<4:self.dl=Download(A.fi+1,A.ver,A.src,now);gc.collect();return
		display.show(Image.YES);utime.sleep_ms(300);machine.reset()
	def _t(self,now):self.dl=None;gc.collect();self.block=tadd(now,30000);self.node.show(Image.SAD,1000)
