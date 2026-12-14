"""Transfer the master lattice and its georeference to the Node exporter."""
import numpy as np
from ground import lattice

if __name__=='__main__':
    grid,x,y=lattice(8)
    with open('derived/surface8.bin','wb') as out:
        np.array([x-391000,y-4025000,*grid.shape],'<i4').tofile(out)
        (grid-350).astype('<f4').tofile(out)
