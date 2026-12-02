from sw_core import*
from microbit import display,pin_logo,uart,Image
import gc,struct,random,machine,utime,sw_ota
Kg=1000
Ke=200
Qh=3500
Qg=10000
Kag=2500
Qc=250
Qa=Image('00000:90909:99999:99999:00000')
Kz=Image('00000:00000:00000:00000:00000')
def load_app_module():gc.collect();return __import__('app')
class Node:
	def __init__(self,fw_ver):now=utime.ticks_ms();self.id=device_id();self.link=Link(self.id);self.vers=[fw_ver,self._c()];self.serve_ok=[True,False];self.silent_until=None;self.ident_until=None;self.hold_until=None;self._s=None;self._as=None;self._am=None;self._x=None;self._aq=b'';self._t=None,0;self._u=tadd(now,-Qc);self.app=None;self.app_err=None;self._y=None;self.ota=sw_ota.Updater(self);self._ap(now);self._v()
	def _ap(self,now):self.boot=now;self.nbrs={};self.leader=self.id;self.alive=0;self.next_beacon=tadd(now,random.randrange(Kg))
	def step(self):
		now=utime.ticks_ms();self._w(now)
		if self.silent_until is not None:
			if tdiff(now,self.silent_until)<0:self.link.drain();self._ah(now);return self._h()
			self.silent_until=None;self._ap(now);self._ai()
		while True:
			p=self.link.poll()
			if p is None:break
			self._p(p,utime.ticks_ms())
		now=utime.ticks_ms();self.ota.step(now)
		if tdiff(now,self.next_beacon)>=0:self._d(now)
		self._ar(now);self._e('loop',now);self._ah(now);return self._h()
	def _h(self):
		if not uart.any():return False
		self._aq=(self._aq+(uart.read()or b''))[-16:];return b'@gw'in self._aq
	def shutdown(self):self._e('stop');self.app=None
	def is_leader(self):return self.leader==self.id
	def ready(self):return tdiff(utime.ticks_ms(),self.boot)>=Kag
	def neighbors(self):now=utime.ticks_ms();return[nid for(nid,e)in self.nbrs.items()if tdiff(now,e[0])<=Qh]
	def now(self):return utime.ticks_ms()
	def short(self,nid):return short(nid)
	def send(self,data,to=Kh,relay=False):
		if isinstance(data,str):data=data.encode()
		if relay:self.link.send(Kad,data,dst=to,ttl=Ko)
		else:self.link.send(Kac,data,dst=to)
	def log(self,txt,force=False):
		now=utime.ticks_ms();print('LOG',txt)
		if not force and tdiff(now,self._u)<Qc:return
		self._u=now;self.link.send(Kab,str(txt).encode()[:Qf],ttl=Ko)
	def show(self,img,ms=0):
		if ms>0:self.hold_until=tadd(utime.ticks_ms(),ms);self._s=img;self._am=None
		else:self._as=img
	def scroll(self,txt):now=utime.ticks_ms();display.scroll(txt,delay=70,wait=False);self.hold_until=tadd(now,len(txt)*6*70+300);self._s=None;self._am=None
	def _c(self):
		try:f=open('app.py','rb')
		except OSError:return 0
		head=f.read(400);f.close()
		for line in head.split(b'\n'):
			if line.startswith(b'VERSION'):
				num=b''
				for c in line.split(b'=')[1]:
					if 48<=c<=57:num+=bytes((c,))
					elif num:break
				return int(num.decode())if num else 0
		return 0
	def _v(self):
		if not self.vers[Kc]:return
		try:self._y=load_app_module()
		except Exception as e:self._b(e);return
		self._ai()
	def _ai(self):
		if self._y is None:return
		try:self.app=self._y.App(self);self.app_err=None;self.serve_ok[Kc]=True
		except Exception as e:self._b(e)
	def _e(self,name,*args):
		if self.app is None:return
		fn=getattr(self.app,name,None)
		if fn is None:return
		try:return fn(*args)
		except Exception as e:self._b(e);return
	def _b(self,e):
		self.app=None;self.serve_ok[Kc]=False;gc.collect();msg='%s %s'%(type(e).__name__,e);self.app_err=msg
		try:import sys;sys.print_exception(e)
		except Exception:print('App-Fehler:',msg)
		self.log('App-Fehler: '+msg,True);self.scroll('App '+type(e).__name__)
	def _d(self,now):
		flags=0
		if self.leader==self.id:flags|=Kt
		if self.alive==0:flags|=Kr
		if not self.ready():flags|=Kv
		if self.ota.dl:flags|=Ku
		if self.app_err:flags|=Ks
		st=self._e('status')
		if st is None:st=b''
		elif not isinstance(st,bytes):st=str(st).encode()
		payload=struct.pack(Kd,self.leader,flags,min(255,self.alive),self.vers[Kq],self.vers[Kc])+st[:Qu];self.link.send(Qy,payload);self.next_beacon=tadd(now,Kg+random.randint(-Ke,Ke))
	def _ak(self,nid,now,rssi,fw=None,app=None,flags=0):
		e=self.nbrs.get(nid)
		if e is None:self.nbrs[nid]=[now,rssi,fw or 0,app or 0,flags]
		else:
			e[0]=now;e[1]=rssi
			if fw is not None:e[2]=fw;e[3]=app;e[4]=flags
	def _ar(self,now):
		best=None if self.app_err else self.id;alive=0
		for nid in list(self.nbrs):
			e=self.nbrs[nid];age=tdiff(now,e[0])
			if age>Qg:del self.nbrs[nid]
			elif age<=Qh:
				alive+=1
				if not e[4]&Ks and(best is None or nid<best):best=nid
		self.alive=alive;self.leader=self.id if best is None else best
	def _p(self,p,now):
		t=p.typ
		if t==Qy and len(p.payload)>=Kf:_ld,fl,_n,fw,app=struct.unpack(Kd,p.payload[:Kf]);self._ak(p.src,now,p.rssi,fw,app,fl);self._e('on_status',p.src,text(p.payload[Kf:]));self.ota.check(p.src,fw,app,fl,now)
		elif t==Kac or t==Kad:
			if t==Kac:self._ak(p.src,now,p.rssi)
			self._e('on_message',p.src,p.payload)
		elif t==Qz:self._aa(p,now)
		elif t==Kae and p.dst==self.id and len(p.payload)>=Qq:self.ota.serve(p)
		elif t==Kaa and self.ota.dl and len(p.payload)>Kl:self.ota.data(p,now)
	def _a(self,p):rssi=max(-128,min(127,p.rssi));self.link.send(Qx,struct.pack(Ka,p.seq,rssi),dst=p.src,ttl=Ko);self._t=p.seq,utime.ticks_ms()
	def _aa(self,p,now):
		words=text(p.payload).split()
		if not words:return
		directed=p.dst==self.id
		if p.dup:
			seq,t=self._t
			if directed and not(seq==p.seq and tdiff(now,t)<250):self._a(p)
			return
		if directed:self._a(p)
		cmd=words[0];arg=0
		if len(words)>1 and words[1].isdigit():arg=int(words[1])
		if cmd=='silence':self._e('stop');self.silent_until=tadd(now,max(1,min(600,arg or 10))*1000)
		elif cmd=='identify':self.ident_until=tadd(now,max(1,min(60,arg or 3))*1000)
		elif cmd=='ping':0
		elif cmd=='reset':self._e('stop');utime.sleep_ms(100);machine.reset()
		else:self._e('on_command',words)
	def _w(self,now):
		t=pin_logo.is_touched()
		if t:
			if self._x is None:self._x=now
		elif self._x is not None:
			if tdiff(now,self._x)>=1000:txt=self._z(now)
			else:
				txt='%s N%d L%s F%d A%d'%(short(self.id),self.alive,short(self.leader),self.vers[Kq],self.vers[Kc])
				if self.app_err:txt+=' '+self.app_err
			self._x=None;self.scroll(txt)
	def _z(self,now):
		out=[]
		for nid in sorted(self.nbrs):
			e=self.nbrs[nid]
			if tdiff(now,e[0])<=Qh:out.append('%s:%d'%(short(nid),e[1]))
		return' '.join(out)or'keine'
	def _ah(self,now):
		if self.silent_until is not None:img=Image.ASLEEP
		elif self.ident_until is not None and tdiff(now,self.ident_until)<0:img=Image.TARGET if now//125%2 else Kz
		else:
			self.ident_until=None
			if self.hold_until is not None:
				if tdiff(now,self.hold_until)<0:
					if self._s is not None:self._ae(self._s)
					return
				self.hold_until=None;self._s=None
			dl=self.ota.dl
			if dl and dl.n:img=len(dl.chunks)*25//dl.n
			elif self.app is not None:img=self._as
			elif self.app_err:img=Image.SAD
			elif self.leader==self.id and self.ready():img=Qa
			else:img=str(min(9,self.alive))
		self._ae(img)
	def _ae(self,img):
		if img is None:return
		if img is not self._am and img!=self._am:
			if isinstance(img,int):display.show(Image(':'.join(''.join('9'if r*5+c<img else'0'for c in range(5))for r in range(5))))
			else:display.show(img)
			self._am=img
def start(fw_ver):
	dev=Node(fw_ver)
	while True:
		if dev.step():dev.shutdown();dev=None;gc.collect();import sw_gw;dev=sw_gw.Gateway(fw_ver)
		utime.sleep_ms(1)
