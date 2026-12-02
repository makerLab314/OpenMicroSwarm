import radio,struct,random,machine,utime
Ki=42
Kw=17
Ql=6
Qk=128
Qm=16
Qd=167
Kaf=4
Kh=4294967295
Kx='>BBBBIIH'
Ky=14
Qf=Qk-Ky
Qy=1
Kac=2
Qz=3
Qx=4
Kae=5
Kaa=6
Kad=7
Kab=8
Kd='>IBBHH'
Kf=10
Qu=24
Qp='>BHH'
Qq=5
Kk='>BHHHHI'
Kl=13
Ka='>Hb'
Kb=3
Kt=1
Kr=2
Kv=4
Ku=8
Ks=16
Qo=Qz,Qx,Kad,Kab
Ko=3
Kn=15000
Km=64
Qn=5,40
Kp='sw_core.py','sw_node.py','sw_ota.py','sw_gw.py','main.py','app.py'
Qi=5
Kq=0
Kc=1
def kind(fi):return Kq if fi<Qi else Kc
def device_id():
	B=bytes(machine.unique_id())+b'\x00'*8;C,D=struct.unpack('>II',B[:8]);A=(C^D)&4294967295
	if A==0 or A==Kh:A=1
	return A
def short(nid):return'%04X'%(nid&65535)
def text(b):
	try:return b.decode()
	except Exception:return''
def tadd(t,d):return utime.ticks_add(t,d)
def tdiff(a,b):return utime.ticks_diff(a,b)
class Packet:
	def __init__(self,typ,ttl,src,dst,seq,payload,rssi,dup):self.typ=typ;self.ttl=ttl;self.src=src;self.dst=dst;self.seq=seq;self.payload=payload;self.rssi=rssi;self.dup=dup
class Link:
	def __init__(self,nid,promiscuous=False,relay=True):radio.config(channel=Ki,group=Kw,power=Ql,length=Qk,queue=Qm);radio.on();self.id=nid;self.promiscuous=promiscuous;self.relay=relay;self._al=random.getrandbits(16);self._ak={};self._ac=[];self.n_tx=0;self.n_rx=0;self.n_dup=0;self.n_bad=0;self.n_foreign=0;self.n_relay=0
	def build(self,typ,payload=b'',dst=Kh,ttl=0):
		self._al=self._al+1&65535;A=self._al;B=struct.pack(Kx,Qd,Kaf,typ,ttl,self.id,dst,A)+payload
		if len(B)>Qk:raise ValueError('Nachricht zu lang (max %d Byte)'%Qf)
		return A,B
	def send(self,typ,payload=b'',dst=Kh,ttl=0,delay_ms=0):B,A=self.build(typ,payload,dst,ttl);self.transmit(A,delay_ms);return B,A
	def transmit(self,pkt,delay_ms=0):
		A=delay_ms
		if A>0:self._ac.append((utime.ticks_add(utime.ticks_ms(),A),pkt))
		else:radio.send_bytes(pkt);self.n_tx+=1
	def poll(self):
		B=utime.ticks_ms()
		if self._ac:
			C=[]
			for(D,E)in self._ac:
				if utime.ticks_diff(B,D)>=0:radio.send_bytes(E);self.n_tx+=1
				else:C.append((D,E))
			self._ac=C
		while True:
			try:A=radio.receive_full()
			except Exception:self.n_bad+=1;continue
			if A is None:return
			F=self._ad(A[0],A[1],B)
			if F is not None:return F
	def drain(self):
		while radio.receive_full()is not None:0
	def _ad(self,msg,rssi,now):
		C=msg
		if len(C)<Ky:self.n_bad+=1;return
		I,J,D,F,E,A,G=struct.unpack(Kx,C[:Ky])
		if I!=Qd or J!=Kaf:self.n_foreign+=1;return
		if E==self.id:return
		self.n_rx+=1;B=False
		if D in Qo:
			K=E,G;B=K in self._ak
			if B:self.n_dup+=1
			else:self._ag(E,G,now)
		if not B:
			if self.relay and F>0 and D in Qo and A!=self.id:H=bytearray(C);H[3]=F-1;self.transmit(bytes(H),random.randint(*Qn));self.n_relay+=1
		if not(A==Kh or A==self.id or self.promiscuous):return
		if B and not(D==Qz and A==self.id):return
		return Packet(D,F,E,A,G,C[Ky:],rssi,B)
	def _ag(self,src,seq,now):
		A=now;self._ak[src,seq]=A
		if len(self._ak)>Km:
			for B in list(self._ak):
				if utime.ticks_diff(A,self._ak[B])>Kn:del self._ak[B]
			if len(self._ak)>Km:C=sorted(self._ak.items(),key=lambda kv:utime.ticks_diff(A,kv[1]));self._ak=dict(C[:Km*3//4])
