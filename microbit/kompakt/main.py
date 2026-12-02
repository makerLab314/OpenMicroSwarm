# OpenMicroSwarm, kompakt. Erzeugt mit tools/kompakt.py
FW_VERSION=3
import gc
gc.collect()
import sw_node
if __name__=='__main__':sw_node.start(FW_VERSION)
