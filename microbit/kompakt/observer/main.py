FW_VERSION=4
import gc
gc.collect()
try:import sw_gw
except ImportError:sw_gw=None
if __name__=='__main__':
	if sw_gw:sw_gw.start(FW_VERSION)
	else:import sw_node;sw_node.start(FW_VERSION)
