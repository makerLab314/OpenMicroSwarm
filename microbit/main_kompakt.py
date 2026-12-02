# micro:bit Schwarm - kompakte Variante (gleiche Funktion wie main.py)
# Rolle: "knoten" oder "observer"
ROLE = "knoten"
# Bei jeder Code-Änderung um 1 erhöhen
CODE_VERSION = 2
from microbit import display,button_a,button_b,pin0,pin1,pin2,pin_logo,uart,Image
import music,gc,radio,struct,random,machine,utime
CHANNEL=42
GROUP=17
POWER=6
PKT_LEN=128
QUEUE=24
MAGIC=167
VERSION=2
BROADCAST=4294967295
HDR='>BBBBIIH'
HDR_LEN=14
T_BEACON=1
T_FLASH=2
T_CMD=3
T_ACK=4
T_REQ=5
T_DATA=6
BEACON_FMT='>IHHHBBH'
BEACON_LEN=14
REQ_FMT='>HH'
DATA_FMT='>HHHHI'
DATA_HDR=12
CMD_FMT='>BHH'
ACK_FMT='>HBb'
F_LEADER=1
F_ALONE=2
F_WARMUP=4
F_UPDATE=8
C_RESYNC=1
C_PERIOD=2
C_SILENCE=3
C_IDENTIFY=4
C_PING=5
C_RESET=6
C_SOUND=7
CMD_IDS={'resync':C_RESYNC,'period':C_PERIOD,'silence':C_SILENCE,'identify':C_IDENTIFY,'ping':C_PING,'reset':C_RESET,'sound':C_SOUND}
RELAY_TYPES=T_CMD,T_ACK
DEFAULT_TTL=3
DEDUP_MS=15000
DEDUP_MAX=96
RELAY_JITTER_MS=5,40
def device_id():
	u=bytes(machine.unique_id())+b'\x00'*8;a,b=struct.unpack('>II',u[:8]);nid=(a^b)&4294967295
	if nid==0 or nid==BROADCAST:nid=1
	return nid
def short(nid):return'%04X'%(nid&65535)
class Packet:
	def __init__(self,typ,ttl,src,dst,seq,payload,rssi,dup):self.typ=typ;self.ttl=ttl;self.src=src;self.dst=dst;self.seq=seq;self.payload=payload;self.rssi=rssi;self.dup=dup
class Link:
	def __init__(self,nid,promiscuous=False,relay=True):radio.config(channel=CHANNEL,group=GROUP,power=POWER,length=PKT_LEN,queue=QUEUE);radio.on();self.id=nid;self.promiscuous=promiscuous;self.relay=relay;self._seq=random.getrandbits(16);self._seen={};self._outbox=[];self.n_tx=0;self.n_rx=0;self.n_dup=0;self.n_bad=0;self.n_foreign=0;self.n_relay=0
	def build(self,typ,payload=b'',dst=BROADCAST,ttl=0):
		self._seq=self._seq+1&65535;seq=self._seq;pkt=struct.pack(HDR,MAGIC,VERSION,typ,ttl,self.id,dst,seq)+payload
		if len(pkt)>PKT_LEN:raise ValueError('Paket zu lang')
		return seq,pkt
	def send(self,typ,payload=b'',dst=BROADCAST,ttl=0,delay_ms=0):seq,pkt=self.build(typ,payload,dst,ttl);self.transmit(pkt,delay_ms);return seq,pkt
	def transmit(self,pkt,delay_ms=0):
		if delay_ms>0:self._outbox.append((utime.ticks_add(utime.ticks_ms(),delay_ms),pkt))
		else:radio.send_bytes(pkt);self.n_tx+=1
	def poll(self):
		now=utime.ticks_ms()
		if self._outbox:
			keep=[]
			for(due,pkt)in self._outbox:
				if utime.ticks_diff(now,due)>=0:radio.send_bytes(pkt);self.n_tx+=1
				else:keep.append((due,pkt))
			self._outbox=keep
		while True:
			try:m=radio.receive_full()
			except Exception:self.n_bad+=1;continue
			if m is None:return
			p=self._parse(m[0],m[1],now)
			if p is not None:return p
	def drain(self):
		while radio.receive_full()is not None:0
	def _parse(self,msg,rssi,now):
		if len(msg)<HDR_LEN:self.n_bad+=1;return
		magic,ver,typ,ttl,src,dst,seq=struct.unpack(HDR,msg[:HDR_LEN])
		if magic!=MAGIC or ver!=VERSION:self.n_foreign+=1;return
		if src==self.id:return
		self.n_rx+=1;dup=False
		if typ in RELAY_TYPES:
			key=src,seq;dup=key in self._seen
			if dup:self.n_dup+=1
			else:self._remember(src,seq,now)
		if not dup:
			if self.relay and ttl>0 and typ in RELAY_TYPES and dst!=self.id:b=bytearray(msg);b[3]=ttl-1;self.transmit(bytes(b),random.randint(*RELAY_JITTER_MS));self.n_relay+=1
		if not(dst==BROADCAST or dst==self.id or self.promiscuous):return
		if dup and not(typ==T_CMD and dst==self.id):return
		return Packet(typ,ttl,src,dst,seq,msg[HDR_LEN:],rssi,dup)
	def _remember(self,src,seq,now):
		self._seen[src,seq]=now
		if len(self._seen)>DEDUP_MAX:
			for k in list(self._seen):
				if utime.ticks_diff(now,self._seen[k])>DEDUP_MS:del self._seen[k]
			if len(self._seen)>DEDUP_MAX:items=sorted(self._seen.items(),key=lambda kv:utime.ticks_diff(now,kv[1]));self._seen=dict(items[:DEDUP_MAX*3//4])
PIN_RED=pin0
PIN_YELLOW=pin1
PIN_GREEN=pin2
DEFAULT_PERIOD=1200
MIN_PERIOD=300
MAX_PERIOD=10000
EPSILON=.15
REFRACTORY=.2
FLASH_MS=150
BEACON_MS=1000
BEACON_JITTER=200
NEIGHBOR_TIMEOUT=3500
NEIGHBOR_FORGET=10000
WARMUP_MS=2500
CHUNK=100
UPD_RETRY_MS=80
UPD_TRIES=8
IMG_FLASH=Image('99999:99999:99999:99999:99999')
IMG_LEADER=Image('00000:90909:99999:99999:00000')
IMG_SILENT=Image.ASLEEP
IMG_IDENT=Image.TARGET
def adler(a,b,data):
	for x in data:a=(a+x)%65521;b=(b+a)%65521
	return a,b
def _add(t,d):return utime.ticks_add(t,d)
def _diff(a,b):return utime.ticks_diff(a,b)
class Node:
	def __init__(self):self.id=device_id();self.link=Link(self.id);self._start(utime.ticks_ms());self.period=DEFAULT_PERIOD;self.cfg_ver=0;self.silent_until=None;self.ident_until=None;self.hold_display_until=None;self._shown=None;self._pins=None;self._last_ack=None,0;self.sound=False;self._b_down=None;self._logo=False;self.code_ver=CODE_VERSION;self.code_len,self.code_sum=self._scan();self._f=None;self._fidx=0;self.upd=None;self.upd_block=None
	def _start(self,now):self.boot=now;self.nbrs={};self.leader=self.id;self.alive=0;self.last_flash=_add(now,-random.randrange(DEFAULT_PERIOD));self.flash_until=now;self.next_beacon=_add(now,random.randrange(BEACON_MS))
	def step(self):
		now=utime.ticks_ms();self._buttons(now)
		if self.silent_until is not None:
			if _diff(now,self.silent_until)<0:self.link.drain();self._render(now);return
			self.silent_until=None;self._start(now)
		while True:
			p=self.link.poll()
			if p is None:break
			self._handle(p,utime.ticks_ms())
		now=utime.ticks_ms();self._upd_step(now)
		if _diff(now,self.last_flash)>=self.period:self._fire(now)
		if _diff(now,self.next_beacon)>=0:self._beacon(now)
		self._update_leader(now);self._render(now)
	def _fire(self,now):
		self.last_flash=now;self.flash_until=_add(now,FLASH_MS);self.link.send(T_FLASH)
		if self.sound:music.pitch(1319 if self.leader==self.id else 880,50,pin=None,wait=False)
	def _on_flash(self,now):
		phase=_diff(now,self.last_flash)
		if phase<REFRACTORY*self.period:return
		new_phase=phase+phase*EPSILON
		if new_phase>=self.period:self._fire(now)
		else:self.last_flash=_add(now,-int(new_phase))
	def _warm(self,now):return _diff(now,self.boot)<WARMUP_MS
	def _beacon(self,now):
		flags=0
		if self.leader==self.id:flags|=F_LEADER
		if self.alive==0:flags|=F_ALONE
		if self._warm(now):flags|=F_WARMUP
		if self.upd:flags|=F_UPDATE
		phase=max(0,min(65535,_diff(now,self.last_flash)));payload=struct.pack(BEACON_FMT,self.leader,self.cfg_ver,self.period,phase,min(255,self.alive),flags,self.code_ver);self.link.send(T_BEACON,payload);self.next_beacon=_add(now,BEACON_MS+random.randint(-BEACON_JITTER,BEACON_JITTER))
	def _adopt_cfg(self,ver,period):
		if not MIN_PERIOD<=period<=MAX_PERIOD:return
		if ver>self.cfg_ver or ver==self.cfg_ver and period>self.period:self.cfg_ver=ver;self.period=period
	def _seen(self,nid,now,rssi,leader=None,code=0):
		e=self.nbrs.get(nid)
		if e is None:self.nbrs[nid]=[now,rssi,leader,code]
		else:
			e[0]=now;e[1]=rssi
			if leader is not None:e[2]=leader;e[3]=code
	def _update_leader(self,now):
		best=self.id;alive=0
		for nid in list(self.nbrs):
			age=_diff(now,self.nbrs[nid][0])
			if age>NEIGHBOR_FORGET:del self.nbrs[nid]
			elif age<=NEIGHBOR_TIMEOUT:
				alive+=1
				if nid<best:best=nid
		self.alive=alive;self.leader=best
	def _handle(self,p,now):
		if p.typ==T_BEACON and len(p.payload)>=BEACON_LEN:
			leader,ver,period,_ph,_n,_f,code=struct.unpack(BEACON_FMT,p.payload[:BEACON_LEN]);self._seen(p.src,now,p.rssi,leader,code);self._adopt_cfg(ver,period)
			if code>self.code_ver and not self.upd and self.upd_block is None:self._upd_begin(code,p.src,now)
		elif p.typ==T_FLASH:self._seen(p.src,now,p.rssi);self._on_flash(now)
		elif p.typ==T_CMD and len(p.payload)>=5:self._on_cmd(p,now)
		elif p.typ==T_REQ and p.dst==self.id and len(p.payload)>=4:self._serve(p)
		elif p.typ==T_DATA and self.upd and len(p.payload)>DATA_HDR:self._upd_data(p,now)
	def _ack(self,p,cmd):rssi=max(-128,min(127,p.rssi));self.link.send(T_ACK,struct.pack(ACK_FMT,p.seq,cmd,rssi),dst=p.src,ttl=DEFAULT_TTL);self._last_ack=p.seq,utime.ticks_ms()
	def _on_cmd(self,p,now):
		cmd,a1,a2=struct.unpack(CMD_FMT,p.payload[:5]);directed=p.dst==self.id
		if p.dup:
			seq,t=self._last_ack
			if directed and not(seq==p.seq and _diff(now,t)<250):self._ack(p,cmd)
			return
		if directed:self._ack(p,cmd)
		if cmd==C_RESYNC:self.last_flash=_add(now,-random.randrange(self.period))
		elif cmd==C_PERIOD:self._adopt_cfg(a2,a1)
		elif cmd==C_SILENCE:self.silent_until=_add(now,max(1,min(600,a1))*1000)
		elif cmd==C_IDENTIFY:self.ident_until=_add(now,max(1,min(60,a1 or 3))*1000)
		elif cmd==C_SOUND:self.sound=a1==1
		elif cmd==C_RESET:utime.sleep_ms(100);machine.reset()
	def _scan(self):
		try:f=open('main.py','rb')
		except OSError:return 0,0
		n,a,b=0,1,0
		while True:
			d=f.read(CHUNK)
			if not d:break
			n+=len(d);a,b=adler(a,b,d)
		f.close();return n,b<<16|a
	def _chunk(self,i):
		if self._f is None or i<self._fidx:
			if self._f:self._f.close()
			self._f=open('main.py','rb');self._fidx=0
		while self._fidx<i:self._f.read(CHUNK);self._fidx+=1
		self._fidx+=1;return self._f.read(CHUNK)
	def _serve(self,p):
		ver,i=struct.unpack(REQ_FMT,p.payload[:4]);n=(self.code_len+CHUNK-1)//CHUNK
		if ver!=self.code_ver or not self.code_len or i>=n:return
		head=struct.pack(DATA_FMT,ver,i,n,self.code_len,self.code_sum);self.link.send(T_DATA,head+self._chunk(i))
	def _upd_begin(self,ver,src,now):gc.collect();self.upd=[ver,src,0,0,0,[],1,0,_add(now,-UPD_RETRY_MS),0]
	def _upd_step(self,now):
		u=self.upd
		if self.upd_block is not None and _diff(now,self.upd_block)>=0:self.upd_block=None
		if not u or _diff(now,u[8])<UPD_RETRY_MS:return
		if u[9]>=UPD_TRIES:
			others=[i for(i,e)in self.nbrs.items()if e[3]==u[0]and _diff(now,e[0])<=NEIGHBOR_TIMEOUT]
			if others:u[1]=random.choice(others)
			u[9]=0
		self.link.send(T_REQ,struct.pack(REQ_FMT,u[0],len(u[5])),dst=u[1]);u[8]=now;u[9]+=1
	def _upd_data(self,p,now):
		u=self.upd;ver,i,n,total,csum=struct.unpack(DATA_FMT,p.payload[:DATA_HDR])
		if ver!=u[0]or i!=len(u[5]):return
		if i==0:u[2],u[3],u[4]=n,total,csum
		elif n!=u[2]or csum!=u[4]:return
		d=p.payload[DATA_HDR:]
		try:u[5].append(d)
		except MemoryError:self._upd_fail(now);return
		u[6],u[7]=adler(u[6],u[7],d);u[8]=_add(now,-UPD_RETRY_MS);u[9]=0
		if len(u[5])==u[2]:self._upd_finish(now)
	def _upd_finish(self,now):
		u=self.upd;size=sum(len(c)for c in u[5])
		if size!=u[3]or u[7]<<16|u[6]!=u[4]:self._upd_fail(now);return
		if self._f:self._f.close();self._f=None
		f=open('main.py','wb')
		for c in u[5]:f.write(c)
		f.close();display.show(Image.YES);utime.sleep_ms(300);machine.reset()
	def _upd_fail(self,now):self.upd=None;gc.collect();self.upd_block=_add(now,30000);display.show(Image.SAD);self.hold_display_until=_add(now,1000);self._shown=None
	def _buttons(self,now):
		if button_a.was_pressed():self.last_flash=_add(now,-random.randrange(self.period))
		if button_b.is_pressed():
			if self._b_down is None:self._b_down=now
		elif self._b_down is not None:
			if _diff(now,self._b_down)>=1000:txt=self._nbr_list(now)
			else:txt='%s N%d L%s P%d V%d'%(short(self.id),self.alive,short(self.leader),self.period,self.code_ver)
			self._b_down=None;self._scroll(txt,now)
		button_b.was_pressed();logo=pin_logo.is_touched()
		if logo and not self._logo:self.sound=not self.sound;display.show(Image.MUSIC_QUAVER if self.sound else Image.NO);self.hold_display_until=_add(now,600);self._shown=None
		self._logo=logo
	def _nbr_list(self,now):
		out=[]
		for nid in sorted(self.nbrs):
			e=self.nbrs[nid]
			if _diff(now,e[0])<=NEIGHBOR_TIMEOUT:out.append('%s:%d'%(short(nid),e[1]))
		return' '.join(out)or'keine'
	def _scroll(self,txt,now):display.scroll(txt,delay=70,wait=False);self.hold_display_until=_add(now,len(txt)*6*70+300);self._shown=None
	def _render(self,now):
		if self.silent_until is not None:pins=0,0,0;img=IMG_SILENT
		elif self.ident_until is not None and _diff(now,self.ident_until)<0:on=now//125%2;pins=on,on,on;img=IMG_IDENT
		else:
			self.ident_until=None;warm=self._warm(now);flash=_diff(now,self.flash_until)<0;leader=self.leader==self.id and not warm;pins=1 if self.alive==0 and not warm else 0,1 if leader else 0,1 if flash else 0
			if flash:img=IMG_FLASH
			elif self.upd and self.upd[2]:img=len(self.upd[5])*25//self.upd[2]
			elif leader:img=IMG_LEADER
			else:img=str(min(9,self.alive))
		if pins!=self._pins:PIN_RED.write_digital(pins[0]);PIN_YELLOW.write_digital(pins[1]);PIN_GREEN.write_digital(pins[2]);self._pins=pins
		if self.hold_display_until is not None:
			if _diff(now,self.hold_display_until)<0:return
			self.hold_display_until=None
		if img is not self._shown and img!=self._shown:
			if isinstance(img,int):display.show(Image(':'.join(''.join('9'if r*5+c<img else'0'for c in range(5))for r in range(5))))
			else:display.show(img)
			self._shown=img
RETRY_MS=300
MAX_TRIES=6
STATS_MS=5000
IMG_OBSERVER=Image('00000:09990:90909:09990:00000')
class Gateway:
	def __init__(self):uart.init(baudrate=115200);self.id=device_id();self.link=Link(self.id,promiscuous=True,relay=False);self.pending={};self.max_ver=0;self.buf=b'';self.next_stats=utime.ticks_add(utime.ticks_ms(),STATS_MS);self.blink_until=0;display.show(IMG_OBSERVER);print('G,%08X,bereit'%self.id)
	def step(self):
		while True:
			p=self.link.poll()
			if p is None:break
			self._on_packet(p)
		self._read_pc();self._retries();now=utime.ticks_ms()
		if utime.ticks_diff(now,self.next_stats)>=0:l=self.link;print('S,%d,%d,%d,%d,%d,%d'%(l.n_tx,l.n_rx,l.n_dup,l.n_bad,l.n_foreign,len(self.pending)));self.next_stats=utime.ticks_add(now,STATS_MS)
		display.set_pixel(4,4,9 if utime.ticks_diff(now,self.blink_until)<0 else 0)
	def _on_packet(self,p):
		now=utime.ticks_ms();self.blink_until=utime.ticks_add(now,40)
		if p.typ==T_BEACON and len(p.payload)>=BEACON_LEN:
			ld,ver,per,ph,n,fl,code=struct.unpack(BEACON_FMT,p.payload[:BEACON_LEN])
			if ver>self.max_ver:self.max_ver=ver
			print('B,%08X,%d,%08X,%d,%d,%d,%d,%d,%d,%d'%(p.src,p.rssi,ld,ver,per,ph,n,fl,now,code))
		elif p.typ==T_FLASH:print('F,%08X,%d,%d'%(p.src,p.rssi,now))
		elif p.typ==T_ACK and len(p.payload)>=4:
			seq,cmd,nr=struct.unpack(ACK_FMT,p.payload[:4])
			if p.dst==self.id:
				if seq in self.pending:del self.pending[seq];print('A,%08X,%d,%d,%d,%d,%d'%(p.src,seq,cmd,nr,p.rssi,now))
		elif p.typ==T_CMD and len(p.payload)>=5:cmd,a1,a2=struct.unpack(CMD_FMT,p.payload[:5]);print('C,%08X,%08X,%d,%d,%d'%(p.src,p.dst,cmd,a1,a2))
	def _read_pc(self):
		if not uart.any():return
		data=uart.read()
		if not data:return
		self.buf+=data
		if len(self.buf)>256:self.buf=self.buf[-256:]
		while b'\n'in self.buf:
			line,self.buf=self.buf.split(b'\n',1)
			try:self._command(line.decode().strip())
			except Exception as e:print('ERR,%s'%e)
	def _command(self,line):
		if not line:return
		parts=line.split();name=parts[0].lower()
		if name not in CMD_IDS:print('ERR,unbekannt:%s'%name);return
		cmd=CMD_IDS[name];dst=BROADCAST
		if len(parts)>1 and parts[1]!='*':dst=int(parts[1],16)
		a1=int(parts[2])if len(parts)>2 else 0;a2=0
		if cmd==C_PERIOD:self.max_ver=self.max_ver+1&65535;a2=self.max_ver
		payload=struct.pack(CMD_FMT,cmd,a1&65535,a2);seq,pkt=self.link.send(T_CMD,payload,dst=dst,ttl=DEFAULT_TTL)
		if dst!=BROADCAST:self.pending[seq]=[pkt,1,utime.ticks_add(utime.ticks_ms(),RETRY_MS),dst,cmd]
		else:self.link.transmit(pkt,60)
		print('OK,%d,%s,%08X'%(seq,name,dst))
	def _retries(self):
		if not self.pending:return
		now=utime.ticks_ms()
		for seq in list(self.pending):
			e=self.pending[seq]
			if utime.ticks_diff(now,e[2])<0:continue
			if e[1]>=MAX_TRIES:print('X,%08X,%d,%d'%(e[3],seq,e[4]));del self.pending[seq]
			else:self.link.transmit(e[0]);e[1]+=1;e[2]=utime.ticks_add(now,RETRY_MS)
def start():
	if ROLE=='observer':dev=Gateway()
	else:dev=Node()
	while True:dev.step();utime.sleep_ms(1)
if __name__=='__main__':start()