from sw_core import*
from microbit import display,Image
import gc,struct,random,machine,utime
Kj=100
Qr=80
Qw=8
Qs=12
Qj=30000
Qv=3500
def adler(a,b,data):
	for x in data:a=(a+x)%65521;b=(b+a)%65521
	return a,b
class Download:
	def __init__(self,fi,ver,src,now):self.fi=fi;self.ver=ver;self.src=src;self.n=0;self.total=0;self.csum=0;self.chunks=[];self.a=1;self.b=0;self.last=tadd(now,-Qr);self.tries=0;self.rounds=0
class Updater:
	def __init__(self,node):self.node=node;self.dl=None;self.block=None;self._ao={};self._f=None;self._fi=None;self._m=0
	def check(self,src,fw,app,flags,now):
		if self.dl or self.block is not None:return
		v=self.node.vers
		if fw>v[Kq]:self.dl=Download(0,fw,src,now)
		elif app>v[Kc]and not flags&Ks:self.dl=Download(Qi,app,src,now)
	def _g(self,e,fi,ver,now):
		k=kind(fi)
		if e[2+k]!=ver or tdiff(now,e[0])>Qv:return False
		return k==Kq or not e[4]&Ks
	def _an(self,fi):
		s=self._ao.get(fi)
		if s is None:
			try:f=open(Kp[fi],'rb')
			except OSError:return 0,0
			n,a,b=0,1,0
			while True:
				d=f.read(Kj)
				if not d:break
				n+=len(d);a,b=adler(a,b,d)
			f.close();s=self._ao[fi]=n,b<<16|a
		return s
	def _i(self,fi,i):
		if self._f is None or self._fi!=fi or i<self._m:self._j();self._f=open(Kp[fi],'rb');self._fi=fi;self._m=0
		while self._m<i:self._f.read(Kj);self._m+=1
		self._m+=1;return self._f.read(Kj)
	def _j(self):
		if self._f:self._f.close()
		self._f=None
	def serve(self,p):
		fi,ver,i=struct.unpack(Qp,p.payload[:Qq])
		if fi>=len(Kp):return
		k=kind(fi)
		if not self.node.serve_ok[k]or ver!=self.node.vers[k]:return
		size,csum=self._an(fi);n=(size+Kj-1)//Kj
		if not size or i>=n:return
		head=struct.pack(Kk,fi,ver,i,n,size,csum);self.node.link.send(Kaa,head+self._i(fi,i))
	def step(self,now):
		d=self.dl
		if self.block is not None and tdiff(now,self.block)>=0:self.block=None
		if not d or tdiff(now,d.last)<Qr:return
		if d.tries>=Qw:
			d.rounds+=1
			if d.rounds>Qs:self._l(now);return
			others=[i for(i,e)in self.node.nbrs.items()if self._g(e,d.fi,d.ver,now)]
			if others:d.src=random.choice(others)
			d.tries=0
		self.node.link.send(Kae,struct.pack(Qp,d.fi,d.ver,len(d.chunks)),dst=d.src);d.last=now;d.tries+=1
	def data(self,p,now):
		d=self.dl;fi,ver,i,n,total,csum=struct.unpack(Kk,p.payload[:Kl])
		if fi!=d.fi or ver!=d.ver or i!=len(d.chunks):return
		if i==0:d.n,d.total,d.csum=n,total,csum
		elif n!=d.n or csum!=d.csum:return
		data=p.payload[Kl:]
		try:d.chunks.append(data)
		except MemoryError:self._l(now);return
		d.a,d.b=adler(d.a,d.b,data);d.last=tadd(now,-Qr);d.tries=0;d.rounds=0
		if len(d.chunks)==d.n:self._o(now)
	def _o(self,now):
		d=self.dl;size=sum(len(c)for c in d.chunks)
		if size!=d.total or d.b<<16|d.a!=d.csum:self._l(now);return
		self._j();k=kind(d.fi);self.node.serve_ok[k]=False;self._ao.pop(d.fi,None)
		if d.fi==Qi-1 or k==Kc:self.node._e('stop')
		f=open(Kp[d.fi],'wb')
		for c in d.chunks:f.write(c)
		f.close()
		if k==Kq and d.fi<Qi-1:self.dl=Download(d.fi+1,d.ver,d.src,now);gc.collect();return
		display.show(Image.YES);utime.sleep_ms(300);machine.reset()
	def _l(self,now):self.dl=None;gc.collect();self.block=tadd(now,Qj);self.node.show(Image.SAD,1000)
