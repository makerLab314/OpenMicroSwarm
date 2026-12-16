VERSION=1
from microbit import button_a,button_b,accelerometer,Image
import utime
class App:
	def __init__(self,swarm):A=swarm;self.swarm=A;self.car=A.car;self._a=None
	def loop(self,now):
		A=self.car
		if button_a.was_pressed():self._b(now)
		if button_b.was_pressed():A.go(40,A.heading(),2000)
		if self._a:self._c(now)
		B=A.heading();self.swarm.show('?'if B is None else Image.ALL_ARROWS[(B+22)//45%8])
	def status(self):return'%s'%self.car.heading()
	def on_command(self,w):
		if w[0]!='kal'or len(w)<2:return
		A=self.car.k;B=w[1];C=[int(A)for A in w[2:]]
		if B=='trim'and len(C)>1:A[0],A[1]=C[0],C[1]
		elif B=='tausch':A[2]=1-A[2]
		elif B=='rueck':A[3]=1-A[3]
		elif B=='kompass':self._b(utime.ticks_ms());return
		else:self.swarm.log('kal kompass|trim L R|tausch|rueck|null',True);return
		self.car.save()
	def stop(self):self._a=None;self.car.stop()
	def _b(self,now):A=self.car;B=A.k;A.k=B[:4]+list(accelerometer.get_values())+B[7:];A.k[11]=0;A.save();A.drive(45,-45);self._a=[now,1e9,-1e9,1e9,-1e9,None,0]
	def _c(self,now):
		B=self.car;C=B.k;A=self._a;G,H=B.mag();F=utime.ticks_diff(now,A[0])
		if B.upset or B.halt:self.stop();self.swarm.log('kal abgebrochen',True)
		elif F<8000:self._a=[A[0],min(A[1],G),max(A[2],G),min(A[3],H),max(A[4],H),None,0]
		elif A[5]is None:
			D=(A[2]-A[1])/2;E=(A[4]-A[3])/2
			if min(D,E)<2 or max(D,E)>3*min(D,E):self.stop();self.swarm.log('kal: zu wenig gedreht oder Magnet in der Nähe',True);return
			B.k=C[:7]+[(A[1]+A[2])/2,(A[3]+A[4])/2,D,E]+C[11:];A[5]=B.raw();A[6]=F
		elif F>A[6]+400:I=(B.raw()-A[5]+540)%360-180;C[11]=1 if I>0 else-1;C[12]=0;self.stop();B.save()
