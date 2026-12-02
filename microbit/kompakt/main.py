# OpenMicroSwarm Framework, kompakt. Erzeugt mit tools/kompakt.py aus main.py
x=b'\n'
w='rb'
v=max
u=isinstance
t=list
s=bytes
h=' '
g='stop'
f=int
e=str
V=min
R=b''
L=Exception
J=True
G=False
F=print
C=len
A=None
FW_VERSION=1
from microbit import display as N,pin_logo as AI,uart as S,Image as K
import gc,radio as O,struct as E,random as T,machine as i,utime as B
AJ=42
AK=17
AL=6
j=128
AM=24
y=167
z=3
M=4294967295
A0='>BBBBIIH'
W=14
A1=j-W
k=1
X=2
Y=3
l=4
A2=5
A3=6
Z=7
m=8
n='>IBBHH'
P=10
AN=24
A4='>BHH'
A5=5
A6='>BHHHHI'
o=13
A7='>Hb'
A8=3
AO=1
AP=2
AQ=4
AR=8
p=16
A9=Y,l,Z,m
a=3
AS=15000
q=96
AT=5,40
b='main.py','app.py'
Q=0
H=1
def AA():
	B=s(i.unique_id())+b'\x00'*8;C,D=E.unpack('>II',B[:8]);A=(C^D)&4294967295
	if A==0 or A==M:A=1
	return A
def short(nid):return'%04X'%(nid&65535)
def c(b):
	try:return b.decode()
	except L:return''
def I(t,d):return B.ticks_add(t,d)
def D(a,b):return B.ticks_diff(a,b)
def AB(a,b,data):
	for A in data:a=(a+A)%65521;b=(b+a)%65521
	return a,b
def load_app_module():gc.collect();return __import__('app')
class AU:
	def __init__(A,typ,ttl,src,dst,seq,payload,rssi,dup):A.typ=typ;A.ttl=ttl;A.src=src;A.dst=dst;A.seq=seq;A.payload=payload;A.rssi=rssi;A.dup=dup
class AC:
	def __init__(A,nid,promiscuous=G,relay=J):O.config(channel=AJ,group=AK,power=AL,length=j,queue=AM);O.on();A.id=nid;A.promiscuous=promiscuous;A.relay=relay;A._seq=T.getrandbits(16);A._seen={};A._outbox=[];A.n_tx=0;A.n_rx=0;A.n_dup=0;A.n_bad=0;A.n_foreign=0;A.n_relay=0
	def build(A,typ,payload=R,dst=M,ttl=0):
		A._seq=A._seq+1&65535;B=A._seq;D=E.pack(A0,y,z,typ,ttl,A.id,dst,B)+payload
		if C(D)>j:raise ValueError('Nachricht zu lang (max %d Byte)'%A1)
		return B,D
	def send(A,typ,payload=R,dst=M,ttl=0,delay_ms=0):C,B=A.build(typ,payload,dst,ttl);A.transmit(B,delay_ms);return C,B
	def transmit(A,pkt,delay_ms=0):
		C=delay_ms
		if C>0:A._outbox.append((B.ticks_add(B.ticks_ms(),C),pkt))
		else:O.send_bytes(pkt);A.n_tx+=1
	def poll(C):
		E=B.ticks_ms()
		if C._outbox:
			F=[]
			for(G,H)in C._outbox:
				if B.ticks_diff(E,G)>=0:O.send_bytes(H);C.n_tx+=1
				else:F.append((G,H))
			C._outbox=F
		while J:
			try:D=O.receive_full()
			except L:C.n_bad+=1;continue
			if D is A:return
			I=C._parse(D[0],D[1],E)
			if I is not A:return I
	def drain(B):
		while O.receive_full()is not A:0
	def _parse(A,msg,rssi,now):
		F=msg
		if C(F)<W:A.n_bad+=1;return
		N,O,H,J,I,B,K=E.unpack(A0,F[:W])
		if N!=y or O!=z:A.n_foreign+=1;return
		if I==A.id:return
		A.n_rx+=1;D=G
		if H in A9:
			P=I,K;D=P in A._seen
			if D:A.n_dup+=1
			else:A._remember(I,K,now)
		if not D:
			if A.relay and J>0 and H in A9 and B!=A.id:L=bytearray(F);L[3]=J-1;A.transmit(s(L),T.randint(*AT));A.n_relay+=1
		if not(B==M or B==A.id or A.promiscuous):return
		if D and not(H==Y and B==A.id):return
		return AU(H,J,I,B,K,F[W:],rssi,D)
	def _remember(A,src,seq,now):
		D=now;A._seen[src,seq]=D
		if C(A._seen)>q:
			for E in t(A._seen):
				if B.ticks_diff(D,A._seen[E])>AS:del A._seen[E]
			if C(A._seen)>q:F=sorted(A._seen.items(),key=lambda kv:B.ticks_diff(D,kv[1]));A._seen=dict(F[:q*3//4])
AD=1000
AE=200
d=3500
AV=10000
AW=2500
U=100
r=80
AX=8
AY=12
AZ=30000
AF=250
Aa=K('00000:90909:99999:99999:00000')
Ab=K.ASLEEP
Ac=K.TARGET
Ad=K('00000:00000:00000:00000:00000')
Ae=K.SAD
class Af:
	def __init__(A,fi,ver,src,now):A.fi=fi;A.ver=ver;A.src=src;A.n=0;A.total=0;A.csum=0;A.chunks=[];A.a=1;A.b=0;A.last=I(now,-r);A.tries=0;A.rounds=0
class Node:
	def __init__(C):D=B.ticks_ms();C.id=AA();C.link=AC(C.id);C.vers=[FW_VERSION,C._app_version()];C.sizes=[C._scan(Q),C._scan(H)];C.serve_ok=[J,G];C._f=A;C._fi=A;C._fidx=0;C.upd=A;C.upd_block=A;C.silent_until=A;C.ident_until=A;C.hold_until=A;C._hold_img=A;C._want=A;C._shown=A;C._logo_down=A;C._ubuf=R;C._last_ack=A,0;C._last_log=I(D,-AF);C.app=A;C.app_err=A;C._mod=A;C._start(D);C._load_app()
	def _start(A,now):A.boot=now;A.nbrs={};A.leader=A.id;A.alive=0;A.next_beacon=I(now,T.randrange(AD))
	def step(C):
		E=B.ticks_ms();C._logo(E)
		if C.silent_until is not A:
			if D(E,C.silent_until)<0:C.link.drain();C._render(E);return C._check_pc()
			C.silent_until=A;C._start(E);C._restart_app()
		while J:
			F=C.link.poll()
			if F is A:break
			C._handle(F,B.ticks_ms())
		E=B.ticks_ms();C._upd_step(E)
		if D(E,C.next_beacon)>=0:C._beacon(E)
		C._update_leader(E);C._call('loop',E);C._render(E);return C._check_pc()
	def _check_pc(A):
		if not S.any():return G
		A._ubuf=(A._ubuf+(S.read()or R))[-16:];return b'@gw'in A._ubuf
	def shutdown(B):B._call(g);B.app=A
	def is_leader(A):return A.leader==A.id
	def ready(A):return D(B.ticks_ms(),A.boot)>=AW
	def neighbors(A):C=B.ticks_ms();return[A for(A,B)in A.nbrs.items()if D(C,B[0])<=d]
	def now(A):return B.ticks_ms()
	def short(A,nid):return short(nid)
	def send(B,data,to=M,relay=G):
		A=data
		if u(A,e):A=A.encode()
		if relay:B.link.send(Z,A,dst=to,ttl=a)
		else:B.link.send(X,A,dst=to)
	def log(A,text,force=G):
		C=B.ticks_ms();F('LOG',text)
		if not force and D(C,A._last_log)<AF:return
		A._last_log=C;A.link.send(m,e(text).encode()[:A1],ttl=a)
	def show(C,img,ms=0):
		if ms>0:C.hold_until=I(B.ticks_ms(),ms);C._hold_img=img;C._shown=A
		else:C._want=img
	def scroll(D,txt):E=B.ticks_ms();N.scroll(txt,delay=70,wait=G);D.hold_until=I(E,C(txt)*6*70+300);D._hold_img=A;D._shown=A
	def _app_version(D):
		try:A=open(b[H],w)
		except OSError:return 0
		C=A.read(400);A.close()
		for B in C.split(x):
			if B.startswith(b'VERSION'):
				try:return f(B.split(b'=')[1].split(b'#')[0].strip())
				except L:return 0
		return 0
	def _load_app(A):
		if not A.vers[H]:return
		try:A._mod=load_app_module()
		except L as B:A._app_fail(B);return
		A._restart_app()
	def _restart_app(B):
		if B._mod is A:return
		try:B.app=B._mod.App(B);B.app_err=A;B.serve_ok[H]=J
		except L as C:B._app_fail(C)
	def _call(B,name,*D):
		if B.app is A:return
		C=getattr(B.app,name,A)
		if C is A:return
		try:return C(*D)
		except L as E:B._app_fail(E);return
	def _app_fail(B,e):
		B.app=A;B.serve_ok[H]=G;C='%s %s'%(type(e).__name__,e);B.app_err=C
		try:import sys;sys.print_exception(e)
		except L:F('App-Fehler:',C)
		B.log('App-Fehler: '+C,force=J);B.scroll('App '+type(e).__name__)
	def _beacon(B,now):
		C=0
		if B.leader==B.id:C|=AO
		if B.alive==0:C|=AP
		if not B.ready():C|=AQ
		if B.upd:C|=AR
		if B.app_err:C|=p
		D=B._call('status')
		if D is A:D=R
		elif not u(D,s):D=e(D).encode()
		F=E.pack(n,B.leader,C,V(255,B.alive),B.vers[Q],B.vers[H])+D[:AN];B.link.send(k,F);B.next_beacon=I(now,AD+T.randint(-AE,AE))
	def _seen(C,nid,now,rssi,fw=A,app=A,flags=0):
		D=flags;B=C.nbrs.get(nid)
		if B is A:C.nbrs[nid]=[now,rssi,fw or 0,app or 0,D]
		else:
			B[0]=now;B[1]=rssi
			if fw is not A:B[2]=fw;B[3]=app;B[4]=D
	def _can_serve(A,e,fi,ver,now):
		if e[2+fi]!=ver or D(now,e[0])>d:return G
		return fi==Q or not e[4]&p
	def _update_leader(A,now):
		C=A.id;E=0
		for B in t(A.nbrs):
			F=D(now,A.nbrs[B][0])
			if F>AV:del A.nbrs[B]
			elif F<=d:
				E+=1
				if B<C:C=B
		A.alive=E;A.leader=C
	def _handle(A,p,now):
		D=now;B=p.typ
		if B==k and C(p.payload)>=P:I,F,J,G,H=E.unpack(n,p.payload[:P]);A._seen(p.src,D,p.rssi,G,H,F);A._call('on_status',p.src,c(p.payload[P:]));A._check_versions(p.src,G,H,F,D)
		elif B==X or B==Z:
			if B==X:A._seen(p.src,D,p.rssi)
			A._call('on_message',p.src,p.payload)
		elif B==Y:A._on_cmd(p,D)
		elif B==A2 and p.dst==A.id and C(p.payload)>=A5:A._serve(p)
		elif B==A3 and A.upd and C(p.payload)>o:A._upd_data(p,D)
	def _ack(A,p):C=v(-128,V(127,p.rssi));A.link.send(l,E.pack(A7,p.seq,C),dst=p.src,ttl=a);A._last_ack=p.seq,B.ticks_ms()
	def _on_cmd(A,p,now):
		G=now;E=c(p.payload).split()
		if not E:return
		J=p.dst==A.id
		if p.dup:
			K,L=A._last_ack
			if J and not(K==p.seq and D(G,L)<250):A._ack(p)
			return
		if J:A._ack(p)
		F=E[0];H=0
		if C(E)>1 and E[1].isdigit():H=f(E[1])
		if F=='silence':A._call(g);A.silent_until=I(G,v(1,V(600,H or 10))*1000)
		elif F=='identify':A.ident_until=I(G,v(1,V(60,H or 3))*1000)
		elif F=='ping':0
		elif F=='reset':A._call(g);B.sleep_ms(100);i.reset()
		else:A._call('on_command',E)
	def _scan(G,fi):
		try:E=open(b[fi],w)
		except OSError:return 0,0
		F,A,B=0,1,0
		while J:
			D=E.read(U)
			if not D:break
			F+=C(D);A,B=AB(A,B,D)
		E.close();return F,B<<16|A
	def _chunk(B,fi,i):
		if B._f is A or B._fi!=fi or i<B._fidx:B._close();B._f=open(b[fi],w);B._fi=fi;B._fidx=0
		while B._fidx<i:B._f.read(U);B._fidx+=1
		B._fidx+=1;return B._f.read(U)
	def _close(B):
		if B._f:B._f.close()
		B._f=A
	def _check_versions(B,src,fw,app,flags,now):
		if B.upd or B.upd_block is not A:return
		if fw>B.vers[Q]:B._upd_begin(Q,fw,src,now)
		elif app>B.vers[H]and not flags&p:B._upd_begin(H,app,src,now)
	def _serve(B,p):
		A,F,C=E.unpack(A4,p.payload[:A5])
		if A>H or not B.serve_ok[A]or F!=B.vers[A]:return
		D,I=B.sizes[A];G=(D+U-1)//U
		if not D or C>=G:return
		J=E.pack(A6,A,F,C,G,D,I);B.link.send(A3,J+B._chunk(A,C))
	def _upd_begin(A,fi,ver,src,now):gc.collect();A.upd=Af(fi,ver,src,now)
	def _upd_step(F,now):
		G=now;B=F.upd
		if F.upd_block is not A and D(G,F.upd_block)>=0:F.upd_block=A
		if not B or D(G,B.last)<r:return
		if B.tries>=AX:
			B.rounds+=1
			if B.rounds>AY:F._upd_fail(G);return
			H=[A for(A,C)in F.nbrs.items()if F._can_serve(C,B.fi,B.ver,G)]
			if H:B.src=T.choice(H)
			B.tries=0
		F.link.send(A2,E.pack(A4,B.fi,B.ver,C(B.chunks)),dst=B.src);B.last=G;B.tries+=1
	def _upd_data(B,p,now):
		D=now;A=B.upd;K,L,F,G,M,H=E.unpack(A6,p.payload[:o])
		if K!=A.fi or L!=A.ver or F!=C(A.chunks):return
		if F==0:A.n,A.total,A.csum=G,M,H
		elif G!=A.n or H!=A.csum:return
		J=p.payload[o:]
		try:A.chunks.append(J)
		except MemoryError:B._upd_fail(D);return
		A.a,A.b=AB(A.a,A.b,J);A.last=I(D,-r);A.tries=0;A.rounds=0
		if C(A.chunks)==A.n:B._upd_finish(D)
	def _upd_finish(D,now):
		A=D.upd;F=sum(C(A)for A in A.chunks)
		if F!=A.total or A.b<<16|A.a!=A.csum:D._upd_fail(now);return
		D._close();D._call(g);E=open(b[A.fi],'wb')
		for G in A.chunks:E.write(G)
		E.close();N.show(K.YES);B.sleep_ms(300);i.reset()
	def _upd_fail(B,now):B.upd=A;gc.collect();B.upd_block=I(now,AZ);B.show(K.SAD,1000)
	def _logo(B,now):
		C=now;F=AI.is_touched()
		if F:
			if B._logo_down is A:B._logo_down=C
		elif B._logo_down is not A:
			if D(C,B._logo_down)>=1000:E=B._nbr_list(C)
			else:
				E='%s N%d L%s F%d A%d'%(short(B.id),B.alive,short(B.leader),B.vers[Q],B.vers[H])
				if B.app_err:E+=h+B.app_err
			B._logo_down=A;B.scroll(E)
	def _nbr_list(A,now):
		B=[]
		for C in sorted(A.nbrs):
			E=A.nbrs[C]
			if D(now,E[0])<=d:B.append('%s:%d'%(short(C),E[1]))
		return h.join(B)or'keine'
	def _render(B,now):
		F=now
		if B.silent_until is not A:E=Ab
		elif B.ident_until is not A and D(F,B.ident_until)<0:E=Ac if F//125%2 else Ad
		else:
			B.ident_until=A
			if B.hold_until is not A:
				if D(F,B.hold_until)<0:
					if B._hold_img is A:return
					E=B._hold_img;B._put(E);return
				B.hold_until=A;B._hold_img=A
			if B.upd and B.upd.n:E=C(B.upd.chunks)*25//B.upd.n
			elif B.app is not A:E=B._want
			elif B.app_err:E=Ae
			elif B.leader==B.id and B.ready():E=Aa
			else:E=e(V(9,B.alive))
		B._put(E)
	def _put(C,img):
		B=img
		if B is A:return
		if B is not C._shown and B!=C._shown:
			if u(B,f):N.show(K(':'.join(''.join('9'if A*5+C<B else'0'for C in range(5))for A in range(5))))
			else:N.show(B)
			C._shown=B
AG=300
Ag=6
AH=5000
Ah=K('00000:09990:90909:09990:00000')
def Ai(b):return''.join('%02x'%A for A in b)
class Gateway:
	def __init__(A):S.init(baudrate=115200);A.id=AA();A.link=AC(A.id,promiscuous=J,relay=G);A.pending={};A.buf=R;A.next_stats=B.ticks_add(B.ticks_ms(),AH);A.blink_until=0;N.show(Ah);A._hello()
	def _hello(A):F('G,%08X,%d,bereit'%(A.id,FW_VERSION))
	def step(D):
		while J:
			I=D.link.poll()
			if I is A:break
			D._on_packet(I)
		D._read_pc();D._retries();H=B.ticks_ms()
		if B.ticks_diff(H,D.next_stats)>=0:E=D.link;F('S,%d,%d,%d,%d,%d,%d'%(E.n_tx,E.n_rx,E.n_dup,E.n_bad,E.n_foreign,C(D.pending)));D.next_stats=B.ticks_add(H,AH)
		N.set_pixel(4,4,9 if B.ticks_diff(H,D.blink_until)<0 else 0);return G
	def _on_packet(H,p):
		G=B.ticks_ms();H.blink_until=B.ticks_add(G,40);D=p.typ
		if D==k and C(p.payload)>=P:K,L,M,N,O=E.unpack(n,p.payload[:P]);Q=c(p.payload[P:]).replace('\n',h);F('B,%08X,%d,%08X,%d,%d,%d,%d,%d,%s'%(p.src,p.rssi,K,L,M,N,O,G,Q))
		elif D==X or D==Z:F('M,%08X,%08X,%d,%d,%s'%(p.src,p.dst,p.rssi,G,Ai(p.payload[:16])))
		elif D==m:F('L,%08X,%s'%(p.src,c(p.payload).replace('\n',h)))
		elif D==l and C(p.payload)>=A8 and p.dst==H.id:
			I,R=E.unpack(A7,p.payload[:A8]);J=H.pending.pop(I,A)
			if J is not A:F('A,%08X,%d,%s,%d,%d,%d'%(p.src,I,J[4],R,p.rssi,G))
	def _read_pc(A):
		if not S.any():return
		B=S.read()
		if not B:return
		A.buf+=B
		if C(A.buf)>256:A.buf=A.buf[-256:]
		while x in A.buf:
			D,A.buf=A.buf.split(x,1)
			try:A._command(D.decode().strip())
			except L as E:F('ERR,%s'%E)
	def _command(D,line):
		H=line
		if not H:return
		if H=='@gw':D._hello();return
		E=H.split(A,1)
		if C(E)<2:F('ERR,Aufruf: <ziel|*> <befehl>');return
		G=M if E[0]=='*'else f(E[0],16);I=E[1];J=I.split()[0];K,L=D.link.send(Y,I.encode(),dst=G,ttl=a)
		if G!=M:D.pending[K]=[L,1,B.ticks_add(B.ticks_ms(),AG),G,J]
		else:D.link.transmit(L,60)
		F('OK,%d,%s,%08X'%(K,J,G))
	def _retries(C):
		if not C.pending:return
		E=B.ticks_ms()
		for D in t(C.pending):
			A=C.pending[D]
			if B.ticks_diff(E,A[2])<0:continue
			if A[1]>=Ag:F('X,%08X,%d,%s'%(A[3],D,A[4]));del C.pending[D]
			else:C.link.transmit(A[0]);A[1]+=1;A[2]=B.ticks_add(E,AG)
def start():
	C=Node()
	while J:
		if C.step():C.shutdown();C=A;gc.collect();C=Gateway()
		B.sleep_ms(1)
if __name__=='__main__':start()
