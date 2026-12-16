import radio,struct,random,machine,utime
Kl=167
Kc=4294967295
Kf='>BBBBIIH'
Km=114
Kb='>IBBHH'
Kp='>BHH'
Kd='>BHHHHI'
Ka='>Hb'
Ko=3,4,7,8
Kn=5,40
Ke='sw_core.py','sw_node.py','sw_ota.py','sw_fahr.py','main.py','app.py'
def kind(fi):return 0 if fi<5 else 1
def device_id():
	B=bytes(machine.unique_id())+b'\x00'*8;C,D=struct.unpack('>II',B[:8]);A=(C^D)&4294967295
	if A==0 or A==Kc:A=1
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
	def __init__(self,nid,promiscuous=False,relay=True):radio.config(channel=42,group=17,power=6,length=128,queue=16);radio.on();self.id=nid;self.promiscuous=promiscuous;self.relay=relay;self._be=random.getrandbits(16);self._bc={};self._as=[];self.n_tx=0;self.n_rx=0;self.n_dup=0;self.n_bad=0;self.n_foreign=0;self.n_relay=0
	def build(self,typ,payload=b'',dst=Kc,ttl=0):
		self._be=self._be+1&65535;A=self._be;B=struct.pack(Kf,Kl,5,typ,ttl,self.id,dst,A)+payload
		if len(B)>128:raise ValueError('zu lang')
		return A,B
	def send(self,typ,payload=b'',dst=Kc,ttl=0,delay_ms=0):B,A=self.build(typ,payload,dst,ttl);self.transmit(A,delay_ms);return B,A
	def transmit(self,pkt,delay_ms=0):
		A=delay_ms
		if A>0:self._as.append((utime.ticks_add(utime.ticks_ms(),A),pkt))
		else:radio.send_bytes(pkt);self.n_tx+=1
	def poll(self):
		B=utime.ticks_ms()
		if self._as:
			C=[]
			for(D,E)in self._as:
				if utime.ticks_diff(B,D)>=0:radio.send_bytes(E);self.n_tx+=1
				else:C.append((D,E))
			self._as=C
		while True:
			try:A=radio.receive_full()
			except Exception:self.n_bad+=1;continue
			if A is None:return
			F=self._at(A[0],A[1],B)
			if F is not None:return F
	def drain(self):
		while radio.receive_full()is not None:0
	def _at(self,msg,rssi,now):
		C=msg
		if len(C)<14:self.n_bad+=1;return
		I,J,D,F,E,A,G=struct.unpack(Kf,C[:14])
		if I!=Kl or J!=5:self.n_foreign+=1;return
		if E==self.id:return
		self.n_rx+=1;B=False
		if D in Ko:
			K=E,G;B=K in self._bc
			if B:self.n_dup+=1
			else:self._ay(E,G,now)
		if not B:
			if self.relay and F>0 and D in Ko and A!=self.id:H=bytearray(C);H[3]=F-1;self.transmit(bytes(H),random.randint(*Kn));self.n_relay+=1
		if not(A==Kc or A==self.id or self.promiscuous):return
		if B and not(D==3 and A==self.id):return
		return Packet(D,F,E,A,G,C[14:],rssi,B)
	def _ay(self,src,seq,now):
		A=now;self._bc[src,seq]=A
		if len(self._bc)>64:
			for B in list(self._bc):
				if utime.ticks_diff(A,self._bc[B])>15000:del self._bc[B]
			if len(self._bc)>64:C=sorted(self._bc.items(),key=lambda kv:utime.ticks_diff(A,kv[1]));self._bc=dict(C[:48])
