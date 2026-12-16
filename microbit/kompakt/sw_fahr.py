from sw_core import tadd,tdiff
from microbit import pin1,pin2,pin8,pin16,accelerometer,compass
import math,machine,utime
Kk='kal.txt'
Kj=[0,0,0,0,0,0,0,0,0,1,1,0,0]
def _ad(a,b):return(a-b+540)%360-180
def _ag(v,m):return max(-m,min(m,v))
def _q(a,b):return sum(a[A]*b[A]for A in range(3))
class Car:
	def __init__(self,node):
		self.node=node;self.halt=False;self.upset=False;self.k=list(Kj)
		try:A=open(Kk);B=[int(A)for A in A.read().split()];A.close();self.k=B+Kj[len(B):]
		except Exception:0
		self._h=False;self._j=None;self._au=None;self._am=0;self._bn=0,0;self._ac=None;self._s=None;self._ar=0;self._hd=None;self._p=None;self._bo=None;self._ak=0;self._bl=0;self._n=0;self._d();self._bp(None)
	def drive(self,l,r,ms=0):self._bf(1,(l,r),None,ms)
	def go(self,tempo,kurs=None,ms=0):self._bf(2,tempo,kurs,ms)
	def turn_to(self,kurs):self._bf(3,0,kurs%360,0);self._av=utime.ticks_ms(),self._hd
	def turn(self,grad):
		if self._hd is not None:self.turn_to(self._hd+grad)
	def stop(self):self._am=0
	def off(self):self._am=0;self._bp(None)
	def busy(self):return self._am==3 or bool(self._am and self._s is not None)
	def heading(self):return self._hd
	def distance(self):self._bo=utime.ticks_ms();return self._p
	def bumped(self):A=self._h;self._h=False;return A
	def _bf(self,mode,val,kurs,ms):self._am=mode;self._bn=val;self._ac=kurs;self._s=tadd(utime.ticks_ms(),ms)if ms else None
	def command(self,w):
		A=w[0];B=[int(A)for A in w[1:]if A.lstrip('-').isdigit()]+[0,0,0]
		if A=='kal'and w[1:]==['null']:
			if self._hd is not None:self.k[12]=(self.k[12]+self._hd)%360;self.save()
		elif A=='stopp':self.halt=True
		elif A=='weiter':self.halt=False
		elif A=='fahr':self.drive(B[0],B[1],B[2]or 1000)
		elif A=='dreh':self.turn(B[0])
		elif A=='kurs':self.turn_to(B[0])
		else:return False
		return True
	def save(self):self._d();A=' '.join(str(int(A))for A in self.k);B=open(Kk,'w');B.write(A);B.close();self._ar=0;self.node.log('kal '+A,True)
	def update(self,now):
		B=now
		if tdiff(B,self._bl)<20:return
		self._bl=B;C=self.k;self._hd=int(C[11]*self.raw()-C[12])%360 if C[11]else None
		if C[4]or C[5]or C[6]:self._bd(B)
		self._n+=1
		if self._bo is not None and tdiff(B,self._bo)<500 and self._n%(50 if self._ak>5 else 5)==0:self._bj()
		A=self._am
		if A and self._s is not None and tdiff(B,self._s)>=0:A=self._am=0
		F=self._bn if A==1 else(0,0)
		if A>1:
			G=self._bn;D=0;E=self._hd
			if self._ac is not None and E is not None:
				H=_ad(self._ac,E)
				if abs(H)>(4 if A==3 else 2):
					D=_ag(H*2,45)
					if not G and abs(D)<12:D=12 if D>0 else-12
				elif A==3:A=self._am=0
				if A==3:
					J,I=self._av
					if I is None or abs(_ad(E,I))>5:self._av=B,E
					elif tdiff(B,J)>3000 and not self.upset:self.node.log('festgefahren');A=self._am=0
			elif A==3:A=self._am=0
			if A:F=G+D,G-D
		K=self.halt or self.upset or self.node.ota.dl;self._bp(None if K or F==(0,0)else F)
	def _bp(self,lr):
		A=lr;D=self.k
		if A is not None:
			B,C=A
			if D[2]:B,C=C,B
			if D[3]:B,C=-C,-B
			A=self._r(B,D[0]),self._r(-C,D[1])
		if A==self._ar:return
		for(F,E)in enumerate((pin1,pin2)):
			if A is None:E.write_digital(0)
			else:
				E.write_analog(A[F])
				if not self._ar:E.set_analog_period_microseconds(20000)
		self._ar=A
	def _r(self,v,trim):v=_ag(v,100);A=0 if v==0 else 30+abs(v)*270//100;return(1500+trim+(A if v>0 else-A))*1023//20000
	def _bd(self,now):
		A=accelerometer.get_values();B=self.k[4:7];C=math.sqrt(_q(A,A))or 1;E=_q(A,B)/C/(math.sqrt(_q(B,B))or 1);F=self._au or A;D=max(abs(A[B]-F[B])for B in range(3));self._au=A
		if D>700:self._h=True
		if E<.8 or abs(C-1000)>450:
			if not self.upset:self.upset=True;self.node.log('gekippt')
			self._j=None
		elif self.upset:
			if D>60 or self._j is None:self._j=now
			elif tdiff(now,self._j)>1500:self.upset=False;self._h=False
	def _d(self):A=self.k[4:7];C=math.sqrt(_q(A,A));A=[A/C for A in A]if C>100 else[0,0,-1];D=min(range(3),key=lambda j:abs(A[j]));B=[(B==D)-A[D]*A[B]for B in range(3)];C=math.sqrt(_q(B,B));B=[A/C for A in B];self._e=B,[A[1]*B[2]-A[2]*B[1],A[2]*B[0]-A[0]*B[2],A[0]*B[1]-A[1]*B[0]]
	def mag(self):A=compass.get_x(),compass.get_y(),compass.get_z();return _q(A,self._e[0]),_q(A,self._e[1])
	def raw(self):B,C=self.mag();A=self.k;return math.degrees(math.atan2((C-A[8])/A[10],(B-A[7])/A[9]))
	def _bj(self):pin8.write_digital(1);utime.sleep_us(10);pin8.write_digital(0);pin16.read_digital();A=machine.time_pulse_us(pin16,1,12000);self._p=A//58 if A>0 else None;self._ak=0 if A>0 else self._ak+1
