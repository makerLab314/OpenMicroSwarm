from sw_core import*
from microbit import display,uart,Image
import struct,utime
Qr=300
Qe=6
Qt=5000
Qb=Image('00000:09990:90909:09990:00000')
def _r(b):return''.join('%02x'%x for x in b)
class Gateway:
	def __init__(self,fw_ver):uart.init(baudrate=115200);self.id=device_id();self.fw_ver=fw_ver;self.link=Link(self.id,promiscuous=True,relay=False);self.pending={};self.buf=b'';self.next_stats=utime.ticks_add(utime.ticks_ms(),Qt);self.blink_until=0;display.show(Qb);self._q()
	def _q(self):print('G,%08X,%d,bereit'%(self.id,self.fw_ver))
	def step(self):
		while True:
			p=self.link.poll()
			if p is None:break
			self._ab(p)
		self._af();self._aj();now=utime.ticks_ms()
		if utime.ticks_diff(now,self.next_stats)>=0:l=self.link;print('S,%d,%d,%d,%d,%d,%d'%(l.n_tx,l.n_rx,l.n_dup,l.n_bad,l.n_foreign,len(self.pending)));self.next_stats=utime.ticks_add(now,Qt)
		display.set_pixel(4,4,9 if utime.ticks_diff(now,self.blink_until)<0 else 0);return False
	def shutdown(self):0
	def _ab(self,p):
		now=utime.ticks_ms();self.blink_until=utime.ticks_add(now,40);t=p.typ
		if t==Qy and len(p.payload)>=Kf:ld,fl,n,fw,app=struct.unpack(Kd,p.payload[:Kf]);st=text(p.payload[Kf:]).replace('\n',' ');print('B,%08X,%d,%08X,%d,%d,%d,%d,%d,%s'%(p.src,p.rssi,ld,fl,n,fw,app,now,st))
		elif t==Kac or t==Kad:print('M,%08X,%08X,%d,%d,%s'%(p.src,p.dst,p.rssi,now,_r(p.payload[:16])))
		elif t==Kab:print('L,%08X,%s'%(p.src,text(p.payload).replace('\n',' ')))
		elif t==Qx and len(p.payload)>=Kb and p.dst==self.id:
			seq,nr=struct.unpack(Ka,p.payload[:Kb]);e=self.pending.pop(seq,None)
			if e is not None:print('A,%08X,%d,%s,%d,%d,%d'%(p.src,seq,e[4],nr,p.rssi,now))
	def _af(self):
		if not uart.any():return
		data=uart.read()
		if not data:return
		self.buf+=data
		if len(self.buf)>256:self.buf=self.buf[-256:]
		while b'\n'in self.buf:
			line,self.buf=self.buf.split(b'\n',1)
			try:self._k(line.decode().strip())
			except Exception as e:print('ERR,%s'%e)
	def _k(self,line):
		if not line:return
		if line=='@gw':self._q();return
		parts=line.split(None,1)
		if len(parts)<2:print('ERR,Aufruf: <ziel|*> <befehl>');return
		dst=Kh if parts[0]=='*'else int(parts[0],16);txt=parts[1];name=txt.split()[0];seq,pkt=self.link.send(Qz,txt.encode(),dst=dst,ttl=Ko)
		if dst!=Kh:self.pending[seq]=[pkt,1,utime.ticks_add(utime.ticks_ms(),Qr),dst,name]
		else:self.link.transmit(pkt,60)
		print('OK,%d,%s,%08X'%(seq,name,dst))
	def _aj(self):
		if not self.pending:return
		now=utime.ticks_ms()
		for seq in list(self.pending):
			e=self.pending[seq]
			if utime.ticks_diff(now,e[2])<0:continue
			if e[1]>=Qe:print('X,%08X,%d,%s'%(e[3],seq,e[4]));del self.pending[seq]
			else:self.link.transmit(e[0]);e[1]+=1;e[2]=utime.ticks_add(now,Qr)
