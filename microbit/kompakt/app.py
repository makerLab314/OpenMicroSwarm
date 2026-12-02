VERSION=3
from microbit import pin1,pin2,Image
import music,struct,utime
G3,C,D,E,F,G,A=392,523,587,659,698,784,880
MELODY=(C,2),(D,2),(E,2),(C,2),(C,2),(D,2),(E,2),(C,2),(E,2),(F,2),(G,4),(E,2),(F,2),(G,4),(G,1),(A,1),(G,1),(F,1),(E,2),(C,2),(G,1),(A,1),(G,1),(F,1),(E,2),(C,2),(C,2),(G3,2),(C,4),(C,2),(G3,2),(C,4)
BARS=64
REPEAT=2
OFFSET=16
VOICES=4
PAUSE=12
OCTAVE=1,2,1,2
STARTS={}
_t=0
for _n in MELODY:STARTS[_t]=_n;_t+=_n[1]
class App:
	def __init__(self,swarm):self.s=swarm;A=utime.ticks_ms();self.tempo=220;self.running=True;self.beat=0;self.next=utime.ticks_add(A,1500);self.voice=0;self.play_until=A;self.level=0;self.played=0;self._pins=None
	def loop(self,now):
		A=now;B=self.s
		if B.is_leader()and B.ready()and self.running and utime.ticks_diff(A,self.next)>=0:self._conduct(A)
		self._render(A)
	def _conduct(self,now):
		A=self.s;B=self.beat
		if B==0:C=sorted([A.id]+A.neighbors())[:27];A.send(b'S'+struct.pack('>%dI'%len(C),*C),relay=True);self._assign(C)
		A.send(b'B'+struct.pack('>H',B),relay=True);self._beat(B,now);self.next=utime.ticks_add(now,self.tempo);self.beat=B+1
		if self.beat>=BARS*REPEAT+OFFSET*(VOICES-1)+PAUSE:self.beat=0
	def on_message(self,src,data):
		A=data
		if A[:1]==b'S':B=(len(A)-1)//4;self._assign(struct.unpack('>%dI'%B,A[1:1+4*B]))
		elif A[:1]==b'B'and len(A)>=3:self._beat(struct.unpack('>H',A[1:3])[0],utime.ticks_ms())
	def _assign(self,order):
		A=order
		if self.s.id in A:self.voice=A.index(self.s.id)%min(VOICES,len(A))
	def _beat(self,b,now):
		B=b-OFFSET*self.voice
		if B<0 or B>=BARS*REPEAT:return
		H=STARTS.get(B%BARS)
		if H is None:return
		I,K=H;J=K*self.tempo;music.pitch(I*OCTAVE[self.voice],max(20,J-30),pin=None,wait=False);self.play_until=utime.ticks_add(now,J-30);self.level=(G3,C,D,E,F,G,A).index(I)*5//7+1;self.played+=1
	def status(self):return'Stimme %d %d'%(self.voice+1,self.played)
	def on_command(self,words):
		A=words;B=A[0]
		if B=='tempo'and len(A)>1:self.tempo=max(80,min(1000,int(A[1])))
		elif B=='stop':self.running=False
		elif B=='start':self.running=True
	def stop(self):pin1.write_digital(0);pin2.write_digital(0)
	def _render(self,now):
		A=self.s;C=utime.ticks_diff(now,self.play_until)<0
		if C:A.show(BAR[self.level])
		else:A.show(str(self.voice+1))
		B=1 if A.is_leader()and A.ready()else 0,1 if C else 0
		if B!=self._pins:pin1.write_digital(B[0]);pin2.write_digital(B[1]);self._pins=B
BAR=[Image(':'.join('99999'if 5-B<=A else'00000'for B in range(5)))for A in range(6)]
