from sw_core import Ka,Kb,Kc,Km,Link,device_id,short,tadd,tdiff,text
from microbit import display,pin_logo,Image
import gc,struct,random,machine,utime,sw_ota,sw_fahr
Kh=Image('00000:90909:99999:99999:00000')
Kg=Image('00000:00000:00000:00000:00000')
def load_app_module():gc.collect();return __import__('app')
class Node:
	def __init__(self,fw_ver):A=utime.ticks_ms();self.id=device_id();self.link=Link(self.id);self.vers=[fw_ver,self._c()];self.serve_ok=[True,False];self.silent_until=None;self._ab=None;self._aa=None;self._z=None;self._bo=None;self._bg=None;self._aj=None;self._ae=None,0;self._af=tadd(A,-250);self.app=None;self.app_err=None;self._al=None;self.ota=sw_ota.Updater(self);self.car=sw_fahr.Car(self);self._bk(A);self._ah()
	def _bk(self,now):self.boot=now;self.nbrs={};self.leader=self.id;self.alive=0;self._ao=tadd(now,random.randrange(1000))
	def step(self):
		A=utime.ticks_ms();self._ai(A)
		if self.silent_until is not None:
			if tdiff(A,self.silent_until)<0:self.link.drain();self._az(A);return
			self.silent_until=None;self._bk(A);self._ba()
		while True:
			B=self.link.poll()
			if B is None:break
			self._w(B,utime.ticks_ms())
		A=utime.ticks_ms();self.ota.step(A)
		if tdiff(A,self._ao)>=0:self._g(A)
		self._bm(A);self._i('loop',A);self.car.update(utime.ticks_ms());self._az(A)
	def is_leader(self):return self.leader==self.id
	def ready(self):return tdiff(utime.ticks_ms(),self.boot)>=2500
	def neighbors(self):A=utime.ticks_ms();return[B for(B,C)in self.nbrs.items()if tdiff(A,C[0])<=3500]
	def now(self):return utime.ticks_ms()
	def short(self,nid):return short(nid)
	def send(self,data,to=Kc,relay=False):
		A=data
		if isinstance(A,str):A=A.encode()
		if relay:self.link.send(7,A,dst=to,ttl=3)
		else:self.link.send(2,A,dst=to)
	def log(self,txt,force=False):
		A=utime.ticks_ms();print('LOG',txt)
		if not force and tdiff(A,self._af)<250:return
		self._af=A;self.link.send(8,str(txt).encode()[:Km],ttl=3)
	def show(self,img,ms=0):
		if ms>0:self._aa=tadd(utime.ticks_ms(),ms);self._z=img;self._bg=None
		else:self._bo=img
	def scroll(self,txt):A=utime.ticks_ms();display.scroll(txt,delay=70,wait=False);self._aa=tadd(A,len(txt)*6*70+300);self._z=None;self._bg=None
	def _c(self):
		try:
			A=open('app.py','rb');C=A.read(400);A.close()
			for B in C.split(b'\n'):
				if B.startswith(b'VERSION'):return int(B.split(b'=')[1].split(b'#')[0])
		except Exception:0
		return 0
	def _ah(self):
		if not self.vers[1]:return
		try:self._al=load_app_module()
		except Exception as A:self._b(A);return
		self._ba()
	def _ba(self):
		if self._al is None:return
		try:self.app=self._al.App(self);self.app_err=None;self.serve_ok[1]=True
		except Exception as A:self._b(A)
	def _i(self,name,*B):
		if self.app is None:return
		A=getattr(self.app,name,None)
		if A is None:return
		try:return A(*B)
		except Exception as C:self._b(C);return
	def _b(self,e):
		self.app=None;self.car.stop();self.serve_ok[1]=False;gc.collect();A='%s %s'%(type(e).__name__,e);self.app_err=A
		try:import sys;sys.print_exception(e)
		except Exception:print('App-Fehler:',A)
		self.log('App-Fehler: '+A,True);self.scroll('App '+type(e).__name__)
	def _g(self,now):
		A=0
		if self.leader==self.id:A|=1
		if self.alive==0:A|=2
		if not self.ready():A|=4
		if self.ota.dl:A|=8
		if self.app_err:A|=16
		if self.car.halt:A|=32
		if self.car.upset:A|=64
		B=self._i('status')
		if B is None:B=b''
		elif not isinstance(B,bytes):B=str(B).encode()
		C=struct.pack(Kb,self.leader,A,min(255,self.alive),self.vers[0],self.vers[1])+B[:24];self.link.send(1,C);self._ao=tadd(now,1000+random.randint(-200,200))
	def _bc(self,nid,now,rssi,fw=None,app=None,flags=0):
		B=flags;A=self.nbrs.get(nid)
		if A is None:self.nbrs[nid]=[now,rssi,fw or 0,app or 0,B]
		else:
			A[0]=now;A[1]=rssi
			if fw is not None:A[2]=fw;A[3]=app;A[4]=B
	def _bm(self,now):
		A=None if self.app_err else self.id;C=0
		for B in list(self.nbrs):
			D=self.nbrs[B];E=tdiff(now,D[0])
			if E>10000:del self.nbrs[B]
			elif E<=3500:
				C+=1
				if not D[4]&16 and(A is None or B<A):A=B
		self.alive=C;self.leader=self.id if A is None else A
	def _w(self,p,now):
		B=now;A=p.typ
		if A==1 and len(p.payload)>=10:F,C,G,D,E=struct.unpack(Kb,p.payload[:10]);self._bc(p.src,B,p.rssi,D,E,C);self._i('on_status',p.src,text(p.payload[10:]));self.ota.check(p.src,D,E,C,B)
		elif A==2 or A==7:
			if A==2:self._bc(p.src,B,p.rssi)
			self._i('on_message',p.src,p.payload)
		elif A==3:self._ap(p,B)
		elif A==5 and p.dst==self.id and len(p.payload)>=5:self.ota.serve(p)
		elif A==6 and self.ota.dl and len(p.payload)>13:self.ota.data(p,B)
	def _a(self,p):A=max(-128,min(127,p.rssi));self.link.send(4,struct.pack(Ka,p.seq,A),dst=p.src,ttl=3);self._ae=p.seq,utime.ticks_ms()
	def _ap(self,p,now):
		C=now;A=text(p.payload).split()
		if not A:return
		E=p.dst==self.id
		if p.dup:
			F,G=self._ae
			if E and not(F==p.seq and tdiff(C,G)<250):self._a(p)
			return
		if E:self._a(p)
		B=A[0];D=0
		if len(A)>1 and A[1].isdigit():D=int(A[1])
		if B=='silence':self._i('stop');self.car.off();self.silent_until=tadd(C,max(1,min(600,D or 10))*1000)
		elif B=='identify':self._ab=tadd(C,max(1,min(60,D or 3))*1000)
		elif B=='ping':0
		elif B=='reset':self._i('stop');self.car.off();utime.sleep_ms(100);machine.reset()
		elif not self.car.command(A):self._i('on_command',A)
	def _ai(self,now):
		A=now;C=pin_logo.is_touched()
		if C:
			if self._aj is None:self._aj=A
		elif self._aj is not None:
			if tdiff(A,self._aj)>=1000:B=self._an(A)
			else:
				B='%s N%d L%s F%d A%d K%s'%(short(self.id),self.alive,short(self.leader),self.vers[0],self.vers[1],self.car.heading())
				if self.app_err:B+=' '+self.app_err
			self._aj=None;self.scroll(B)
	def _an(self,now):
		A=[]
		for B in sorted(self.nbrs):
			C=self.nbrs[B]
			if tdiff(now,C[0])<=3500:A.append('%s:%d'%(short(B),C[1]))
		return' '.join(A)or'keine'
	def _az(self,now):
		C=now
		if self.silent_until is not None:A=Image.ASLEEP
		elif self._ab is not None and tdiff(C,self._ab)<0:A=Image.TARGET if C//125%2 else Kg
		elif self.car.halt:A=Image.NO
		elif self.car.upset:A=Image.SURPRISED
		else:
			self._ab=None
			if self._aa is not None:
				if tdiff(C,self._aa)<0:
					if self._z is not None:self._aw(self._z)
					return
				self._aa=None;self._z=None
			B=self.ota.dl
			if B and B.n:A=len(B.chunks)*25//B.n
			elif self.app is not None:A=self._bo
			elif self.app_err:A=Image.SAD
			elif self.leader==self.id and self.ready():A=Kh
			else:A=str(min(9,self.alive))
		self._aw(A)
	def _aw(self,img):
		A=img
		if A is None:return
		if A is not self._bg and A!=self._bg:
			if isinstance(A,int):display.show(Image(':'.join(''.join('9'if B*5+C<A else'0'for C in range(5))for B in range(5))))
			else:display.show(A)
			self._bg=A
def start(fw_ver):
	A=Node(fw_ver)
	while True:A.step();utime.sleep_ms(1)
