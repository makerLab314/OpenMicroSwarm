from sw_core import Ka,Kb,Kc,Link,device_id,text
from microbit import display,uart,Image
import struct,utime
Kq=300
Ki=Image('00000:09990:90909:09990:00000')
def _y(b):return''.join('%02x'%A for A in b)
class Gateway:
	def __init__(self,fw_ver):uart.init(baudrate=115200);self.id=device_id();self.fw_ver=fw_ver;self.link=Link(self.id,promiscuous=True,relay=False);self.pending={};self.buf=b'';self.next_stats=utime.ticks_add(utime.ticks_ms(),5000);self.blink_until=0;display.show(Ki);self._x()
	def _x(self):print('G,%08X,%d,bereit'%(self.id,self.fw_ver))
	def step(self):
		while True:
			C=self.link.poll()
			if C is None:break
			self._aq(C)
		self._ax();self._bb();B=utime.ticks_ms()
		if utime.ticks_diff(B,self.next_stats)>=0:A=self.link;print('S,%d,%d,%d,%d,%d,%d'%(A.n_tx,A.n_rx,A.n_dup,A.n_bad,A.n_foreign,len(self.pending)));self.next_stats=utime.ticks_add(B,5000)
		display.set_pixel(4,4,9 if utime.ticks_diff(B,self.blink_until)<0 else 0);return False
	def _aq(self,p):
		B=utime.ticks_ms();self.blink_until=utime.ticks_add(B,40);A=p.typ
		if A==1 and len(p.payload)>=10:E,F,G,H,I=struct.unpack(Kb,p.payload[:10]);J=text(p.payload[10:]).replace('\n',' ');print('B,%08X,%d,%08X,%d,%d,%d,%d,%d,%s'%(p.src,p.rssi,E,F,G,H,I,B,J))
		elif A==2 or A==7:print('M,%08X,%08X,%d,%d,%s'%(p.src,p.dst,p.rssi,B,_y(p.payload[:16])))
		elif A==8:print('L,%08X,%s'%(p.src,text(p.payload).replace('\n',' ')))
		elif A==4 and len(p.payload)>=3 and p.dst==self.id:
			C,K=struct.unpack(Ka,p.payload[:3]);D=self.pending.pop(C,None)
			if D is not None:print('A,%08X,%d,%s,%d,%d,%d'%(p.src,C,D[4],K,p.rssi,B))
	def _ax(self):
		if not uart.any():return
		A=uart.read()
		if not A:return
		self.buf+=A
		if len(self.buf)>256:self.buf=self.buf[-256:]
		while b'\n'in self.buf:
			B,self.buf=self.buf.split(b'\n',1)
			try:self._o(B.decode().strip())
			except Exception as C:print('ERR,%s'%C)
	def _o(self,line):
		C=line
		if not C:return
		if C=='@gw':self._x();return
		A=C.split(None,1)
		if len(A)<2:print('ERR,Aufruf: <ziel|*> <befehl>');return
		B=Kc if A[0]=='*'else int(A[0],16);D=A[1];E=D.split()[0];F,G=self.link.send(3,D.encode(),dst=B,ttl=3)
		if B!=Kc:self.pending[F]=[G,1,utime.ticks_add(utime.ticks_ms(),Kq),B,E]
		else:self.link.transmit(G,60)
		print('OK,%d,%s,%08X'%(F,E,B))
	def _bb(self):
		if not self.pending:return
		C=utime.ticks_ms()
		for B in list(self.pending):
			A=self.pending[B]
			if utime.ticks_diff(C,A[2])<0:continue
			if A[1]>=6:print('X,%08X,%d,%s'%(A[3],B,A[4]));del self.pending[B]
			else:self.link.transmit(A[0]);A[1]+=1;A[2]=utime.ticks_add(C,Kq)
def start(fw_ver):
	A=Gateway(fw_ver)
	while True:A.step();utime.sleep_ms(1)
